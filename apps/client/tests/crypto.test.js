import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {importMaster,derive,proof,verifyProof,enc,b64,requireCrypto,transcript} from "../src/crypto/keys.js";
const v=JSON.parse(await readFile(new URL("../../../contracts/crypto-test-vector.json",import.meta.url),"utf8"));
const bytes=h=>Uint8Array.from(h.match(/../g),x=>parseInt(x,16));

test("public Python/Web Crypto interoperability vector",async()=>{
    const master=await importMaster(bytes(v.master_hex));
    assert.equal(master.extractable,false);
    const context=transcript("auth","https://host.example.invalid","0".repeat(32),"1".repeat(32),
        b64(Uint8Array.from({length:32},(_,i)=>i)),b64(Uint8Array.from({length:32},(_,i)=>i+32)));
    assert.equal(context,v.context);
    assert.equal(await proof(master,context,"client-proof"),v.client_proof);
    assert.equal(await verifyProof(master,context,"server-proof","test-session",v.server_proof),true);
    assert.equal(await verifyProof(master,context,"server-proof","other-session",v.server_proof),false);
    const requestKey=await derive(master,context,"media-request");
    assert.equal(b64(await requireCrypto().sign("HMAC",requestKey,enc.encode(v.aad))),v.media_proof);
    const media=await derive(master,context,"media"), envelope=bytes(v.envelope_hex);
    const params={name:"AES-GCM",iv:envelope.subarray(0,12),additionalData:enc.encode(v.aad),tagLength:128};
    assert.equal(new TextDecoder().decode(await requireCrypto().decrypt(params,media,envelope.subarray(12))),v.plaintext);
    envelope[envelope.length-1]^=1;
    await assert.rejects(()=>requireCrypto().decrypt(params,media,envelope.subarray(12)));
});
