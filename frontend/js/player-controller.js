import {api} from "./api-client.js";
import {HlsPlayer, WebRTCPlayer} from "./players.js";

export class PlayerController {
    constructor(video, onStatus, onError) {
        this.video = video; this.onStatus = onStatus; this.onError = onError; this.current = null;
    }
    async start(cameraId, protocol) {
        this.stop("USER_STOP");
        const p = {cameraId, protocol, player:null, sid:null, creating:false, heartbeat:null,
            startup:null, frame:null, lastTime:null, startTime:performance.now(), firstFrame:null,
            closed:false, listeners:[], busy:false};
        this.current = p;
        const active = () => this.current === p && !p.closed;
        const error = message => {
            if (active()) { this.stop("PLAYBACK_ERROR"); this.onStatus("Connection failed"); this.onError(message); }
        };
        const listen = (event, handler) => {
            this.video.addEventListener(event, handler);
            p.listeners.push([event,handler]);
        };
        const firstFrame = () => {
            if (!active() || p.firstFrame !== null) return;
            p.firstFrame = performance.now();
            clearTimeout(p.startup);
            this.onStatus("Live");
            this.openSession(p).catch(e => { if (active()) this.onError("Session logging: " + e.message); });
        };
        listen("playing", () => {
            if (!active()) return;
            if (p.firstFrame !== null) { this.onStatus("Live"); return; }
            if (typeof this.video.requestVideoFrameCallback === "function") {
                if (p.frame === null) p.frame = this.video.requestVideoFrameCallback(firstFrame);
            } else firstFrame();
        });
        listen("waiting", () => { if (active()) this.onStatus("Buffering…"); });
        listen("error", () => error("Video playback failed"));
        listen("ended", () => { if (active()) this.stop("USER_STOP"); });
        this.onStatus("Connecting…");
        p.startup = setTimeout(() => error("No video frame received within 30 seconds"), 30000);
        try {
            const endpoints = await api("/shinigami/" + cameraId + "/endpoints");
            if (!active()) return;
            const endpoint = endpoints.find(e => e.protocol === protocol);
            if (!endpoint) throw new Error("Protocol unavailable");
            const url = new URL(endpoint.url, location.origin);
            if (url.origin !== location.origin || !url.pathname.startsWith("/streams/"))
                throw new Error("Invalid media endpoint");
            p.player = protocol === "WebRTC" ? new WebRTCPlayer(this.video, error) : new HlsPlayer(this.video, error);
            await p.player.connect(url.pathname + url.search, protocol);
        } catch (e) { error(e.message); }
    }
    async openSession(p) {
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
            if (!p.heartbeat) p.heartbeat = setInterval(() => this.heartbeat(p), data.heartbeat_seconds * 1000);
        } finally { p.creating = false; }
    }
    async heartbeat(p) {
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
            } else if (!p.closed) this.onError("Session heartbeat: " + e.message);
        } finally { p.busy = false; }
    }
    stop(reason = "USER_STOP") {
        const p = this.current;
        this.current = null;
        if (p) {
            p.closed = true; p.reason = reason;
            clearTimeout(p.startup); clearInterval(p.heartbeat);
            if (p.frame !== null && this.video.cancelVideoFrameCallback) this.video.cancelVideoFrameCallback(p.frame);
            for (const [event, handler] of p.listeners) this.video.removeEventListener(event, handler);
            p.player?.disconnect();
            if (p.sid) api("/sessions/" + p.sid + "/close", {method:"POST",body:{reason},keepalive:true})
                .catch(e => { if (reason !== "PAGE_EXIT") this.onError("Session close: " + e.message); });
        }
        this.video.pause();
        this.video.srcObject = null;
        this.video.removeAttribute("src");
        this.video.load();
        this.onStatus("Stopped");
    }
    getStats() {
        const p = this.current, v = this.video, q = v.getVideoPlaybackQuality?.();
        return {
            Protocol: p?.protocol ?? "N/A",
            Resolution: v.videoWidth ? v.videoWidth + " × " + v.videoHeight : "N/A",
            "Dropped frames": q?.droppedVideoFrames ?? "N/A",
            "Startup time (ms)": p?.firstFrame != null ? Math.round(p.firstFrame - p.startTime) : "N/A",
            "Elapsed (seconds)": p?.firstFrame != null ? Math.round((performance.now()-p.firstFrame)/1000) : "N/A",
            FPS: "N/A", Bitrate: "N/A", "End-to-end latency": "N/A"
        };
    }
}
