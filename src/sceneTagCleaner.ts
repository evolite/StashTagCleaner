// Scene Tag Cleaner — Stash plugin UI
// Injects a searchable tag picker over the plain "Blocked Tags" text input
// in the Stash plugin settings page.

const PLUGIN_LABEL = "Blocked Tags";
const PICKER_ATTR = "data-stc-picker";
const ACCENT = "#e0913a";
const BG_ITEM = "#252836";
const TEXT = "#e0e0e0";
const BORDER = "#3a3d4d";

interface StashTag {
  id: string;
  name: string;
  parents: { id: string; name: string }[];
  children: { id: string; name: string }[];
}

async function gql<T>(query: string): Promise<T> {
  const apiKey = (window as Window & { PluginApi?: { apiKey?: string } }).PluginApi?.apiKey ?? "";
  const res = await fetch("/graphql", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(apiKey ? { ApiKey: apiKey } : {}),
    },
    body: JSON.stringify({ query }),
  });
  const json = await res.json() as { data: T; errors?: { message: string }[] };
  if (json.errors?.length) throw new Error(json.errors[0].message);
  return json.data;
}

async function fetchAllTags(): Promise<StashTag[]> {
  const data = await gql<{ findTags: { tags: StashTag[] } }>(`
    query {
      findTags(filter: { per_page: -1 }) {
        tags { id name parents { id name } children { id name } }
      }
    }
  `);
  return data.findTags.tags.sort((a, b) => a.name.localeCompare(b.name));
}

function findTargetInput(label: HTMLLabelElement): HTMLInputElement | null {
  // 1. Try htmlFor → getElementById (most reliable when Stash wires it up)
  if (label.htmlFor) {
    const el = document.getElementById(label.htmlFor);
    if (el instanceof HTMLInputElement && el.type !== "checkbox" && el.type !== "radio") {
      return el;
    }
  }

  // 2. Walk up to 5 ancestors looking for a sibling text input
  //    Stash renders label + input in separate Bootstrap columns inside a .row
  let ancestor: Element | null = label.parentElement;
  for (let i = 0; i < 5 && ancestor && ancestor !== document.body; i++) {
    const input = ancestor.querySelector<HTMLInputElement>(
      "input[type='text'], input.text-input, input:not([type='checkbox']):not([type='radio']):not([type='hidden']):not([type='search'])"
    );
    if (input && !ancestor.hasAttribute(PICKER_ATTR)) return input;
    ancestor = ancestor.parentElement;
  }
  return null;
}

function buildPickerUI(inputEl: HTMLInputElement, allTags: StashTag[]): void {
  // Mark so we don't double-inject on re-renders
  const container = inputEl.closest("[class]") ?? inputEl.parentElement;
  if (!container) return;
  container.setAttribute(PICKER_ATTR, "1");

  const selected = new Set<string>(
    inputEl.value.split(",").map(s => s.trim()).filter(Boolean)
  );

  const wrap = document.createElement("div");
  Object.assign(wrap.style, { display: "flex", flexDirection: "column", gap: "8px", marginTop: "4px" });

  // Chip strip
  const chipStrip = document.createElement("div");
  Object.assign(chipStrip.style, { display: "flex", flexWrap: "wrap", gap: "6px", minHeight: "28px" });

  function syncInput(): void {
    const nativeInputSetter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set;
    nativeInputSetter?.call(inputEl, [...selected].join(", "));
    inputEl.dispatchEvent(new Event("input", { bubbles: true }));
    inputEl.dispatchEvent(new Event("change", { bubbles: true }));
  }

  function renderChips(): void {
    chipStrip.innerHTML = "";
    for (const name of selected) {
      const chip = document.createElement("span");
      Object.assign(chip.style, {
        display: "inline-flex", alignItems: "center", gap: "4px",
        padding: "2px 8px", borderRadius: "12px",
        background: ACCENT, color: "#1e2029", fontSize: "12px", fontWeight: "600",
      });
      chip.textContent = name;
      const x = document.createElement("span");
      x.textContent = "×";
      x.style.cursor = "pointer";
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

  // Search box
  const searchBox = document.createElement("input");
  searchBox.type = "text";
  searchBox.placeholder = "Search tags…";
  Object.assign(searchBox.style, {
    width: "100%", padding: "6px 10px", boxSizing: "border-box",
    background: BG_ITEM, border: `1px solid ${BORDER}`, borderRadius: "4px",
    color: TEXT, fontSize: "13px",
  });

  // Tag list
  const listEl = document.createElement("div");
  Object.assign(listEl.style, {
    maxHeight: "240px", overflowY: "auto",
    border: `1px solid ${BORDER}`, borderRadius: "4px", background: BG_ITEM,
  });

  function renderList(filter: string): void {
    listEl.innerHTML = "";
    const lower = filter.toLowerCase();
    const visible = allTags.filter(t =>
      t.name.toLowerCase().includes(lower) ||
      t.parents.some(p => p.name.toLowerCase().includes(lower))
    );
    if (!visible.length) {
      const empty = document.createElement("div");
      empty.textContent = "No tags found";
      Object.assign(empty.style, { padding: "10px", color: BORDER, fontSize: "13px" });
      listEl.appendChild(empty);
      return;
    }
    for (const tag of visible) {
      const row = document.createElement("label");
      Object.assign(row.style, {
        display: "flex", alignItems: "center", gap: "8px",
        padding: "6px 10px", cursor: "pointer",
        borderBottom: `1px solid ${BORDER}`, color: TEXT, fontSize: "13px",
        margin: "0",
      });
      row.addEventListener("mouseover", () => { row.style.background = "#2e3247"; });
      row.addEventListener("mouseout", () => { row.style.background = ""; });

      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.checked = selected.has(tag.name);
      cb.style.accentColor = ACCENT;
      cb.addEventListener("change", () => {
        if (cb.checked) selected.add(tag.name); else selected.delete(tag.name);
        syncInput();
        renderChips();
      });

      const labelText = document.createElement("span");
      labelText.textContent = tag.parents.length > 0
        ? `${tag.parents[0].name} › ${tag.name}`
        : tag.name;

      row.appendChild(cb);
      row.appendChild(labelText);

      if (tag.children.length > 0) {
        const badge = document.createElement("span");
        badge.textContent = `+${tag.children.length}`;
        Object.assign(badge.style, { marginLeft: "auto", fontSize: "11px", color: ACCENT, flexShrink: "0" });
        row.appendChild(badge);
      }
      listEl.appendChild(row);
    }
  }

  searchBox.addEventListener("input", () => renderList(searchBox.value));

  // Hide native input, render our UI
  inputEl.style.display = "none";
  renderChips();
  renderList("");
  wrap.appendChild(chipStrip);
  wrap.appendChild(searchBox);
  wrap.appendChild(listEl);
  inputEl.insertAdjacentElement("afterend", wrap);
}

function tryInject(): void {
  const labels = document.querySelectorAll<HTMLLabelElement>("label");
  for (const label of labels) {
    const text = label.textContent?.trim() ?? "";
    if (!text.includes(PLUGIN_LABEL)) continue;

    // Don't re-inject if already done (survives React re-renders checking ancestor attr)
    const ancestor5 = label.parentElement?.parentElement?.parentElement?.parentElement?.parentElement;
    if (ancestor5?.querySelector(`[${PICKER_ATTR}]`)) continue;

    const input = findTargetInput(label);
    if (!input) continue;

    fetchAllTags()
      .then(tags => buildPickerUI(input, tags))
      .catch(err => console.error("[SceneTagCleaner] tag fetch failed:", err));
    return;
  }
}

function init(): void {
  tryInject();
  const observer = new MutationObserver(tryInject);
  observer.observe(document.body, { childList: true, subtree: true });
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", init);
} else {
  init();
}
