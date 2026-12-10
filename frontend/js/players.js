// Protocol-specific implementations are isolated from the UI.
export class HlsPlayer {
    constructor(video, onError) { this.video = video; this.onError = onError; this.hls = null; }
    async connect(url, protocol) {
        if (window.Hls?.isSupported()) {
            this.hls = new window.Hls({lowLatencyMode: protocol === "LL-HLS", enableWorker: true});
            this.hls.on(window.Hls.Events.ERROR, (_, data) => {
                if (data.fatal) this.onError("HLS: " + data.details);
            });
            this.hls.on(window.Hls.Events.MEDIA_ATTACHED, () => this.hls?.loadSource(url));
            this.hls.attachMedia(this.video);
        } else if (this.video.canPlayType("application/vnd.apple.mpegurl")) {
            this.video.src = url;
        } else {
            throw new Error("HLS is not supported; install the local hls.js asset");
        }
        await this.video.play();
    }
    disconnect() { this.hls?.destroy(); this.hls = null; }
}

export class WebRTCPlayer {
    constructor(video, onError) {
        this.video = video; this.onError = onError;
        this.pc = null; this.sessionUrl = null; this.closed = false;
        this.controller = new AbortController();
    }
    async connect(url) {
        // Experimental WHEP with complete SDP (no public ICE/STUN servers).
        this.pc = new RTCPeerConnection({iceServers: []});
        const pc = this.pc;
        pc.addTransceiver("video", {direction: "recvonly"});
        pc.ontrack = event => {
            if (!this.closed) {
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
        const header = response.headers.get("Location");
        if (!header) throw new Error("WHEP session location missing");
        const session = new URL(header, target);
        if (session.origin !== location.origin || !session.pathname.startsWith(target.pathname + "/"))
            throw new Error("Unsafe WHEP session location");
        this.sessionUrl = session.href;
        if (this.closed) { this.disconnect(); return; }
        await pc.setRemoteDescription({type:"answer", sdp:await response.text()});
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
