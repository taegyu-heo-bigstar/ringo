import {$,say,run,options,element,button,displayObject} from "./dom.js";
import {api} from "../api/http-client.js";
export function bindMonitor(player,cameras) {
    $("refresh-monitor").onclick=run(cameras.refresh);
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
window.addEventListener("pagehide",()=>{ if (player.current) player.stop("PAGE_EXIT"); });
setInterval(()=>{ if (!$("stats").hidden) $("stats").textContent=JSON.stringify(player.getStats(),null,2); },1000);
}
