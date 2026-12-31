import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {CLIENT_CODES,CATALOG} from "../dist/js/contracts/fault-codes.js";
import {api,ApiError} from "../src/api/http-client.js";
import {formatTime,duration} from "../src/views/death-note.js";
import {HlsPlayer} from "../src/players/hls-player.js";
import {WebRTCPlayer,resolveWhepSession} from "../src/players/webrtc-player.js";
import {versionDrift} from "../src/views/diagnostics.js";

test("gateway header and build metadata follow VERSION", async () => {
    const read = path => readFile(new URL(path, import.meta.url), "utf8");
    const version = (await read("../../../VERSION")).trim();
    assert.equal(JSON.parse(await read("../dist/version.json")).version, version);
    assert.ok((await read("../dist/index.html")).includes("Private camera monitoring · "+version+"</small>"));
});

test("diagnostics only confirm matching clean revisions", () => {
    const build = {version:"1.0.0", revision:"a".repeat(40), dirty:false};
    assert.equal(versionDrift(build, build), false);
    assert.equal(versionDrift(build, {...build, version:"1.0.1"}), true);
    assert.equal(versionDrift(build, {...build, revision:"b".repeat(40)}), true);
    for (const other of [undefined, {...build, revision:null}, {...build, dirty:true}, {...build, dirty:null}]) {
        assert.equal(versionDrift(build, other), null);
    }
});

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

test("WHEP session location stays same-origin and camera-endpoint scoped",()=>{
    const target=new URL("https://ringo.test/streams/cam1/whep");
    const expected="https://ringo.test/streams/cam1/whep/abc-123";
    for (const header of ["whep/abc-123","/streams/cam1/whep/abc-123",expected]) {
        assert.equal(resolveWhepSession(header,target),expected);
    }
    for (const header of [null,"","https://evil.test/streams/cam1/whep/abc","//evil.test/cam1/whep/abc",
        "/streams/cam2/whep/abc","/cam1/whep/abc","/streams/cam1/whep/session/abc",
        "/streams/cam1/whep/abc?unexpected=1","/streams/cam1/whep/%2e%2e/x","/streams/cam1/whep"]) {
        assert.throws(()=>resolveWhepSession(header,target));
    }
});

test("view formatting and player modules remain independent",()=>{
    assert.equal(duration(3661),"01:01:01");
    assert.equal(formatTime(null),"—");
    assert.equal(typeof HlsPlayer.prototype.connect,"function");
    assert.equal(typeof WebRTCPlayer.prototype.connect,"function");
});
