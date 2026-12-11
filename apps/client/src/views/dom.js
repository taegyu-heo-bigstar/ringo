export const $ = id => document.getElementById(id);
export const say = message => { $("notice").textContent = message || ""; };
export const run = fn => async event => {
    try { say(""); await fn(event); }
    catch (e) { say(e.message); }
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
