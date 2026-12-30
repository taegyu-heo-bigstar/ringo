import {$,say,run,options,element,button,displayObject,skeletonRows} from "./dom.js";
import {api} from "../api/http-client.js";
export function formatTime(value, estimated = false) {
    return value ? new Date(value).toLocaleString() + (estimated ? " (est.)" : "") : "—";
}
export function duration(seconds) {
    const n = Math.floor(seconds || 0);
    return [Math.floor(n/3600),Math.floor(n/60)%60,n%60].map(x=>String(x).padStart(2,"0")).join(":");
}
export function createHistory(accessEpoch) {
    let offset=0;
    const pageSize=50;
async function refreshHistory() {
    const epoch=accessEpoch();
    const qs = new URLSearchParams({limit:String(pageSize),offset:String(offset)});
    for (const [id,key] of [["filter-camera","shinigami_id"],["filter-ip","ip_address"],["filter-status","status"],["filter-protocol","protocol"]]) {
        if ($(id).value.trim()) qs.set(key,$(id).value.trim());
    }
    for (const [id,key] of [["filter-from","started_from"],["filter-to","started_to"]]) {
        if ($(id).value) qs.set(key,new Date($(id).value).toISOString());
    }
    const target = $("history");
    if (!target.children.length) target.replaceChildren(...skeletonRows(9, 3));
    let rows;
    try {
        rows = await api("/death-note?" + qs);
    } catch (e) {
        if (epoch===accessEpoch() && target.querySelector(".skeleton-row")) target.replaceChildren();
        throw e;
    }
    if (epoch!==accessEpoch()) return;
    target.replaceChildren();
    if (!rows.length) {
        const tr = element("tr", undefined, "empty-row"), td = element("td","No records"); td.colSpan = 9; tr.append(td); target.append(tr);
    }
    for (const row of rows) {
        const tr = element("tr");
        const statusLabel = row.status === "ACTIVE" ? "Alive" : row.status;
        const values = [row.ip_address || "Unknown",row.shinigami_name,row.protocol,formatTime(row.started_at),
            formatTime(row.ended_at,row.end_time_estimated),duration(row.duration_seconds),
            statusLabel,row.cause_of_death || "—"];
        values.forEach((v,i) => {
            if (i === 6) {
                const td = element("td");
                const statusKey = String(row.status || "unknown").toLowerCase().replace(/[^a-z0-9_-]/g, "");
                td.append(element("span", v, "status-badge status-" + statusKey));
                tr.append(td);
            } else {
                tr.append(element("td",v,i===7?"cause":""));
            }
        });
        const td = element("td"); td.append(button("Details", async () => {
            const detail = await api("/death-note/"+row.id);
            if (epoch===accessEpoch()) displayObject("history-detail", detail);
        }));
        tr.append(td); target.append(tr);
    }
    $("page-number").textContent = "Page " + (Math.floor(offset/pageSize)+1);
    $("prev-history").disabled = offset === 0;
    $("next-history").disabled = rows.length < pageSize;
}
$("refresh-history").onclick = run(async ()=>{offset=0;await refreshHistory();});
$("prev-history").onclick = run(async ()=>{offset=Math.max(0,offset-pageSize);await refreshHistory();});
$("next-history").onclick = run(async ()=>{offset+=pageSize;await refreshHistory();});
    return {refresh:refreshHistory,reset:()=>{offset=0;}};
}
