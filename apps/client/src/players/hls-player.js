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

