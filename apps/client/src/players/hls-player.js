import {makeEncryptedLoader} from "../crypto/hls-loader.js";
export class HlsPlayer {
    constructor(video, onError, encrypted=false) { this.video = video; this.onError = onError; this.hls = null; this.encrypted=encrypted; }
    async connect(url, protocol) {
        if (window.Hls?.isSupported()) {
            const config={lowLatencyMode: !this.encrypted && protocol === "LL-HLS", enableWorker: true};
            if (this.encrypted) Object.assign(config,{loader:makeEncryptedLoader(this.onError),progressive:false});
            this.hls = new window.Hls(config);
            this.hls.on(window.Hls.Events.ERROR, (_, data) => {
                if (data.fatal) this.onError("HLS: " + data.details);
            });
            this.hls.on(window.Hls.Events.MEDIA_ATTACHED, () => this.hls?.loadSource(url));
            this.hls.attachMedia(this.video);
        } else if (this.encrypted) {
            throw new Error("Encrypted HLS requires hls.js/MSE; native playback is not allowed");
        } else if (this.video.canPlayType("application/vnd.apple.mpegurl")) {
            this.video.src = url;
        } else {
            throw new Error("HLS is not supported; install the local hls.js asset");
        }
        await this.video.play();
    }
    disconnect() { this.hls?.destroy(); this.hls = null; }
}

