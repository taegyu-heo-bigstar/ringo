import {$,say,run,options,element,button,displayObject,skeletonCard} from "./dom.js";
import {api} from "../api/http-client.js";
export function createCameras({player,showPage,history,settingsView,canManage}) {
    let cameras=[], protocols=[], hostIngress=false, generation=0;
function createEmptyCameraState() {
    const box = element("div", undefined, "empty-state");
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "1.75");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    svg.setAttribute("aria-hidden", "true");
    const body = document.createElementNS(ns, "rect");
    body.setAttribute("x", "2");
    body.setAttribute("y", "6");
    body.setAttribute("width", "14");
    body.setAttribute("height", "12");
    body.setAttribute("rx", "2");
    const lens = document.createElementNS(ns, "path");
    lens.setAttribute("d", "m16 10 6-3v10l-6-3z");
    svg.append(body, lens);
    box.append(
        svg,
        element("p", "No cameras available.", "empty-state-title"),
        element("p", "활성화되었거나 접근 권한이 있는 카메라가 없습니다.", "muted")
    );
    return box;
}
function renderCameras() {
    const list = $("camera-list");
    list.replaceChildren();
    if (!cameras.length) list.append(createEmptyCameraState());
    for (const c of cameras) {
        const card = element("article", undefined, "camera-card");
        const head = element("div", undefined, "camera-card-head");
        const statusKey = String(c.status || "unknown").toLowerCase().replace(/[^a-z0-9_-]/g, "");
        head.append(
            element("h3", c.name),
            element("p", c.status, "status-badge status-" + statusKey)
        );
        card.append(head,
            element("p", c.width + " × " + c.height + " · " + c.fps + " FPS · " + c.codec, "muted"));
        const actions = element("div", undefined, "toolbar");
        const view = button("View", async () => {
            await showPage("monitor"); $("camera-select").value = String(c.id);
        });
        view.disabled = !c.enabled;
        actions.append(view, button("Details", async () => {
            const epoch=generation, details=await api("/shinigami/" + c.id);
            if (epoch===generation) displayObject("camera-detail", details);
        }));
        if (canManage()) actions.append(
            button("Edit", () => openForm(c)),
            button(c.enabled ? "Disable" : "Enable", async () => {
                if (c.enabled && !confirm("Disable this camera and stop its stream?")) return;
                if (player.current?.cameraId === c.id) player.stop("USER_STOP");
                await api("/shinigami/" + c.id + (c.enabled ? "/disable" : "/enable"), {method:"POST"});
                await refreshCameras();
            }),
            button("History", async () => {
                await showPage("death-note"); $("filter-camera").value = String(c.id);
                history.reset(); await history.refresh();
            }));
        if (canManage() && c.source_type === "host" && hostIngress) actions.append(button("Download publisher config", async () => {
            if (!confirm("Issue a publisher password? Any previous publisher config for this camera will stop working.")) return;
            const data = await api("/shinigami/" + c.id + "/publish-credentials", {method:"POST"});
            const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], {type:"application/json"}));
            const link = document.createElement("a");
            link.href = url;
            link.download = c.name + "-publisher.json";
            link.click();
            setTimeout(() => URL.revokeObjectURL(url), 1000);
        }));
        if (canManage() && c.source_type !== "host" && c.enabled && ["ERROR","OFFLINE"].includes(c.status)) actions.append(button("Retry", async () => {
            await api("/shinigami/" + c.id + "/enable", {method:"POST"}); await refreshCameras();
        }));
        card.append(actions); list.append(card);
    }
}
async function refreshCameras() {
    const epoch=generation;
    const cameraList = $("camera-list");
    if (!cameras.length) cameraList.replaceChildren(skeletonCard(), skeletonCard(), skeletonCard());
    let list, settings;
    try {
        [list, settings] = await Promise.all([api("/shinigami"),api("/system/protocols")]);
    } catch (e) {
        if (epoch===generation && cameraList.querySelector(".skeleton-card")) {
            cameraList.replaceChildren();
        }
        throw e;
    }
    if (epoch!==generation) return;
    cameras = list; protocols = settings.protocols;
    hostIngress = Boolean(settings.host_rtsp_port);
    const selected = $("camera-select").value || settingsView.get().camera;
    options($("camera-select"), cameras.filter(c => c.enabled).map(c => [c.id,c.name + " (" + c.status + ")"]),selected,"Select camera");
    options($("protocol-select"),protocols.map(p => [p,p]),$("protocol-select").value || settingsView.get().protocol);
    options($("filter-camera"),cameras.map(c => [c.id,c.name]),$("filter-camera").value,"All");
    options($("default-camera"),cameras.map(c => [c.id,c.name]),settingsView.get().camera,"None");
    options($("default-protocol"),protocols.map(p => [p,p]),settingsView.get().protocol,"Automatic");
    $("default-stats").checked = Boolean(settingsView.get().stats);
    renderCameras();
}
async function openForm(c = null) {
    if (!canManage()) return;
    const epoch=generation;
    const devices = c?.source_type === "host" ? [] : await api("/devices/cameras");
    if (epoch!==generation || !canManage()) return;
    const items = devices.map(d => [d.identifier,d.label + " (" + d.kind + ")"]);
    if (c && c.source_type !== "host" && !devices.some(d => d.identifier === c.device_identifier))
        items.push([c.device_identifier,c.device_identifier + " (unavailable)"]);
    options($("device"),items,c?.device_identifier,"Select device");
    $("camera-form").reset();
    if (c && c.source_type !== "host") $("device").value = c.device_identifier;
    $("camera-source-field").hidden = !hostIngress && c?.source_type !== "host";
    $("camera-source").value = c?.source_type ?? "device";
    $("camera-source").disabled = Boolean(c);
    showDeviceField();
    $("edit-id").value = c?.id ?? "";
    $("name").value = c?.name ?? "";
    $("description").value = c?.description ?? "";
    $("width").value = c?.width ?? 1280;
    $("height").value = c?.height ?? 720;
    $("fps").value = c?.fps ?? 30;
    $("bitrate").value = c ? c.bitrate_kbps ?? "" : 2000;
    $("gop").value = c?.gop_size ?? "";
    $("enabled").checked = c?.enabled ?? true;
    $("form-title").textContent = c ? "Edit Shinigami (Camera)" : "Summon (Add Camera)";
    $("save-camera").textContent = c ? "Save" : "Summon (Add Camera)";
    $("camera-form").hidden = false;
    $("camera-form").scrollIntoView({block:"nearest"});
}
function showDeviceField() {
    const host = $("camera-source").value === "host";
    $("camera-device-field").hidden = host;
    $("device").required = !host;
}
$("camera-source").onchange = showDeviceField;
$("refresh-cameras").onclick = run(refreshCameras);
$("new-camera").onclick = run(()=>openForm());
$("cancel-camera").onclick = ()=>{ $("camera-form").hidden = true; };
$("camera-form").onsubmit = run(async event => {
    event.preventDefault();
    if (!canManage()) return;
    const id = $("edit-id").value;
    const payload = {
        name:$("name").value.trim() || null,
        description:$("description").value || null, width:Number($("width").value),height:Number($("height").value),
        fps:Number($("fps").value),codec:"h264",bitrate_kbps:$("bitrate").value?Number($("bitrate").value):null,
        gop_size:$("gop").value?Number($("gop").value):null,enabled:$("enabled").checked
    };
    if (!id) payload.source_type = $("camera-source").value;
    if ($("camera-source").value === "device") payload.device_identifier = $("device").value;
    if (id && !confirm("Save changes? Stream settings may interrupt playback.")) return;
    $("save-camera").disabled = true;
    try {
        await api("/shinigami"+(id?"/"+id:""),{method:id?"PATCH":"POST",body:payload});
        $("camera-form").hidden = true; await refreshCameras();
    } finally { $("save-camera").disabled = false; }
});
    function clear() {
        generation++;
        cameras=[];protocols=[];hostIngress=false;
        $("camera-list").replaceChildren();
        $("camera-detail").replaceChildren();
        $("camera-detail").hidden=true;
        $("camera-form").reset();
        $("camera-form").hidden=true;
        for (const id of ["device","camera-select","filter-camera","default-camera","protocol-select","default-protocol"])
            $(id).replaceChildren();
    }
    return {refresh:refreshCameras,clear};
}
