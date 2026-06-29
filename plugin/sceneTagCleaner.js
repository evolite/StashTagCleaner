"use strict";
// Scene Tag Cleaner — Stash plugin UI
// Replaces the plain "Blocked Tags" text input with a searchable tag picker.
const PLUGIN_LABEL = "Blocked Tags";
const ACCENT = "#e0913a";
const BG = "#1e2029";
const BG_ITEM = "#252836";
const TEXT = "#e0e0e0";
const BORDER = "#3a3d4d";
async function gql(query, variables) {
    const pluginApi = window.PluginApi;
    const apiKey = pluginApi?.apiKey ?? "";
    const res = await fetch("/graphql", {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            ...(apiKey ? { ApiKey: apiKey } : {}),
        },
        body: JSON.stringify({ query, variables }),
    });
    const json = await res.json();
    if (json.errors?.length)
        throw new Error(json.errors[0].message);
    return json.data;
}
async function fetchAllTags() {
    const data = await gql(`
    query {
      findTags(filter: { per_page: -1 }) {
        tags {
          id name
          parents { id name }
          children { id name }
        }
      }
    }
  `);
    return data.findTags.tags.sort((a, b) => a.name.localeCompare(b.name));
}
function buildPickerUI(inputEl, allTags) {
    const selected = new Set(inputEl.value.split(",").map(s => s.trim()).filter(Boolean));
    // --- container ---
    const wrap = document.createElement("div");
    Object.assign(wrap.style, {
        display: "flex",
        flexDirection: "column",
        gap: "8px",
        marginTop: "4px",
    });
    // --- chip strip ---
    const chipStrip = document.createElement("div");
    Object.assign(chipStrip.style, {
        display: "flex",
        flexWrap: "wrap",
        gap: "6px",
        minHeight: "28px",
    });
    function syncInput() {
        inputEl.value = [...selected].join(", ");
        inputEl.dispatchEvent(new Event("input", { bubbles: true }));
        inputEl.dispatchEvent(new Event("change", { bubbles: true }));
    }
    function renderChips() {
        chipStrip.innerHTML = "";
        for (const name of selected) {
            const chip = document.createElement("span");
            Object.assign(chip.style, {
                display: "inline-flex",
                alignItems: "center",
                gap: "4px",
                padding: "2px 8px",
                borderRadius: "12px",
                background: ACCENT,
                color: BG,
                fontSize: "12px",
                fontWeight: "600",
                cursor: "default",
            });
            chip.textContent = name;
            const x = document.createElement("span");
            x.textContent = "×";
            Object.assign(x.style, { cursor: "pointer", marginLeft: "2px" });
            x.addEventListener("click", () => {
                selected.delete(name);
                syncInput();
                renderChips();
                renderList(searchBox.value);
            });
            chip.appendChild(x);
            chipStrip.appendChild(chip);
        }
    }
    // --- search box ---
    const searchBox = document.createElement("input");
    searchBox.type = "text";
    searchBox.placeholder = "Search tags…";
    Object.assign(searchBox.style, {
        width: "100%",
        padding: "6px 10px",
        background: BG_ITEM,
        border: `1px solid ${BORDER}`,
        borderRadius: "4px",
        color: TEXT,
        fontSize: "13px",
        boxSizing: "border-box",
    });
    // --- tag list ---
    const listEl = document.createElement("div");
    Object.assign(listEl.style, {
        maxHeight: "240px",
        overflowY: "auto",
        border: `1px solid ${BORDER}`,
        borderRadius: "4px",
        background: BG_ITEM,
    });
    function parentLabel(tag) {
        return tag.parents.length > 0 ? `${tag.parents[0].name} › ${tag.name}` : tag.name;
    }
    function renderList(filter) {
        listEl.innerHTML = "";
        const lower = filter.toLowerCase();
        const visible = allTags.filter(t => t.name.toLowerCase().includes(lower) || t.parents.some(p => p.name.toLowerCase().includes(lower)));
        if (visible.length === 0) {
            const empty = document.createElement("div");
            empty.textContent = "No tags found";
            Object.assign(empty.style, { padding: "10px", color: BORDER, fontSize: "13px" });
            listEl.appendChild(empty);
            return;
        }
        for (const tag of visible) {
            const row = document.createElement("label");
            Object.assign(row.style, {
                display: "flex",
                alignItems: "center",
                gap: "8px",
                padding: "6px 10px",
                cursor: "pointer",
                borderBottom: `1px solid ${BORDER}`,
                color: TEXT,
                fontSize: "13px",
            });
            row.addEventListener("mouseover", () => { row.style.background = "#2e3247"; });
            row.addEventListener("mouseout", () => { row.style.background = ""; });
            const cb = document.createElement("input");
            cb.type = "checkbox";
            cb.checked = selected.has(tag.name);
            cb.style.accentColor = ACCENT;
            cb.addEventListener("change", () => {
                if (cb.checked)
                    selected.add(tag.name);
                else
                    selected.delete(tag.name);
                syncInput();
                renderChips();
            });
            const labelText = document.createElement("span");
            labelText.textContent = parentLabel(tag);
            if (tag.children.length > 0) {
                const badge = document.createElement("span");
                badge.textContent = `${tag.children.length} children`;
                Object.assign(badge.style, {
                    marginLeft: "auto",
                    fontSize: "11px",
                    color: ACCENT,
                    flexShrink: "0",
                });
                row.appendChild(cb);
                row.appendChild(labelText);
                row.appendChild(badge);
            }
            else {
                row.appendChild(cb);
                row.appendChild(labelText);
            }
            listEl.appendChild(row);
        }
    }
    searchBox.addEventListener("input", () => renderList(searchBox.value));
    // hide native input, wire up
    inputEl.style.display = "none";
    renderChips();
    renderList("");
    wrap.appendChild(chipStrip);
    wrap.appendChild(searchBox);
    wrap.appendChild(listEl);
    inputEl.parentElement?.appendChild(wrap);
}
let injected = false;
function tryInject() {
    if (injected)
        return;
    // Find label elements whose text is "Blocked Tags"
    const labels = document.querySelectorAll("label");
    for (const label of labels) {
        if (label.textContent?.trim() !== PLUGIN_LABEL)
            continue;
        // The input is either a sibling or a child of label's parent form-group
        const formGroup = label.closest(".form-group") ?? label.parentElement;
        if (!formGroup)
            continue;
        const input = formGroup.querySelector("input[type='text']");
        if (!input)
            continue;
        injected = true;
        fetchAllTags()
            .then(tags => buildPickerUI(input, tags))
            .catch(err => console.error("[SceneTagCleaner] Failed to load tags:", err));
        return;
    }
}
function init() {
    tryInject();
    const observer = new MutationObserver(() => {
        if (!injected)
            tryInject();
        else
            observer.disconnect();
    });
    observer.observe(document.body, { childList: true, subtree: true });
}
if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
}
else {
    init();
}
