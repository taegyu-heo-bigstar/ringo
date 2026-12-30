import {api} from "./api/http-client.js";
import {$,say,run} from "./views/dom.js";
import {createSettings} from "./views/settings.js";
import {createCameras} from "./views/shinigami.js";
import {createHistory} from "./views/death-note.js";
import {createDiagnostics} from "./views/diagnostics.js";
import {createMonitor} from "./views/monitor.js";
import {bindEnrollment} from "./views/enrollment.js";

let role=null, accessGeneration=0;
const accessEpoch=()=>accessGeneration;
const settingsView=createSettings(accessEpoch);
const history=createHistory(accessEpoch);
const diagnostics=createDiagnostics(accessEpoch);
const canManage=()=>role==="local"||role==="admin";
const monitor=createMonitor({getPreferences: settingsView.get, validateResume: async () => {
    if (!role) return false;
    const epoch=accessGeneration;
    try { await refreshAccess(); }
    catch { await loseAccess(epoch); return false; }
    try { await cameras.refresh(); }
    catch { return false; }
    return epoch===accessGeneration && Boolean(role);
}});
const cameras=createCameras({monitor,showPage,history,settingsView,canManage});
monitor.bindRefresh(()=>cameras.refresh());
const enrollment=bindEnrollment({showPage,refreshAccess,clearAccess});

function setRole(next) {
    role=next;
    for (const element of document.querySelectorAll("[data-admin-only]")) element.hidden=!canManage();
}
function clearAccess() {
    accessGeneration++;
    setRole(null);
    monitor.clear();
    cameras.clear();
    for (const id of ["history","history-detail","diagnostic-status","fault-summary","fault-active","fault-history","misa-results"])
        $(id).replaceChildren();
}
async function loseAccess(epoch) {
    if (epoch!==accessGeneration) return;
    clearAccess();
    await showPage("settings", {refreshSettings:false});
    say("Device access unavailable. Authenticate again.");
}
async function refreshAccess() {
    const epoch=accessGeneration;
    const {role: next}=await api("/access");
    if (epoch!==accessGeneration) throw new Error("Device session changed");
    if (!["local","admin","viewer"].includes(next)) throw new Error("Unknown access policy");
    setRole(next);
}
async function showPage(page, {refreshSettings = true} = {}) {
    if ((page==="death-note"||page==="diagnostics")&&!canManage()) return;
    if (page !== "settings") enrollment.stopScan();
    if (page !== "monitor" && !$("monitor").hidden) monitor.stopAll("USER_STOP");
    for (const section of document.querySelectorAll("main > section")) section.hidden = section.id !== page;
    for (const btn of document.querySelectorAll("nav button")) {
        if (btn.dataset.page === page) btn.setAttribute("aria-current","page");
        else btn.removeAttribute("aria-current");
    }
    if (role && (page === "shinigami" || page === "monitor" || (page === "settings" && refreshSettings))) await cameras.refresh();
    if (page === "death-note") { history.reset(); await cameras.refresh(); await history.refresh(); }
    if (page === "diagnostics") await diagnostics.refresh();
}
let healthBusy=false;
async function refreshHealth() {
    if (healthBusy) return;
    healthBusy=true;
    const conn = $("connection");
    try {
        await api("/health");
        conn.textContent = "Host available";
        conn.classList.add("is-online");
        conn.classList.remove("is-error");
    } catch {
        conn.textContent = "Host unavailable / access denied";
        conn.classList.remove("is-online");
        conn.classList.add("is-error");
    }
    finally { healthBusy=false; }
}
let pollBusy=false;
setInterval(async()=>{
    if (pollBusy) return;
    pollBusy=true;
    try {
        await refreshHealth();
        if (!role) return;
        const epoch=accessGeneration;
        if (role!=="local") {
            try { await refreshAccess(); }
            catch { await loseAccess(epoch); return; }
        }
        if (epoch!==accessGeneration || $("monitor").hidden) return;
        try { await cameras.refresh(); } catch {}
    } finally { pollBusy=false; }
},10000);
for (const btn of document.querySelectorAll("nav button")) btn.addEventListener("click",run(()=>showPage(btn.dataset.page)));
run(async ()=>{
    await refreshHealth();
    if (await enrollment.refresh()) {
        await showPage("settings", {refreshSettings:false});
        $("device-key-title").focus();
    } else {
        await refreshAccess();
        await cameras.refresh();
    }
})().catch(()=>{});
