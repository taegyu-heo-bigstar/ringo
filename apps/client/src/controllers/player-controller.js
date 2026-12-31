import {api} from "../api/http-client.js";
import {reportFault} from "../api/fault-reporter.js";
import {openSession, heartbeat, closeSession} from "./session-controller.js";
import {HlsPlayer} from "../players/hls-player.js";
import {WebRTCPlayer} from "../players/webrtc-player.js";
import {requiresCrypto,activeSession} from "../crypto/auth.js";
import {PROFILE} from "../crypto/keys.js";

// Per-player measurement window. Samples are a small bounded ring, never a full history.
const WINDOW_MS = 2000, SAMPLE_MS = 250, MAX_SAMPLES = 12, MIN_SPAN_MS = 500;

export class PlayerController {
    constructor(video, onStatus, onError) {
        this.video = video; this.onStatus = onStatus; this.onError = onError; this.current = null;
    }
    report(code, cameraId) {
        reportFault(code,cameraId);
    }
    async start(cameraId, protocol) {
        this.stop("USER_STOP");
        const p = {cameraId, protocol, player:null, sid:null, creating:false, heartbeat:null,
            startup:null, frame:null, lastTime:null, startTime:performance.now(), firstFrame:null,
            closed:false, listeners:[], busy:false, watchdog:null, lastAdvance:null, sample:null, buffering:false,
            meter:{rvfc:false, count:0, samples:[], dropBase:null, age:null, ageAt:0}};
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
            const dropped = this.video.getVideoPlaybackQuality?.()?.droppedVideoFrames;
            p.meter.dropBase = Number.isFinite(dropped) ? dropped : null;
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
        const sampleFrames = (now, count) => {
            const m = p.meter;
            if (count < m.count) m.samples.length = 0;
            m.count = count;
            const last = m.samples[m.samples.length-1];
            if (!last || now-last.t >= SAMPLE_MS) {
                m.samples.push({t:now, n:count});
                while (m.samples.length > MAX_SAMPLES || now-m.samples[0].t > WINDOW_MS) m.samples.shift();
            }
        };
        const resetMeter = () => { p.meter.samples.length = 0; p.meter.age = null; };
        // Runs once per presented frame while this player is active; cancelled in stop().
        const onFrame = (now, metadata) => {
            p.frame = null;
            if (!active()) return;
            firstFrame();
            const m = p.meter;
            m.rvfc = true;
            const presented = metadata?.presentedFrames;
            sampleFrames(now, Number.isFinite(presented) ? presented : m.count+1);
            if (p.protocol === "WebRTC") {
                // captureTime is the browser's estimate of the sender capture instant on the local clock.
                const capture = metadata?.captureTime;
                const shown = Number.isFinite(metadata?.expectedDisplayTime) ? metadata.expectedDisplayTime : now;
                const age = shown-capture;
                if (Number.isFinite(capture) && capture > 0 && age > 0 && age < 60000) {
                    m.age = m.age === null ? age : m.age+(age-m.age)*0.1;
                    m.ageAt = now;
                }
            }
            p.frame = this.video.requestVideoFrameCallback(onFrame);
        };
        listen("playing", () => {
            if (!active()) return;
            p.buffering = false;
            if (p.firstFrame !== null) this.onStatus("Live");
            if (typeof this.video.requestVideoFrameCallback === "function") {
                if (p.frame === null) p.frame = this.video.requestVideoFrameCallback(onFrame);
            } else firstFrame();
        });
        listen("waiting", () => { if (active()) { p.buffering = true; this.onStatus("Buffering…"); } });
        const visibility = () => { p.lastAdvance=performance.now(); p.sample=null; resetMeter(); };
        document.addEventListener("visibilitychange",visibility);
        p.visibility = visibility;
        p.watchdog = setInterval(() => {
            if (!active() || p.firstFrame === null) return;
            const now = performance.now();
            // Background/mobile throttling and an intentional pause are not faults.
            if (document.hidden || this.video.paused) {
                p.lastAdvance=now; p.sample=null; resetMeter(); return;
            }
            const quality = this.video.getVideoPlaybackQuality?.();
            const decoded = quality?.totalVideoFrames;
            const dropped = quality?.droppedVideoFrames;
            const counted = Number.isFinite(decoded) && decoded > 0 && Number.isFinite(dropped);
            const sample = counted ? decoded-dropped : this.video.currentTime;
            // Fallback FPS source for browsers without requestVideoFrameCallback.
            if (!p.meter.rvfc && counted) sampleFrames(now, sample);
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
            const encrypted=endpoint.encryption_profile===PROFILE;
            if (requiresCrypto() || endpoint.encryption_profile) {
                if (!encrypted || protocol!=="HLS" || !url.pathname.startsWith("/streams/secure/")) {
                    error("Encryption policy mismatch","CRY_DOWNGRADE_REJECTED");return;
                }
                activeSession();
            } else if (url.pathname.startsWith("/streams/secure/")) {
                error("Invalid media profile","CRY_DOWNGRADE_REJECTED");return;
            }
            p.encrypted=encrypted;
            p.player = protocol === "WebRTC" ? new WebRTCPlayer(this.video, error) : new HlsPlayer(this.video, error,encrypted);
            await p.player.connect(url.pathname + url.search, protocol);
        } catch (e) { error(e.message, e instanceof TypeError ? "NET_API_UNAVAILABLE" : "PLY_PLAYBACK_FAILED"); }
    }
    openSession(p) { return openSession.call(this,p); }
    heartbeat(p) { return heartbeat.call(this,p); }
    stop(reason = "USER_STOP") {
        const p = this.current;
        this.current = null;
        if (p) {
            p.closed = true; p.reason = reason;
            clearTimeout(p.startup); clearInterval(p.heartbeat); clearInterval(p.watchdog);
            if (p.visibility) document.removeEventListener("visibilitychange",p.visibility);
            if (p.frame !== null && this.video.cancelVideoFrameCallback) this.video.cancelVideoFrameCallback(p.frame);
            p.frame = null;
            for (const [event, handler] of p.listeners) this.video.removeEventListener(event, handler);
            p.player?.disconnect();
            closeSession.call(this,p,reason);
        }
        this.video.pause();
        this.video.srcObject = null;
        this.video.removeAttribute("src");
        this.video.load();
        this.onStatus("Stopped");
    }
    measuredFps(p, now) {
        if (!p || p.firstFrame == null || document.hidden || this.video.paused) return "N/A";
        const m = p.meter;
        if (!m.samples.length) return "N/A";
        const oldest = m.samples.find(s => s.t >= now-WINDOW_MS);
        // Samples exist but none are recent: no frame was presented in the window.
        if (!oldest) return 0;
        const span = now-oldest.t;
        if (span < MIN_SPAN_MS) return "N/A";
        return Math.round((m.count-oldest.n)/span*10000)/10;
    }
    getStats() {
        const p = this.current, v = this.video, q = v.getVideoPlaybackQuality?.();
        const now = performance.now(), m = p?.meter, dropped = q?.droppedVideoFrames;
        return {
            Protocol: p?.protocol ?? "N/A",
            "Application encryption": p?.firstFrame!=null ? (p.encrypted?"AES-256-GCM (experimental)":"OFF") : "Not verified",
            Resolution: v.videoWidth ? v.videoWidth + " × " + v.videoHeight : "N/A",
            "Dropped frames": Number.isFinite(dropped)
                ? (m?.dropBase != null && dropped >= m.dropBase ? dropped-m.dropBase : dropped) : "N/A",
            "Startup time (ms)": p?.firstFrame != null ? Math.round(p.firstFrame - p.startTime) : "N/A",
            "Elapsed (seconds)": p?.firstFrame != null ? Math.round((performance.now()-p.firstFrame)/1000) : "N/A",
            FPS: this.measuredFps(p, now), Bitrate: "N/A",
            "WebRTC estimated capture age (ms)": p?.protocol === "WebRTC" && m.age !== null && now-m.ageAt <= WINDOW_MS
                ? (Math.round(m.age) || "<1") : "N/A",
            "End-to-end latency": "N/A"
        };
    }
}
