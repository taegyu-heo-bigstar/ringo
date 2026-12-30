export const $ = id => document.getElementById(id);
export const say = message => {
    const notice = $("notice");
    notice.textContent = message || "";
    notice.classList.toggle("is-success", message === "Settings saved");
    notice.classList.toggle("is-error", Boolean(message) && message !== "Settings saved");
};
export const run = fn => async event => {
    const target = event?.currentTarget?.tagName === "BUTTON" ? event.currentTarget : null;
    if (target) target.classList.add("is-busy");
    try { say(""); await fn(event); }
    catch (e) { say(e.message); }
    finally { if (target) target.classList.remove("is-busy"); }
};
export function options(select, items, selected, empty) {
    select.replaceChildren();
    if (empty !== undefined) select.add(new Option(empty, ""));
    for (const [value, label] of items) select.add(new Option(label, value));
    if ([...select.options].some(o => o.value === String(selected))) select.value = String(selected);
}
export function element(tag, content, cls) {
    const el = document.createElement(tag);
    if (content !== undefined) el.textContent = String(content);
    if (cls) el.className = cls;
    return el;
}
export function button(label, handler) {
    const b = element("button", label);
    b.type = "button"; b.addEventListener("click", run(handler)); return b;
}
export function displayObject(id, data) {
    $(id).hidden = false;
    $(id).textContent = JSON.stringify(data, null, 2);
    $(id).scrollIntoView({block:"nearest"});
}
export function skeletonCard() {
    const card = element("div", undefined, "skeleton-card");
    card.append(
        element("span", undefined, "skeleton-line skeleton-title"),
        element("span", undefined, "skeleton-line"),
        element("span", undefined, "skeleton-line skeleton-short")
    );
    return card;
}
export function skeletonRows(colSpan, count = 3) {
    const rows = [];
    for (let i = 0; i < count; i++) {
        const tr = element("tr", undefined, "skeleton-row");
        const td = element("td");
        td.colSpan = colSpan;
        td.append(element("span", undefined, "skeleton-line"));
        tr.append(td);
        rows.push(tr);
    }
    return rows;
}
