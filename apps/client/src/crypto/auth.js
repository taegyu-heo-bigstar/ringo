import {api,setDeviceSession} from "../api/http-client.js";
import {PROFILE,b64,unb64,random,hex,enc,requireCrypto,importMaster,derive,transcript,proof,verifyProof,loadDevice,saveDevice,forgetDevice} from "./keys.js";
let active=null, required=true;
export function setRequired(value) { required=Boolean(value); }
export function requiresCrypto() { return required; }
export function activeSession() {
    if (!active || performance.now()>=active.deadline) throw new Error("Device authentication required");
    return active;
}
async function exchange(device,master,purpose) {
    const path=purpose==="enroll"?"enrollment":"auth";
    const challenge=await api("/crypto/"+path+"/challenge",{method:"POST",body:{device}});
    if (challenge.profile!==PROFILE||challenge.origin!==location.origin) throw new Error("Invalid server context");
    const cn=b64(random(32));
    const context=transcript(purpose,challenge.origin,device,challenge.challenge,challenge.server_nonce,cn);
    const answer=await api("/crypto/"+path+(purpose==="enroll"?"/confirm":"/verify"),{method:"POST",
        body:{device,challenge:challenge.challenge,client_nonce:cn,proof:await proof(master,context,"client-proof")}});
    const binding=purpose==="enroll"?"VERIFIED":answer.session;
    if (purpose==="enroll"&&answer.state!=="VERIFIED") throw new Error("Enrollment not verified");
    if (purpose==="auth") unb64(binding,32);
    if (!await verifyProof(master,context,"server-proof",binding,answer.proof)) throw new Error("Server proof rejected");
    return {answer,context};
}
export async function enroll(payload) {
    requireCrypto();
    const data=JSON.parse(payload);
    if (data.profile!==PROFILE||data.origin!==location.origin||!(/^[0-9a-f]{32}$/).test(data.device)||
        !(/^[0-9a-f]{32}$/).test(data.key_id)||!Number.isFinite(data.expires)||data.expires<=Date.now()/1000)
        throw new Error("Invalid or expired enrollment payload");
    if (await loadDevice()) throw new Error("Forget the existing local key before enrolling another");
    const raw=unb64(data.master,32);
    let master;
    try { master=await importMaster(raw); } finally { raw.fill(0); data.master=""; }
    await exchange(data.device,master,"enroll");
    await saveDevice({device:data.device,key_id:data.key_id,origin:data.origin,master});
    setRequired(true);
    return data.device;
}
export async function authenticate() {
    const row=await loadDevice();
    if (!row||row.origin!==location.origin) throw new Error("Register this device first");
    if (active) {
        try { await logout(); }
        catch (error) { if (error.status!==403) throw error; }
    }
    const {answer,context}=await exchange(row.device,row.master,"auth");
    if (!Number.isFinite(answer.expires_in)||answer.expires_in<=0||answer.expires_in>1800) throw new Error("Invalid session lifetime");
    active={token:answer.session,mediaKey:await derive(row.master,context,"media"),
        requestKey:await derive(row.master,context,"media-request"),deadline:performance.now()+answer.expires_in*1000};
    setDeviceSession(active.token);
    required=true;
}
export async function logout() {
    try { if (active) await api("/crypto/auth/close",{method:"POST"}); }
    finally { active=null; setDeviceSession(null); }
}
export async function forget() {
    try { await logout(); } catch {}
    await forgetDevice();
}
export async function mediaRequest(path) {
    const session=activeSession(), id=hex(random(16));
    const aad=enc.encode([PROFILE,"media",session.token,path,id].join("|"));
    const signature=b64(await requireCrypto().sign("HMAC",session.requestKey,aad));
    return {session,aad,headers:{"X-SNR-Device-Session":session.token,"X-SNR-Media-Request":id,"X-SNR-Media-Proof":signature}};
}
export async function decryptMedia(session,aad,buffer) {
    if (activeSession()!==session || buffer.byteLength<28 || buffer.byteLength>32*1024*1024+28)
        throw new Error("Invalid encrypted media unit");
    const bytes=new Uint8Array(buffer);
    const clear=await requireCrypto().decrypt({name:"AES-GCM",iv:bytes.subarray(0,12),
        additionalData:aad,tagLength:128},session.mediaKey,bytes.subarray(12));
    if (activeSession()!==session) throw new Error("Device session changed");
    return clear;
}
