import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {CLIENT_CODES,CATALOG} from "../dist/js/contracts/fault-codes.js";
import {api,ApiError} from "../src/api/http-client.js";
import {formatTime,duration} from "../src/views/death-note.js";
import {HlsPlayer} from "../src/players/hls-player.js";
import {WebRTCPlayer} from "../src/players/webrtc-player.js";

test("generated fault definitions match the shared contract",async ()=>{
    const contract=JSON.parse(await readFile(new URL("../../../contracts/fault-codes.json",import.meta.url),"utf8"));
    assert.deepEqual(CATALOG,Object.fromEntries(Object.entries(contract.codes).map(([k,v])=>[k,v.severity])));
    assert.deepEqual(CLIENT_CODES,Object.keys(contract.codes).filter(k=>contract.codes[k].client_reportable));
    assert.equal(CLIENT_CODES.includes("SEC_ACCESS_DENIED"),false);
});

test("API preserves same-origin route and JSON write",async t=>{
    const original=globalThis.fetch;
    t.after(()=>{globalThis.fetch=original;});
    globalThis.fetch=async (url,opts)=>{
        assert.equal(url,"/api/v1/sessions/abc/heartbeat");
        assert.equal(opts.credentials,"same-origin");
        assert.equal(opts.headers["Content-Type"],"application/json");
        assert.equal(opts.body,"{}");
        return new Response(JSON.stringify({status:"ACTIVE"}),{status:200});
    };
    assert.deepEqual(await api("/sessions/abc/heartbeat",{method:"POST"}),{status:"ACTIVE"});
    globalThis.fetch=async ()=>new Response(JSON.stringify({detail:"Session already closed"}),{status:409});
    await assert.rejects(()=>api("/sessions/abc/heartbeat",{method:"POST"}),e=>e instanceof ApiError&&e.status===409);
});

test("view formatting and player modules remain independent",()=>{
    assert.equal(duration(3661),"01:01:01");
    assert.equal(formatTime(null),"—");
    assert.equal(typeof HlsPlayer.prototype.connect,"function");
    assert.equal(typeof WebRTCPlayer.prototype.connect,"function");
});
