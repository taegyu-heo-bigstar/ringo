import {api} from "../api/http-client.js";
export async function openSession(p) {
        if (p.closed || p.sid || p.creating) return;
        p.creating = true;
        try {
            const data = await api("/sessions", {method:"POST",body:{shinigami_id:p.cameraId,protocol:p.protocol}});
            if (p.closed || this.current !== p) {
                await api("/sessions/" + data.session_id + "/close", {method:"POST",body:{reason:p.reason || "USER_STOP"},keepalive:true});
                return;
            }
            p.sid = data.session_id;
            p.lastTime = this.video.currentTime;
            clearInterval(p.heartbeat);
            p.heartbeat = setInterval(() => this.heartbeat(p), data.heartbeat_seconds * 1000);
        } finally { p.creating = false; }
    }
export async function heartbeat(p) {
        if (this.current !== p || p.closed || p.busy || this.video.paused ||
            this.video.readyState < 2 || this.video.currentTime === p.lastTime) return;
        p.lastTime = this.video.currentTime;
        p.busy = true;
        try {
            if (!p.sid) await this.openSession(p);
            else await api("/sessions/" + p.sid + "/heartbeat", {method:"POST"});
        } catch (e) {
            if (e.status === 409) {
                p.sid = null;
                try { await this.openSession(p); } catch (err) { if (!p.closed) this.onError(err.message); }
            } else if (!p.closed) { this.report("SES_RECORD_FAILED",p.cameraId); this.onError("Session heartbeat: " + e.message); }
        } finally { p.busy = false; }
    }
export function closeSession(p,reason) {
    if (p.sid) api("/sessions/" + p.sid + "/close", {method:"POST",body:{reason},keepalive:true})
        .catch(e => { if (reason !== "PAGE_EXIT") { this.report("SES_RECORD_FAILED",p.cameraId); this.onError("Session close: " + e.message); } });
}
