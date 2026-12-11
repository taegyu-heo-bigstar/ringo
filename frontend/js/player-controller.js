import {api} from "./api-client.js";
import {HlsPlayer, WebRTCPlayer} from "./players.js";

export class PlayerController {
    constructor(video, onStatus, onError) {
        this.video = video; this.onStatus = onStatus; this.onError = onError; this.current = null;
    }
    report(code, cameraId) {
        // Best effort only: a disconnected client cannot deliver an event.
        api("/system/faults/client",{method:"POST",body:{code,camera_id:cameraId},keepalive:true}).catch(()=>{});
    }
    async start(cameraId, protocol) {
        this.stop("USER_STOP");
        const p = {cameraId, protocol, player:null, sid:null, creating:false, heartbeat:null,
            startup:null, frame:null, lastTime:null, startTime:performance.now(), firstFrame:null,
            closed:false, listeners:[], busy:false, watchdog:null, lastAdvance:null, sample:null, buffering:false};
        this.current = p;
        const active = () => this.current === p && !p.closed;
        const error = (message, code="PLY_PLAYBACK_FAILED") => {
            if (active()) {
                this.report(code,p.cameraId);
                this.stop("PLAYBACK_ERROR");
                this.onStatus("Connection failed");
                this.onError(code + ": " + message);
            }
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
            p.lastAdvance = performance.now();
            // Keep trying to establish a session even if its first creation fails.
            p.heartbeat = setInterval(() => this.heartbeat(p), 15000);
            this.openSession(p).catch(e => {
                if (active()) {
                    this.report("SES_RECORD_FAILED",p.cameraId);
                    this.onError("Session logging: " + e.message);
                }
            });
        };
        listen("playing", () => {
            if (!active()) return;
            p.buffering = false;
            if (p.firstFrame !== null) { this.onStatus("Live"); return; }
            if (typeof this.video.requestVideoFrameCallback === "function") {
                if (p.frame === null) p.frame = this.video.requestVideoFrameCallback(firstFrame);
            } else firstFrame();
        });
        listen("waiting", () => { if (active()) { p.buffering = true; this.onStatus("Buffering…"); } });
        const visibility = () => { p.lastAdvance=performance.now(); p.sample=null; };
        document.addEventListener("visibilitychange",visibility);
        p.visibility = visibility;
        p.watchdog = setInterval(() => {
            if (!active() || p.firstFrame === null) return;
            const now = performance.now();
            // Background/mobile throttling and an intentional pause are not faults.
            if (document.hidden || this.video.paused) {
                p.lastAdvance=now; p.sample=null; return;
            }
            const quality = this.video.getVideoPlaybackQuality?.();
            const decoded = quality?.totalVideoFrames;
            const dropped = quality?.droppedVideoFrames;
            const sample = Number.isFinite(decoded) && decoded > 0 && Number.isFinite(dropped)
                ? decoded-dropped : this.video.currentTime;
            if (p.sample === null || sample !== p.sample) {
                p.sample=sample; p.lastAdvance=now;
            } else if (now-p.lastAdvance >= 20000) {
                error(p.buffering ? "Buffering exceeded 20 seconds" : "No playback progress for 20 seconds",
                      p.buffering ? "PLY_BUFFER_TIMEOUT" : "PLY_FRAME_FREEZE");
            }
        },1000);
        listen("error", () => error("Video playback failed"));
        listen("ended", () => { if (active()) this.stop("USER_STOP"); });
        this.onStatus("Connecting…");
        p.startup = setTimeout(() => error("No video frame received within 30 seconds","PLY_START_TIMEOUT"), 30000);
        try {
            const endpoints = await api("/shinigami/" + cameraId + "/endpoints");
            if (!active()) return;
            const endpoint = endpoints.find(e => e.protocol === protocol);
            if (!endpoint) { error("Protocol unavailable","PLY_PROTOCOL_UNAVAILABLE"); return; }
            const url = new URL(endpoint.url, location.origin);
            if (url.origin !== location.origin || !url.pathname.startsWith("/streams/"))
                { error("Invalid media endpoint","PLY_UNSAFE_ENDPOINT"); return; }
            p.player = protocol === "WebRTC" ? new WebRTCPlayer(this.video, error) : new HlsPlayer(this.video, error);
            await p.player.connect(url.pathname + url.search, protocol);
        } catch (e) { error(e.message, e instanceof TypeError ? "NET_API_UNAVAILABLE" : "PLY_PLAYBACK_FAILED"); }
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
            clearInterval(p.heartbeat);
            p.heartbeat = setInterval(() => this.heartbeat(p), data.heartbeat_seconds * 1000);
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
            } else if (!p.closed) { this.report("SES_RECORD_FAILED",p.cameraId); this.onError("Session heartbeat: " + e.message); }
        } finally { p.busy = false; }
    }
    stop(reason = "USER_STOP") {
        const p = this.current;
        this.current = null;
        if (p) {
            p.closed = true; p.reason = reason;
            clearTimeout(p.startup); clearInterval(p.heartbeat); clearInterval(p.watchdog);
            if (p.visibility) document.removeEventListener("visibilitychange",p.visibility);
            if (p.frame !== null && this.video.cancelVideoFrameCallback) this.video.cancelVideoFrameCallback(p.frame);
            for (const [event, handler] of p.listeners) this.video.removeEventListener(event, handler);
            p.player?.disconnect();
            if (p.sid) api("/sessions/" + p.sid + "/close", {method:"POST",body:{reason},keepalive:true})
                .catch(e => { if (reason !== "PAGE_EXIT") { this.report("SES_RECORD_FAILED",p.cameraId); this.onError("Session close: " + e.message); } });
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
