let deviceSession=null;
export function setDeviceSession(token) { deviceSession=token; }
export class ApiError extends Error {
    constructor(message, status) { super(message); this.status = status; }
}
export async function api(path, {method = "GET", body, keepalive = false} = {}) {
    const options = {method, credentials: "same-origin", cache: "no-store", keepalive};
    if (method !== "GET") {
        options.headers = {"Content-Type": "application/json"};
        options.body = JSON.stringify(body ?? {});
    }
    if (deviceSession) options.headers={...options.headers,"X-SNR-Device-Session":deviceSession};
    const response = await fetch("/api/v1" + path, options);
    if (!response.ok) {
        let message = "Request failed (" + response.status + ")";
        try {
            const data = await response.json();
            if (typeof data.detail === "string") message = data.detail;
            else if (Array.isArray(data.detail)) message = "Invalid input";
        } catch {}
        throw new ApiError(message, response.status);
    }
    return response.status === 204 ? null : response.json();
}
