import {$,say,run,options,element,button,displayObject} from "./dom.js";
import {api} from "../api/http-client.js";
const prefsKey = "snr.preferences";
function readPrefs() {
    try { return JSON.parse(localStorage.getItem(prefsKey) || "{}") || {}; }
    catch { return {}; }
}
export function createSettings(accessEpoch) {
    let prefs = readPrefs();
    const scan=$("find-misa"), results=$("misa-results");
    scan.onclick=run(async ()=>{
        const epoch=accessEpoch();
        scan.disabled=true;
        results.textContent="Misa 탐색 중…";
        try {
            const {state,items}=await api("/system/discovery",{method:"POST"});
            if (epoch!==accessEpoch()) return;
            results.textContent=({disabled:"호스트에서 탐색을 활성화하세요.",busy:"이미 탐색 중입니다.",
                unavailable:"전용 네트워크를 확인하세요."})[state] || (items.length?"":"발견된 Misa가 없습니다.");
            for (const row of items) {
                const status=row.conflict?"ID 중복":row.compatible?"규격 일치":"규격 불일치";
                results.append(element("p",row.name+" ("+row.id+") · v"+row.version+" · "+status));
            }
        } catch(e) {
            if (epoch===accessEpoch()) { results.textContent="탐색 실패"; throw e; }
        }
        finally { scan.disabled=false; }
    });
    $("save-settings").onclick = run(async ()=>{
    prefs = {camera:$("default-camera").value,protocol:$("default-protocol").value,stats:$("default-stats").checked};
    localStorage.setItem(prefsKey,JSON.stringify(prefs)); $("stats").hidden=!prefs.stats; say("Settings saved");
});
    $("stats").hidden = !prefs.stats;
    return {get:()=>prefs};
}
