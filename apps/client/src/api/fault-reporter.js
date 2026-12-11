import {api} from "./http-client.js";
import {CLIENT_CODES} from "../contracts/fault-codes.js";
export function reportFault(code,cameraId) {
    if (!CLIENT_CODES.includes(code)) return;
    api("/system/faults/client",{method:"POST",body:{code,camera_id:cameraId},keepalive:true}).catch(()=>{});
}
