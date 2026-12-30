import {api} from "./api/http-client.js";
import {PlayerController} from "./controllers/player-controller.js";
import {$,say,run} from "./views/dom.js";
import {createSettings} from "./views/settings.js";
import {createCameras} from "./views/shinigami.js";
import {createHistory} from "./views/death-note.js";
import {createDiagnostics} from "./views/diagnostics.js";
import {bindMonitor} from "./views/monitor.js";
import {bindEnrollment} from "./views/enrollment.js";

const player = new PlayerController($("video"), state => {
    const badge = $("play-status");
    const screen = $("video").parentElement;
    badge.textContent = state;
    const isLive = state === "Live";
    const isLoading = state === "Connecting…" || state === "Buffering…";
    const isError = state === "Connection failed";
    for (const el of [badge, screen]) {
        el.classList.toggle("is-live", isLive);
        el.classList.toggle("is-loading", isLoading);
        el.classList.toggle("is-error", isError);
    }
}, say);
let role=null, accessGeneration=0;
const accessEpoch=()=>accessGeneration;
const settingsView=createSettings(accessEpoch);
const history=createHistory(accessEpoch);
const diagnostics=createDiagnostics(accessEpoch);
const canManage=()=>role==="local"||role==="admin";
const cameras=createCameras({player,showPage,history,settingsView,canManage});
bindMonitor(player,cameras);
const enrollment=bindEnrollment({player,showPage,refreshAccess,clearAccess});

function setRole(next) {
    role=next;
    for (const element of document.querySelectorAll("[data-admin-only]")) element.hidden=!canManage();
}
function clearAccess() {
    accessGeneration++;
    setRole(null);
    player.stop();
    cameras.clear();
    for (const id of ["history","history-detail","diagnostic-status","fault-summary","fault-active","fault-history","misa-results"])
        $(id).replaceChildren();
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
    if (page !== "monitor" && player.current) player.stop("USER_STOP");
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
setInterval(async()=>{
    await refreshHealth();
    if (role && role!=="local") {
        const epoch=accessGeneration;
        try { await refreshAccess(); }
        catch {
            if (epoch!==accessGeneration) return;
            clearAccess();
            await showPage("settings", {refreshSettings:false});
            say("Device access unavailable. Authenticate again.");
        }
    }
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
