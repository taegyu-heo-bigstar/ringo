import {api} from "./api-client.js";
import {PlayerController} from "./player-controller.js";

const $ = id => document.getElementById(id);
const say = message => { $("notice").textContent = message || ""; };
const run = fn => async event => {
    try { say(""); await fn(event); }
    catch (e) { say(e.message); }
};
const player = new PlayerController($("video"), state => { $("play-status").textContent = state; }, say);
let cameras = [], protocols = [], offset = 0;
const pageSize = 50;
const prefsKey = "snr.preferences";
function readPrefs() {
    try { return JSON.parse(localStorage.getItem(prefsKey) || "{}") || {}; }
    catch { return {}; }
}
let prefs = readPrefs();

function options(select, items, selected, empty) {
    select.replaceChildren();
    if (empty !== undefined) select.add(new Option(empty, ""));
    for (const [value, label] of items) select.add(new Option(label, value));
    if ([...select.options].some(o => o.value === String(selected))) select.value = String(selected);
}
function element(tag, content, cls) {
    const el = document.createElement(tag);
    if (content !== undefined) el.textContent = String(content);
    if (cls) el.className = cls;
    return el;
}
function button(label, handler) {
    const b = element("button", label);
    b.type = "button"; b.addEventListener("click", run(handler)); return b;
}
function displayObject(id, data) {
    $(id).hidden = false;
    $(id).textContent = JSON.stringify(data, null, 2);
    $(id).scrollIntoView({block:"nearest"});
}
function renderCameras() {
    const list = $("camera-list");
    list.replaceChildren();
    if (!cameras.length) list.append(element("p", "No Shinigami summoned."));
    for (const c of cameras) {
        const card = element("article", undefined, "camera-card");
        card.append(element("h3", c.name), element("p", c.status),
            element("p", c.width + " × " + c.height + " · " + c.fps + " FPS · " + c.codec, "muted"));
        const actions = element("div", undefined, "toolbar");
        const view = button("View", async () => {
            await showPage("monitor"); $("camera-select").value = String(c.id);
        });
        view.disabled = !c.enabled;
        actions.append(view,
            button("Details", async () => displayObject("camera-detail", await api("/shinigami/" + c.id))),
            button("Edit", () => openForm(c)),
            button(c.enabled ? "Disable" : "Enable", async () => {
                if (c.enabled && !confirm("Disable this Shinigami and stop its stream?")) return;
                if (player.current?.cameraId === c.id) player.stop("USER_STOP");
                await api("/shinigami/" + c.id + (c.enabled ? "/disable" : "/enable"), {method:"POST"});
                await refreshCameras();
            }),
            button("History", async () => {
                await showPage("death-note"); $("filter-camera").value = String(c.id);
                offset = 0; await refreshHistory();
            }));
        if (c.enabled && ["ERROR","OFFLINE"].includes(c.status)) actions.append(button("Retry", async () => {
            await api("/shinigami/" + c.id + "/enable", {method:"POST"}); await refreshCameras();
        }));
        card.append(actions); list.append(card);
    }
}
async function refreshCameras() {
    const [list, settings] = await Promise.all([api("/shinigami"),api("/system/protocols")]);
    cameras = list; protocols = settings.protocols;
    const selected = $("camera-select").value || prefs.camera;
    options($("camera-select"), cameras.filter(c => c.enabled).map(c => [c.id,c.name + " (" + c.status + ")"]),selected,"Select camera");
    options($("protocol-select"),protocols.map(p => [p,p]),$("protocol-select").value || prefs.protocol);
    options($("filter-camera"),cameras.map(c => [c.id,c.name]),$("filter-camera").value,"All");
    options($("default-camera"),cameras.map(c => [c.id,c.name]),prefs.camera,"None");
    options($("default-protocol"),protocols.map(p => [p,p]),prefs.protocol,"Automatic");
    $("default-stats").checked = Boolean(prefs.stats);
    renderCameras();
}
async function showPage(page) {
    if (page !== "monitor" && player.current) player.stop("USER_STOP");
    for (const section of document.querySelectorAll("main section")) section.hidden = section.id !== page;
    for (const btn of document.querySelectorAll("nav button")) {
        if (btn.dataset.page === page) btn.setAttribute("aria-current","page");
        else btn.removeAttribute("aria-current");
    }
    if (page === "shinigami" || page === "monitor" || page === "settings") await refreshCameras();
    if (page === "death-note") { offset = 0; await refreshCameras(); await refreshHistory(); }
    if (page === "diagnostics") await refreshDiagnostics();
}
async function openForm(c = null) {
    const devices = await api("/devices/cameras");
    const items = devices.map(d => [d.identifier,d.label + " (" + d.kind + ")"]);
    if (c && !devices.some(d => d.identifier === c.device_identifier))
        items.push([c.device_identifier,c.device_identifier + " (unavailable)"]);
    options($("device"),items,c?.device_identifier,"Select device");
    $("camera-form").reset();
    if (c) $("device").value = c.device_identifier;
    $("edit-id").value = c?.id ?? "";
    $("name").value = c?.name ?? "";
    $("description").value = c?.description ?? "";
    $("width").value = c?.width ?? 1280;
    $("height").value = c?.height ?? 720;
    $("fps").value = c?.fps ?? 30;
    $("bitrate").value = c ? c.bitrate_kbps ?? "" : 2000;
    $("gop").value = c?.gop_size ?? "";
    $("enabled").checked = c?.enabled ?? true;
    $("form-title").textContent = c ? "Edit Shinigami" : "Summon a Shinigami";
    $("save-camera").textContent = c ? "Save" : "Summon";
    $("camera-form").hidden = false;
    $("camera-form").scrollIntoView({block:"nearest"});
}
function formatTime(value, estimated = false) {
    return value ? new Date(value).toLocaleString() + (estimated ? " (est.)" : "") : "—";
}
function duration(seconds) {
    const n = Math.floor(seconds || 0);
    return [Math.floor(n/3600),Math.floor(n/60)%60,n%60].map(x=>String(x).padStart(2,"0")).join(":");
}
async function refreshHistory() {
    const qs = new URLSearchParams({limit:String(pageSize),offset:String(offset)});
    for (const [id,key] of [["filter-camera","shinigami_id"],["filter-ip","ip_address"],["filter-status","status"],["filter-protocol","protocol"]]) {
        if ($(id).value.trim()) qs.set(key,$(id).value.trim());
    }
    for (const [id,key] of [["filter-from","started_from"],["filter-to","started_to"]]) {
        if ($(id).value) qs.set(key,new Date($(id).value).toISOString());
    }
    const rows = await api("/death-note?" + qs);
    const target = $("history"); target.replaceChildren();
    if (!rows.length) {
        const tr = element("tr"), td = element("td","No records"); td.colSpan = 9; tr.append(td); target.append(tr);
    }
    for (const row of rows) {
        const tr = element("tr");
        const values = [row.ip_address || "Unknown",row.shinigami_name,row.protocol,formatTime(row.started_at),
            formatTime(row.ended_at,row.end_time_estimated),duration(row.duration_seconds),
            row.status === "ACTIVE" ? "Alive" : row.status,row.cause_of_death || "—"];
        values.forEach((v,i) => tr.append(element("td",v,i===7?"cause":"")));
        const td = element("td"); td.append(button("Details",async () => displayObject("history-detail",await api("/death-note/"+row.id))));
        tr.append(td); target.append(tr);
    }
    $("page-number").textContent = "Page " + (Math.floor(offset/pageSize)+1);
    $("prev-history").disabled = offset === 0;
    $("next-history").disabled = rows.length < pageSize;
}
async function refreshDiagnostics() {
    // The journal remains queryable even if the SQLite status endpoint fails.
    const [status, journal] = await Promise.allSettled([api("/system/status"),api("/system/faults?limit=100")]);
    const overview = $("diagnostic-status");
    overview.textContent = status.status === "fulfilled"
        ? JSON.stringify({...status.value,faults:undefined},null,2)
        : "System status unavailable: " + status.reason.message;
    const table = $("fault-history");
    table.replaceChildren();
    if (journal.status === "rejected") {
        $("fault-summary").textContent = "Fault journal unavailable: " + journal.reason.message;
        return;
    }
    const j=journal.value;
    $("fault-summary").textContent = j.active.length + " active conditions · "
        + (j.journal_available ? "Local journal available" : "Journal storage unavailable; memory only");
    for (const event of j.recent) {
        const tr=element("tr");
        for (const value of [formatTime(event.at),event.severity,event.code,event.camera_id??"—",
                             event.state,event.source,event.count]) tr.append(element("td",value));
        table.append(tr);
    }
    if (!j.recent.length) {
        const tr=element("tr"), td=element("td","No recorded events"); td.colSpan=7; tr.append(td); table.append(tr);
    }
    $("fault-active").textContent = j.active.map(e => e.code + (e.camera_id ? " · Camera "+e.camera_id : "")).join("\n") || "No active conditions observed";
}
$("refresh-diagnostics").onclick=run(refreshDiagnostics);
let healthBusy=false;
async function refreshHealth() {
    if (healthBusy) return;
    healthBusy=true;
    try { await api("/health"); $("connection").textContent="Host available"; }
    catch { $("connection").textContent="Host unavailable / access denied"; }
    finally { healthBusy=false; }
}
setInterval(refreshHealth,10000);
for (const btn of document.querySelectorAll("nav button")) btn.addEventListener("click",run(()=>showPage(btn.dataset.page)));
$("refresh-monitor").onclick = run(refreshCameras);
$("refresh-cameras").onclick = run(refreshCameras);
$("new-camera").onclick = run(()=>openForm());
$("cancel-camera").onclick = ()=>{ $("camera-form").hidden = true; };
$("camera-form").onsubmit = run(async event => {
    event.preventDefault();
    const id = $("edit-id").value;
    const payload = {
        name:$("name").value.trim() || null, device_identifier:$("device").value,
        description:$("description").value || null, width:Number($("width").value),height:Number($("height").value),
        fps:Number($("fps").value),codec:"h264",bitrate_kbps:$("bitrate").value?Number($("bitrate").value):null,
        gop_size:$("gop").value?Number($("gop").value):null,enabled:$("enabled").checked
    };
    if (id && !confirm("Save changes? Stream settings may interrupt playback.")) return;
    $("save-camera").disabled = true;
    try {
        await api("/shinigami"+(id?"/"+id:""),{method:id?"PATCH":"POST",body:payload});
        $("camera-form").hidden = true; await refreshCameras();
    } finally { $("save-camera").disabled = false; }
});
$("play").onclick = run(async () => {
    const id = Number($("camera-select").value);
    if (!id) throw new Error("Select a Shinigami first");
    await player.start(id,$("protocol-select").value);
});
$("stop").onclick = ()=>player.stop("USER_STOP");
$("camera-select").onchange = run(async ()=>{
    if (player.current) {
        player.stop("CAMERA_SWITCH");
        if ($("camera-select").value) await player.start(Number($("camera-select").value),$("protocol-select").value);
    }
});
$("protocol-select").onchange = run(async ()=>{
    if (player.current) {
        player.stop("PROTOCOL_SWITCH");
        await player.start(Number($("camera-select").value),$("protocol-select").value);
    }
});
$("fullscreen").onclick = run(async ()=>{
    const screen = $("video").parentElement;
    if (document.fullscreenElement) await document.exitFullscreen();
    else if (screen.requestFullscreen) await screen.requestFullscreen();
    else if ($("video").webkitEnterFullscreen) $("video").webkitEnterFullscreen();
    else throw new Error("Fullscreen not supported");
});
$("toggle-stats").onclick = ()=>{ $("stats").hidden = !$("stats").hidden; };
$("refresh-history").onclick = run(async ()=>{offset=0;await refreshHistory();});
$("prev-history").onclick = run(async ()=>{offset=Math.max(0,offset-pageSize);await refreshHistory();});
$("next-history").onclick = run(async ()=>{offset+=pageSize;await refreshHistory();});
$("save-settings").onclick = run(async ()=>{
    prefs = {camera:$("default-camera").value,protocol:$("default-protocol").value,stats:$("default-stats").checked};
    localStorage.setItem(prefsKey,JSON.stringify(prefs)); $("stats").hidden=!prefs.stats; say("Settings saved");
});
window.addEventListener("pagehide",()=>{ if (player.current) player.stop("PAGE_EXIT"); });
setInterval(()=>{ if (!$("stats").hidden) $("stats").textContent=JSON.stringify(player.getStats(),null,2); },1000);
$("stats").hidden = !prefs.stats;
run(async ()=>{
    await refreshHealth(); await refreshCameras();
})().catch(()=>{});
