import {mediaRequest,decryptMedia} from "./auth.js";

export function makeEncryptedLoader(onFatal) {
    return class EncryptedLoader {
        constructor() {
            const timing=()=>({start:0,first:0,end:0});
            this.stats={aborted:false,loaded:0,total:0,retry:0,chunkCount:0,bwEstimate:0,
                loading:timing(),parsing:timing(),buffering:timing()};
            this.context=null; this.controller=null; this.callbacks=null;
            this.timer=null; this.completed=false; this.response=null;
        }
        load(context,config,callbacks) {
            this.context=context; this.callbacks=callbacks;
            this.controller=new AbortController();
            const stats=this.stats;
            stats.loading.start=performance.now();
            const timeout=config.loadPolicy?.maxLoadTimeMs||config.timeout||20000;
            this.timer=setTimeout(()=>{
                if (this.completed) return;
                this.completed=true; this.controller.abort();
                callbacks.onTimeout?.(stats,context,null);
            },timeout);
            this.run(context,callbacks).catch(error=>{
                if (this.completed) return;
                this.completed=true; clearTimeout(this.timer);
                callbacks.onError?.({code:0,text:"Encrypted media request failed"},context,null,stats);
                onFatal("Encrypted media rejected","CRY_DECRYPTION_FAILED");
            });
        }
        async run(context,callbacks) {
            const url=new URL(context.url,location.origin);
            if (url.origin!==location.origin || !/^\/streams\/secure\/live\/camera-[1-9][0-9]*\/[A-Za-z0-9_-][A-Za-z0-9_.-]{0,159}\.(m3u8|mp4|m4s|ts)$/.test(url.pathname)
                ||url.search||url.hash||context.rangeEnd>0||context.rangeStart>0)
                throw new Error("Unsupported encrypted media URL");
            const request=await mediaRequest(url.pathname);
            const response=await fetch(url.pathname,{credentials:"same-origin",cache:"no-store",redirect:"error",
                headers:request.headers,signal:this.controller.signal});
            this.response=response;
            this.stats.loading.first=performance.now();
            if (!response.ok||!response.headers.get("Content-Type")?.startsWith("application/octet-stream"))
                throw new Error("Encrypted response required");
            const cipher=await response.arrayBuffer();
            const clear=await decryptMedia(request.session,request.aad,cipher);
            if (this.completed) return;
            const data=context.responseType==="arraybuffer"?clear:new TextDecoder("utf-8",{fatal:true}).decode(clear);
            this.completed=true; clearTimeout(this.timer);
            this.stats.loaded=this.stats.total=clear.byteLength;
            this.stats.loading.end=performance.now();
            callbacks.onSuccess({url:url.href,data,code:response.status},this.stats,context,response);
        }
        abort() {
            if (this.completed) return;
            this.completed=true; clearTimeout(this.timer); this.stats.aborted=true; this.controller?.abort();
            this.callbacks?.onAbort?.(this.stats,this.context,null);
        }
        destroy() { this.abort(); this.callbacks=null; this.context=null; this.response=null; }
        getCacheAge() { return null; }
        getResponseHeader(name) { return this.response?.headers.get(name)||null; }
    };
}
