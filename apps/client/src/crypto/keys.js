const DB="snr-crypto-v1", STORE="device";
export const PROFILE="SNR-HLS-GCM-1";
export const enc=new TextEncoder();
export function b64(bytes) {
    return btoa(String.fromCharCode(...new Uint8Array(bytes))).replaceAll("+","-").replaceAll("/","_").replace(/=+$/,"");
}
export function unb64(value,length) {
    if (typeof value!=="string" || !/^[A-Za-z0-9_-]+$/.test(value)) throw new Error("Invalid encoding");
    const raw=atob(value.replaceAll("-","+").replaceAll("_","/")+"=".repeat((4-value.length%4)%4));
    const bytes=Uint8Array.from(raw,c=>c.charCodeAt(0));
    if (bytes.length!==length || b64(bytes)!==value) throw new Error("Invalid encoded length");
    return bytes;
}
export function random(n) { return globalThis.crypto.getRandomValues(new Uint8Array(n)); }
export function hex(bytes) { return Array.from(bytes,b=>b.toString(16).padStart(2,"0")).join(""); }
export function requireCrypto() {
    if (!globalThis.crypto?.subtle) throw new Error("Web Crypto requires a secure context");
    return globalThis.crypto.subtle;
}
export function transcript(purpose,origin,device,challenge,serverNonce,clientNonce) {
    if (!["enroll","auth"].includes(purpose)||!/^([0-9a-f]{32})$/.test(device)||
        !/^([0-9a-f]{32})$/.test(challenge)||origin.includes("|")||/[^\x00-\x7F]/.test(origin))
        throw new Error("Invalid handshake context");
    unb64(serverNonce,32); unb64(clientNonce,32);
    return [PROFILE,purpose,origin,device,challenge,serverNonce,clientNonce].join("|");
}
export async function importMaster(raw) {
    if (raw.length!==32) throw new Error("Invalid master key");
    return requireCrypto().importKey("raw",raw,"HKDF",false,["deriveKey"]);
}
export async function derive(master,context,purpose) {
    if (!["client-proof","server-proof","media","media-request"].includes(purpose)) throw new Error("Invalid key purpose");
    const subtle=requireCrypto(), salt=await subtle.digest("SHA-256",enc.encode(context));
    return subtle.deriveKey({name:"HKDF",hash:"SHA-256",salt,info:enc.encode(PROFILE+"|"+purpose)},master,
        purpose==="media"?{name:"AES-GCM",length:256}:{name:"HMAC",hash:"SHA-256",length:256},
        false,purpose==="media"?["decrypt"]:["sign","verify"]);
}
export async function proof(master,context,purpose,binding="") {
    const key=await derive(master,context,purpose);
    return b64(await requireCrypto().sign("HMAC",key,enc.encode(context+"|"+binding)));
}
export async function verifyProof(master,context,purpose,binding,supplied) {
    const key=await derive(master,context,purpose);
    return requireCrypto().verify("HMAC",key,unb64(supplied,32),enc.encode(context+"|"+binding));
}
function openDb() {
    return new Promise((resolve,reject)=>{
        const req=indexedDB.open(DB,1);
        req.onupgradeneeded=()=>req.result.createObjectStore(STORE);
        req.onsuccess=()=>resolve(req.result);
        req.onerror=()=>reject(new Error("Key storage unavailable"));
        req.onblocked=()=>reject(new Error("Close other application tabs"));
    });
}
async function transaction(mode,action) {
    const db=await openDb();
    try {
        return await new Promise((resolve,reject)=>{
            const tx=db.transaction(STORE,mode), req=action(tx.objectStore(STORE));
            tx.oncomplete=()=>resolve(req.result);
            tx.onerror=tx.onabort=()=>reject(new Error("Key storage transaction failed"));
        });
    } finally { db.close(); }
}
export const loadDevice=()=>transaction("readonly",s=>s.get("current"));
export const saveDevice=value=>transaction("readwrite",s=>s.put(value,"current"));
export const forgetDevice=()=>transaction("readwrite",s=>s.delete("current"));
