import test from "node:test";
import assert from "node:assert/strict";
import {parseVersion,assessVersion} from "../src/views/tailscale-version.js";
test("numeric advisory comparison, including the exact recommended version",()=>{
    for(const v of ["1.99.9","1.105.12","v1.104"]) assert.equal(assessVersion(v,"1.106.0"),"BELOW_RECOMMENDED");
    for(const v of ["1.106","1.106.0","1.106.1-tabc123-gdef456","1.110.0","2.0.0"]) assert.equal(assessVersion(v,"1.106.0"),"MEETS_RECOMMENDATION");
    for(const v of ["","1.106.0-rc1","garbage",null]) assert.equal(assessVersion(v,"1.106.0"),"UNKNOWN");
    assert.deepEqual(parseVersion("v1.106"),[1,106,0]);
    assert.equal(assessVersion("1.106.0",null),"UNKNOWN");
});
