// The gateway rewrites MediaMTX's upstream Location to the camera's public WHEP path.
export function resolveWhepSession(header, target) {
    if (!header) throw new Error("WHEP session location missing");
    const session = new URL(header, target);
    const prefix = target.pathname.replace(/\/+$/, "") + "/";
    if (session.origin !== target.origin || session.search !== target.search ||
        !session.pathname.startsWith(prefix) ||
        !/^[A-Za-z0-9_-]+$/.test(session.pathname.slice(prefix.length))) {
        throw new Error("Unsafe WHEP session location");
    }
    return session.origin + session.pathname + session.search;
}

// Asks the browser for the smallest receive jitter buffer. This is only a hint: the browser
// may clamp or ignore it, and it guarantees no particular latency.
function preferLowLatency(receiver) {
    try {
        if (receiver && "jitterBufferTarget" in receiver) receiver.jitterBufferTarget = 0;
    } catch { /* unsupported value: keep browser default */ }
}

export class WebRTCPlayer {
    constructor(video, onError) {
        this.video = video; this.onError = onError;
        this.pc = null; this.sessionUrl = null; this.closed = false;
        this.controller = new AbortController();
    }
    async connect(url) {
        try {
            await this.negotiate(url);
        } catch (e) {
            // Release the peer connection and any WHEP session already opened on the server.
            this.disconnect();
            throw e;
        }
    }
    async negotiate(url) {
        // Experimental WHEP with complete SDP (no public ICE/STUN servers).
        this.pc = new RTCPeerConnection({iceServers: []});
        const pc = this.pc;
        const transceiver = pc.addTransceiver("video", {direction: "recvonly"});
        preferLowLatency(transceiver?.receiver);
        pc.ontrack = event => {
            if (!this.closed) {
                preferLowLatency(event.receiver);
                this.video.srcObject = event.streams[0] ?? new MediaStream([event.track]);
                this.video.play().catch(error => this.onError(error.message));
            }
        };
        pc.onconnectionstatechange = () => {
            if (!this.closed && pc.connectionState === "failed") this.onError("WebRTC connection failed");
        };
        await pc.setLocalDescription(await pc.createOffer());
        if (pc.iceGatheringState !== "complete") {
            await new Promise((resolve, reject) => {
                const cleanup = () => {
                    clearTimeout(timer);
                    pc.removeEventListener("icegatheringstatechange", check);
                    this.controller.signal.removeEventListener("abort", abort);
                };
                const check = () => { if (pc.iceGatheringState === "complete") { cleanup(); resolve(); } };
                const abort = () => { cleanup(); reject(new Error("Cancelled")); };
                const timer = setTimeout(() => { cleanup(); reject(new Error("ICE gathering timed out")); }, 8000);
                pc.addEventListener("icegatheringstatechange", check);
                this.controller.signal.addEventListener("abort", abort, {once:true});
                if (this.controller.signal.aborted) abort(); else check();
            });
        }
        if (this.closed) return;
        const target = new URL(url, location.origin);
        if (target.origin !== location.origin) throw new Error("External media URL rejected");
        const response = await fetch(target, {method:"POST", credentials:"same-origin",
            headers:{"Content-Type":"application/sdp"}, body:pc.localDescription.sdp,
            signal:this.controller.signal, redirect:"error"});
        if (response.status !== 201) throw new Error("WHEP negotiation failed: " + response.status);
        this.sessionUrl = resolveWhepSession(response.headers.get("Location"), target);
        if (this.closed) { this.disconnect(); return; }
        const sdp = await response.text();
        if (this.closed) { this.disconnect(); return; }
        await pc.setRemoteDescription({type:"answer", sdp});
        if (this.closed) this.disconnect();
    }
    disconnect() {
        this.closed = true;
        this.controller.abort();
        this.pc?.close();
        this.pc = null;
        if (this.sessionUrl) {
            fetch(this.sessionUrl, {method:"DELETE", credentials:"same-origin",
                keepalive:true, redirect:"error"}).catch(() => {});
            this.sessionUrl = null;
        }
    }
}
