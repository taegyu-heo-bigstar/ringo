import {$, run, options} from "./dom.js";
import {PlayerController} from "../controllers/player-controller.js";

const MAX_TILES = 4;

export function createMonitor({getPreferences, validateResume}) {
    let cameras = [], protocols = [], inventoryKey = "", epoch = 0, count = 1;
    const grid = $("monitor-grid"), countSelect = $("monitor-camera-count");
    const monitorVisible = () => !$("monitor").hidden;
    const visible = t => !t.root.hidden;
    const usable = c => c && c.id != null && c.enabled !== false && !c.disabled;
    const validIds = () => cameras.filter(usable).map(c => String(c.id));

    const showError = (t, message) => {
        t.error.textContent = message || "";
        t.error.hidden = !message;
    };
    const setStatus = (t, s) => {
        t.status.textContent = s;
        const loading = s === "Connecting…" || s === "Buffering…";
        for (const el of [t.status, t.video.parentElement]) {
            el.classList.toggle("is-live", s === "Live");
            el.classList.toggle("is-loading", loading);
            el.classList.toggle("is-error", s === "Connection failed");
        }
    };

    // Tiles 3 and 4 are cloned from the pristine hidden tile 2 before anything is bound.
    // Ids are rewritten while the clone is detached, so the document never holds duplicates.
    const sample = document.getElementById("monitor-camera-2");
    for (let n = 3; n <= MAX_TILES; n++) {
        if (!sample || document.getElementById("monitor-camera-" + n)) continue;
        const node = sample.cloneNode(true);
        node.id = "monitor-camera-" + n;
        node.hidden = true;
        node.setAttribute("aria-label", "Camera " + n);
        for (const el of node.querySelectorAll("[id]")) el.id = el.id.replace(/-2$/, "-" + n);
        grid.append(node);
    }

    function makeTile(index) {
        const suffix = index === 0 ? "" : "-" + (index + 1);
        const el = name => $(name + suffix);
        const t = {index, root: $("monitor-camera-" + (index + 1)), video: el("video"), camera: el("camera-select"),
            protocol: el("protocol-select"), status: el("play-status"), play: el("play"), stop: el("stop"),
            fullscreen: el("fullscreen"), toggleStats: el("toggle-stats"), stats: el("stats"), error: el("play-error"),
            resume: null};
        t.player = new PlayerController(t.video, s => setStatus(t, s), m => showError(t, m));
        return t;
    }
    const tiles = Array.from({length: MAX_TILES}, (_, i) => makeTile(i));
    const primary = tiles[0];

    // Cameras held by every other visible tile: selected, playing or pending resume.
    const takenBy = t => {
        const taken = new Set();
        for (const o of tiles) {
            if (o === t || !visible(o)) continue;
            if (o.camera.value) taken.add(o.camera.value);
            const live = o.player.current || o.resume;
            if (live) taken.add(String(live.cameraId));
        }
        return taken;
    };

    // Errors stay local to the tile that raised them.
    const act = (t, fn) => async event => {
        const target = event?.currentTarget?.tagName === "BUTTON" ? event.currentTarget : null;
        if (target) target.classList.add("is-busy");
        try { showError(t, ""); await fn(event); }
        catch (e) { showError(t, e.message); }
        finally { if (target) target.classList.remove("is-busy"); }
    };

    function stopTile(t, reason = "USER_STOP") {
        t.resume = null;
        if (t.player.current) t.player.stop(reason);
    }

    function mark() {
        for (const t of tiles) {
            const taken = takenBy(t);
            for (const o of t.camera.options) o.disabled = o.value !== "" && taken.has(o.value);
        }
    }

    function fill(t, replace) {
        const ids = validIds(), taken = takenBy(t), prefs = getPreferences?.() || {};
        const free = v => v != null && v !== "" && ids.includes(String(v)) && !taken.has(String(v));
        const cam = [t.camera.value, t.index === 0 ? prefs.camera : ""].find(free);
        const proto = [t.protocol.value, prefs.protocol, ...protocols].find(p => protocols.includes(p));
        if (replace) {
            options(t.camera, cameras.filter(usable).map(c => [c.id, `${c.name ?? c.id} · ${c.status ?? "unknown"}`]), cam, "Select camera");
            options(t.protocol, protocols.map(p => [p, p]), proto);
        }
        t.camera.value = cam == null ? "" : String(cam);
        t.protocol.value = proto ?? "";
    }

    async function start(t) {
        const id = Number(t.camera.value), protocol = t.protocol.value;
        if (document.hidden || !monitorVisible() || !visible(t)) return;
        if (!id || !validIds().includes(String(id))) throw new Error("Select a camera first");
        if (!protocols.includes(protocol)) throw new Error("Protocol unavailable");
        if (t.player.current?.cameraId === id && t.player.current.protocol === protocol) return;
        for (const o of tiles) {
            if (o === t) continue;
            if (o.player.current?.cameraId === id || o.resume?.cameraId === id || (visible(o) && Number(o.camera.value) === id))
                throw new Error("Camera already in use");
        }
        t.resume = null;
        await t.player.start(id, protocol);
    }

    async function switched(t, reason) {
        t.resume = null;
        mark();
        if (t.player.current) {
            t.player.stop(reason);
            if (t.camera.value) await start(t);
        }
    }

    function setCount(value) {
        const n = Number(value);
        // Invalid input keeps the current count; valid input is capped to 1..MAX_TILES.
        if (Number.isInteger(n)) count = Math.min(MAX_TILES, Math.max(1, n));
        for (const t of tiles) {
            const on = t.index < count;
            if (on && !visible(t)) {
                // Newly shown tiles never auto-play; they only pick a free selection.
                t.resume = null;
                t.stats.hidden = primary.stats.hidden;
                t.root.hidden = false;
                fill(t, false);
            } else if (!on && visible(t)) {
                stopTile(t, "USER_STOP");
                showError(t, "");
                t.root.hidden = true;
            }
        }
        grid.classList.toggle("is-dual", count > 1);
        grid.dataset.count = String(count);
        countSelect.value = String(count);
        mark();
    }

    for (const t of tiles) {
        t.play.onclick = act(t, () => start(t));
        t.stop.onclick = () => { showError(t, ""); t.resume = null; t.player.stop("USER_STOP"); };
        t.camera.onchange = act(t, () => switched(t, "CAMERA_SWITCH"));
        t.protocol.onchange = act(t, () => switched(t, "PROTOCOL_SWITCH"));
        t.fullscreen.onclick = act(t, async () => {
            const screen = t.video.parentElement;
            if (document.fullscreenElement) await document.exitFullscreen();
            else if (screen.requestFullscreen) await screen.requestFullscreen();
            else if (t.video.webkitEnterFullscreen) t.video.webkitEnterFullscreen();
            else throw new Error("Fullscreen not supported");
        });
        t.toggleStats.onclick = () => { t.stats.hidden = !t.stats.hidden; };
    }
    countSelect.onchange = () => setCount(countSelect.value);
    setCount(1);

    function stopAll(reason = "USER_STOP") {
        epoch++;
        for (const t of tiles) stopTile(t, reason);
    }

    function setInventory(rows, protocolList) {
        cameras = Array.isArray(rows) ? rows : [];
        protocols = Array.isArray(protocolList) ? protocolList.map(String) : [];
        const ids = validIds();
        for (const t of tiles) {
            const live = t.player.current || t.resume;
            if (live && (!ids.includes(String(live.cameraId)) || !protocols.includes(live.protocol))) stopTile(t, "USER_STOP");
        }
        const key = JSON.stringify([cameras.filter(usable).map(c => [c.id, c.name ?? c.id, c.status]), protocols]);
        const replace = key !== inventoryKey;
        inventoryKey = key;
        for (const t of tiles) fill(t, replace);
        mark();
    }

    function selectCamera(id) {
        const value = String(id), cameraId = Number(id);
        const holder = tiles.find(t => visible(t) && (t.camera.value === value ||
            t.player.current?.cameraId === cameraId || t.resume?.cameraId === cameraId));
        if (holder) { holder.camera.focus(); return; }
        if (!validIds().includes(value)) return;
        primary.camera.value = value;
        return act(primary, () => switched(primary, "CAMERA_SWITCH"))();
    }

    function stopCamera(id, reason = "USER_STOP") {
        const cameraId = Number(id);
        for (const t of tiles)
            if (t.player.current?.cameraId === cameraId || t.resume?.cameraId === cameraId) stopTile(t, reason);
    }

    function clear() {
        stopAll("USER_STOP");
        cameras = []; protocols = []; inventoryKey = "";
        for (const t of tiles) {
            t.camera.replaceChildren();
            t.protocol.replaceChildren();
            showError(t, "");
        }
    }

    async function foreground() {
        const mine = ++epoch;
        if (!tiles.some(t => t.resume)) return;
        if (!monitorVisible()) { for (const t of tiles) t.resume = null; return; }
        let ok = false;
        try { ok = await validateResume() === true; } catch { ok = false; }
        // A newer hide, show or navigation supersedes this attempt.
        if (mine !== epoch || document.hidden || !monitorVisible()) return;
        for (const t of tiles) {
            const snap = t.resume;
            t.resume = null;
            if (!ok || !snap || !visible(t) || t.player.current) continue;
            if (Number(t.camera.value) !== snap.cameraId || t.protocol.value !== snap.protocol) continue;
            act(t, () => start(t))();
        }
    }

    document.addEventListener("visibilitychange", () => {
        if (!document.hidden) { foreground(); return; }
        epoch++;
        for (const t of tiles) {
            const p = t.player.current;
            if (!p) continue;
            const snap = {cameraId: p.cameraId, protocol: p.protocol};
            t.player.stop("PAGE_EXIT");
            t.resume = snap;
        }
    });
    window.addEventListener("pagehide", () => stopAll("PAGE_EXIT"));
    setInterval(() => {
        if (!monitorVisible()) return;
        for (const t of tiles)
            if (visible(t) && !t.stats.hidden) t.stats.textContent = JSON.stringify(t.player.getStats(), null, 2);
    }, 1000);

    return {
        bindRefresh(refresh) { $("refresh-monitor").onclick = run(refresh); },
        setInventory, selectCamera, stopCamera, stopAll, clear
    };
}
