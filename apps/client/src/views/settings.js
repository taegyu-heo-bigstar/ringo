import {$,say,run,options,element,button,displayObject} from "./dom.js";
import {api} from "../api/http-client.js";
const prefsKey = "snr.preferences";
function readPrefs() {
    try { return JSON.parse(localStorage.getItem(prefsKey) || "{}") || {}; }
    catch { return {}; }
}
export function createSettings() {
    let prefs = readPrefs();
    $("save-settings").onclick = run(async ()=>{
    prefs = {camera:$("default-camera").value,protocol:$("default-protocol").value,stats:$("default-stats").checked};
    localStorage.setItem(prefsKey,JSON.stringify(prefs)); $("stats").hidden=!prefs.stats; say("Settings saved");
});
    $("stats").hidden = !prefs.stats;
    return {get:()=>prefs};
}
