import {api} from "./api/http-client.js";
import {PlayerController} from "./controllers/player-controller.js";
import {$,say,run} from "./views/dom.js";
import {createSettings} from "./views/settings.js";
import {createCameras} from "./views/shinigami.js";
import {createHistory} from "./views/death-note.js";
import {createDiagnostics} from "./views/diagnostics.js";
import {bindMonitor} from "./views/monitor.js";
import {bindEnrollment} from "./views/enrollment.js";
import {bindTailscaleVersion} from "./views/tailscale-version.js";

const player = new PlayerController($("video"), state => { $("play-status").textContent = state; }, say);
const settingsView=createSettings();
const tailscaleVersion=bindTailscaleVersion();
const history=createHistory();
const diagnostics=createDiagnostics();
const cameras=createCameras({player,showPage,history,settingsView});
bindMonitor(player,cameras);
const enrollment=bindEnrollment({player,showPage,cameras});
async function showPage(page) {
    if (page !== "enrollment") enrollment.stopScan();
    if (page !== "monitor" && player.current) player.stop("USER_STOP");
    for (const section of document.querySelectorAll("main section")) section.hidden = section.id !== page;
    for (const btn of document.querySelectorAll("nav button")) {
        if (btn.dataset.page === page) btn.setAttribute("aria-current","page");
        else btn.removeAttribute("aria-current");
    }
    if (page === "shinigami" || page === "monitor" || page === "settings") await cameras.refresh();
    if (page === "death-note") { history.reset(); await cameras.refresh(); await history.refresh(); }
    if (page === "diagnostics") await diagnostics.refresh();
}
let healthBusy=false;
async function refreshHealth() {
    if (healthBusy) return;
    healthBusy=true;
    try { const health=await api("/health"); $("connection").textContent="Host available"; tailscaleVersion.update(health.tailscale); }
    catch { $("connection").textContent="Host unavailable / access denied"; tailscaleVersion.update(null); }
    finally { healthBusy=false; }
}
setInterval(refreshHealth,10000);
for (const btn of document.querySelectorAll("nav button")) btn.addEventListener("click",run(()=>showPage(btn.dataset.page)));
run(async ()=>{await refreshHealth(); if (await enrollment.refresh()) await showPage("enrollment"); else await cameras.refresh();})().catch(()=>{});
