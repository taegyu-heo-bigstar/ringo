import {$,say,run,options,element,button,displayObject} from "./dom.js";
import {api} from "../api/http-client.js";
import {formatTime} from "./death-note.js";
export function versionDrift(backend, gateway) {
    if (!backend?.version || !gateway?.version) return null;
    if (backend.version !== gateway.version) return true;
    if (!backend.revision || !gateway.revision) return null;
    if (backend.revision !== gateway.revision) return true;
    // Equal commits do not identify builds with local edits or unknown provenance.
    return backend.dirty === false && gateway.dirty === false ? false : null;
}

export function createDiagnostics(accessEpoch) {
async function refreshDiagnostics() {
    const epoch=accessEpoch();
    // The journal remains queryable even if the SQLite status endpoint fails.
    const [status, journal, serverVersion, gatewayVersion] = await Promise.allSettled([
        api("/system/status"),api("/system/faults?limit=100"),api("/version"),
        fetch("/version.json", {cache:"no-store", credentials:"same-origin"}).then(r => {
            if (!r.ok) throw new Error("gateway version unavailable");
            return r.json();
        })]);
    if (epoch!==accessEpoch()) return;
    const overview = $("diagnostic-status");
    overview.textContent = status.status === "fulfilled"
        ? JSON.stringify({...status.value,faults:undefined,
            backend_build:serverVersion.status==="fulfilled"?serverVersion.value:null,
            gateway_build:gatewayVersion.status==="fulfilled"?gatewayVersion.value:null,
            version_drift:versionDrift(serverVersion.value, gatewayVersion.value)},null,2)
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
    return {refresh:refreshDiagnostics};
}
