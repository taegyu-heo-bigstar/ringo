import {$, run, options} from "./dom.js";
import {PlayerController} from "../controllers/player-controller.js";

export function createMonitor({getPreferences, validateResume}) {
    let cameras = [], protocols = [], inventoryKey = "", epoch = 0;
    const grid = $("monitor-grid"), toggle = $("toggle-camera-grid");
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
    const tiles = ["", "-2"].map((suffix, index) => {
        const el = name => $(name + suffix);
        const t = {index, root: $("monitor-camera-" + (index + 1)), video: el("video"), camera: el("camera-select"),
            protocol: el("protocol-select"), status: el("play-status"), play: el("play"), stop: el("stop"),
            fullscreen: el("fullscreen"), toggleStats: el("toggle-stats"), stats: el("stats"), error: el("play-error"),
            resume: null};
        t.player = new PlayerController(t.video, s => setStatus(t, s), m => showError(t, m));
        return t;
    });
    const [primary, second] = tiles;
    const other = t => tiles[1 - t.index];
    const takenBy = t => visible(other(t)) ? other(t).camera.value : "";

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
            for (const o of t.camera.options) o.disabled = Boolean(taken) && o.value === taken;
        }
    }

    function fill(t, replace) {
        const ids = validIds(), taken = takenBy(t), prefs = getPreferences?.() || {};
        const free = v => v != null && v !== "" && ids.includes(String(v)) && String(v) !== taken;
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
        const id = Number(t.camera.value), protocol = t.protocol.value, o = other(t);
        if (document.hidden || !monitorVisible() || !visible(t)) return;
        if (!id || !validIds().includes(String(id))) throw new Error("Select a camera first");
        if (!protocols.includes(protocol)) throw new Error("Protocol unavailable");
        if (t.player.current?.cameraId === id && t.player.current.protocol === protocol) return;
        if (o.player.current?.cameraId === id || o.resume?.cameraId === id || (visible(o) && Number(o.camera.value) === id))
            throw new Error("Camera already in use");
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

    function setDual(on) {
        if (on) second.stats.hidden = primary.stats.hidden;
        else { stopTile(second, "USER_STOP"); showError(second, ""); }
        second.root.hidden = !on;
        grid.classList.toggle("is-dual", on);
        toggle.setAttribute("aria-expanded", String(on));
        toggle.textContent = on ? "Remove second camera" : "Add second camera";
        if (on) fill(second, false);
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
    toggle.onclick = () => setDual(second.root.hidden);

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
        const value = String(id);
        if (visible(second) && second.camera.value === value) { second.camera.focus(); return; }
        if (primary.camera.value === value) { primary.camera.focus(); return; }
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
