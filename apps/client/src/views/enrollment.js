import {$,run} from "./dom.js";
import {api} from "../api/http-client.js";
import {enroll,authenticate,logout,forget,setRequired,requiresCrypto} from "../crypto/auth.js";
import {loadDevice,PROFILE} from "../crypto/keys.js";
export function bindEnrollment({showPage,refreshAccess,clearAccess}) {
    let policy=null, stream=null, timer=null, scanEpoch=0;
    const preview=$("enroll-preview");
    function stopScan() {
        scanEpoch++;
        if (timer!==null) clearInterval(timer);
        timer=null;
        stream?.getTracks().forEach(t=>t.stop());stream=null;
        preview.pause();preview.srcObject=null;preview.hidden=true;
    }
    async function startScan() {
        if (policy?.mode!=="REQUIRED") throw new Error("Enrollment disabled");
        if (!navigator.mediaDevices?.getUserMedia||!globalThis.jsQR) throw new Error("QR scanner unavailable; use manual local entry");
        stopScan();
        const epoch=scanEpoch;
        const candidate=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:"environment"}},audio:false});
        if (scanEpoch!==epoch) {candidate.getTracks().forEach(t=>t.stop());return;}
        stream=candidate; preview.srcObject=stream; preview.hidden=false;
        try { await preview.play(); } catch(e) {stopScan();throw e;}
        const canvas=document.createElement("canvas"),ctx=canvas.getContext("2d",{willReadFrequently:true});
        if (!ctx) {stopScan();throw new Error("QR scanner unavailable");}
        timer=setInterval(()=>{
            if (scanEpoch!==epoch || !preview.videoWidth) return;
            try {
                const scale=Math.min(1,1200/Math.max(preview.videoWidth,preview.videoHeight));
                canvas.width=Math.max(1,Math.round(preview.videoWidth*scale));canvas.height=Math.max(1,Math.round(preview.videoHeight*scale));
                ctx.drawImage(preview,0,0,canvas.width,canvas.height);
                const image=ctx.getImageData(0,0,canvas.width,canvas.height);
                const result=globalThis.jsQR(image.data,image.width,image.height);
                canvas.width=canvas.height=1;
                if (result) {
                    stopScan();
                    enroll(result.data).then(device=>status("Proof verified. Approve device "+device+" on Host."))
                        .catch(()=>status("Enrollment failed; issue a new local QR."));
                }
            } catch {stopScan();status("QR scanner failed; use manual local entry.");}
        },250);
    }
    $("enroll-scan").onclick=run(startScan);
    $("enroll-stop-scan").onclick=stopScan;
    window.addEventListener("pagehide",stopScan);
    document.addEventListener("visibilitychange",()=>{if(document.hidden) stopScan();});
    const status=message=>{$("enrollment-status").textContent=message;};
    async function refresh() {
        policy=await api("/crypto/policy");
        const device=await loadDevice();
        if (policy.mode==="OFF"&&device) {
            setRequired(true);
            status("Previously enrolled device: server reports OFF. Local downgrade blocked; verify Host or forget key explicitly.");
        } else if (policy.mode==="REQUIRED"&&policy.profile===PROFILE) {
            setRequired(true);status(device?"Device key stored. Confirm local approval, then authenticate.":"Scan local Host QR or enter the local enrollment payload.");
        } else if (policy.mode==="OFF") {
            setRequired(false);status("Application encryption OFF");
        } else {
            setRequired(true);status("Unsupported encryption profile");
        }
        return requiresCrypto();
    }
    $("enroll-submit").onclick=run(async()=>{
        const input=$("enroll-payload"), payload=input.value;input.value="";
        if (policy?.mode!=="REQUIRED") throw new Error("Enrollment disabled");
        const device=await enroll(payload);
        status("Proof verified. Approve device "+device+" on Host within the enrollment window.");
    });
    $("device-auth").onclick=run(async()=>{
        if (policy?.mode!=="REQUIRED"||policy.profile!==PROFILE) throw new Error("Required profile unavailable");
        clearAccess();
        await authenticate();
        await refreshAccess();
        status("Device authenticated; experimental media encryption required");
        await showPage("monitor");
    });
    $("device-logout").onclick=run(async()=>{
        if (policy?.mode==="REQUIRED") clearAccess();
        await logout();
        status("Device session closed");
    });
    $("device-forget").onclick=run(async()=>{
        if (!confirm("Forget local key? Revoke this device separately on Host.")) return;
        clearAccess();
        await forget();
        if (!await refresh()) {
            await refreshAccess();
            await showPage("monitor");
        }
    });
    return {refresh,stopScan};
}
