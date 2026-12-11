import {$} from "./dom.js";

const KEY="snr.tailscaleVersion";
export function parseVersion(raw) {
    if(typeof raw!=="string"||raw.length>128) return null;
    const m=/^v?([0-9]{1,5})\.([0-9]{1,5})(?:\.([0-9]{1,5}))?(?:-t[0-9a-f]+(?:-g[0-9a-f]+)?|\+[A-Za-z0-9.-]+)?$/.exec(raw.trim());
    return m ? [Number(m[1]),Number(m[2]),Number(m[3]||0)] : null;
}
export function assessVersion(raw,recommended) {
    const version=parseVersion(raw), min=parseVersion(recommended);
    if(!version||!min) return "UNKNOWN";
    for(let i=0;i<3;i++){
        if(version[i]<min[i]) return "BELOW_RECOMMENDED";
        if(version[i]>min[i]) return "MEETS_RECOMMENDATION";
    }
    return "MEETS_RECOMMENDATION";
}
export function bindTailscaleVersion() {
    let host=null,client="";
    try {client=localStorage.getItem(KEY)||"";} catch {}
    $("tailscale-client-version").value=client;
    const hostMessage=$("tailscale-host-message"), clientMessage=$("tailscale-client-message");
    function render() {
        const min=host?.recommended_min;
        if(!min||!parseVersion(min)) {
            hostMessage.textContent="Tailscale Host version: unknown (policy unavailable).";
            clientMessage.textContent="Tailscale Client version: comparison unavailable.";
            return;
        }
        if(host.status==="BELOW_RECOMMENDED")
            hostMessage.textContent="WARNING — Host Tailscale "+host.version+" is below recommended "+min+". Operation continues.";
        else if(host.status==="MEETS_RECOMMENDATION")
            hostMessage.textContent="Host Tailscale "+host.version+" meets version recommendation (startup snapshot).";
        else hostMessage.textContent="Host Tailscale version unknown. Recommended "+min+" or later.";
        const state=assessVersion(client,min), v=parseVersion(client)?.join(".");
        if(state==="BELOW_RECOMMENDED")
            clientMessage.textContent="WARNING — Client Tailscale "+v+" is below recommended "+min+". Operation continues (self-reported).";
        else if(state==="MEETS_RECOMMENDATION")
            clientMessage.textContent="Client Tailscale "+v+" meets version recommendation (self-reported).";
        else clientMessage.textContent="Client Tailscale version unknown. Enter the installed version in Settings; recommended "+min+" or later.";
    }
    $("tailscale-save-version").addEventListener("click",()=>{
        const input=$("tailscale-client-version");
        const raw=input.value.trim();
        if(raw&&!parseVersion(raw)){
            $("tailscale-version-notice").textContent="Enter a version such as 1.106.0, or leave blank.";
            return;
        }
        client=parseVersion(raw)?.join(".")||"";
        input.value=client;
        try {
            if(client) localStorage.setItem(KEY,client);
            else localStorage.removeItem(KEY);
            $("tailscale-version-notice").textContent="Version saved locally.";
        } catch {
            $("tailscale-version-notice").textContent="Version checked for this page only; local storage unavailable.";
        }
        render();
    });
    render();
    return {update(value){host=value||null;render();}};
}
