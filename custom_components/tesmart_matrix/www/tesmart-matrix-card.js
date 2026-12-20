/* TESmart Matrix Card - Kreuzschiene als klickbare Tabelle.
 * Zeilen = Eingaenge, Spalten = Ausgaenge. Klick auf eine Zelle schaltet den
 * Eingang auf den Ausgang (select.select_option). Ohne Konfiguration werden
 * alle Select-Entities der Integration (Attribut output_number) verwendet.
 *
 * type: custom:tesmart-matrix-card
 * title: Besprechungsraum          # optional
 * entities: [select.a, select.b]   # optional, Reihenfolge = Spalten
 * transpose: false                 # optional, true = Ausgaenge als Zeilen
 */
const CARD = "tesmart-matrix-card";

class TesmartMatrixCard extends HTMLElement {
  static getStubConfig() {
    return { title: "HDMI Matrix" };
  }

  setConfig(config) {
    this._config = { transpose: false, ...config };
    if (this._config.entities && !Array.isArray(this._config.entities)) {
      throw new Error("entities must be a list of select entity ids");
    }
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  getCardSize() {
    return 1 + (this._outputs()?.length || 4);
  }

  _outputs() {
    const hass = this._hass;
    if (!hass) return [];
    let ids = this._config.entities;
    if (!ids) {
      ids = Object.keys(hass.states)
        .filter((id) => id.startsWith("select.") && hass.states[id].attributes.output_number !== undefined)
        .sort((a, b) => hass.states[a].attributes.output_number - hass.states[b].attributes.output_number);
    }
    return ids.map((id) => hass.states[id]).filter(Boolean);
  }

  _name(state) {
    // "<Geraet> <Ausgang>" \u2192 nur den Ausgangsnamen zeigen, wenn moeglich
    const full = state.attributes.friendly_name || state.entity_id;
    const device = this._devicePrefix;
    return device && full.startsWith(device) ? full.slice(device.length).trim() : full;
  }

  _render() {
    const hass = this._hass;
    if (!hass || !this._config) return;
    const outputs = this._outputs();
    if (!this._root) {
      this.attachShadow({ mode: "open" });
      this._root = this.shadowRoot;
    }
    if (!outputs.length) {
      this._root.innerHTML = `<ha-card><div class="empty">Keine TESmart-Select-Entities gefunden.</div></ha-card>
        <style>.empty{padding:16px;color:var(--secondary-text-color)}</style>`;
      return;
    }
    // Gemeinsames Namenspraefix der Ausgaenge (= Geraetename) abschneiden
    const names = outputs.map((s) => s.attributes.friendly_name || s.entity_id);
    let prefix = names[0];
    for (const n of names) while (!n.startsWith(prefix)) prefix = prefix.slice(0, -1);
    this._devicePrefix = names.length > 1 && prefix.includes(" ") ? prefix.slice(0, prefix.lastIndexOf(" ") + 1) : "";

    const inputs = outputs[0].attributes.options || [];
    const t = this._config.transpose;
    const rowLabels = t ? outputs.map((s) => this._name(s)) : inputs;
    const colLabels = t ? inputs : outputs.map((s) => this._name(s));
    const rows = rowLabels.length;
    const cols = colLabels.length;

    const cell = (r, c) => {
      const out = t ? outputs[r] : outputs[c];
      const inp = t ? inputs[c] : inputs[r];
      const active = out.state === inp;
      return `<button class="cell${active ? " active" : ""}" data-e="${out.entity_id}" data-o="${inp}"
        title="${inp} \u2192 ${this._name(out)}" aria-pressed="${active}"></button>`;
    };

    let html = `<ha-card${this._config.title ? ` header="${this._config.title}"` : ""}>
      <div class="grid" style="grid-template-columns: auto repeat(${cols}, 1fr)">
      <div class="corner">${t ? "Ausgang \u2193 / Eingang \u2192" : "Eingang \u2193 / Ausgang \u2192"}</div>`;
    html += colLabels.map((l) => `<div class="col">${l}</div>`).join("");
    for (let r = 0; r < rows; r++) {
      html += `<div class="row">${rowLabels[r]}</div>`;
      for (let c = 0; c < cols; c++) html += cell(r, c);
    }
    html += `</div></ha-card>
    <style>
      .grid{display:grid;gap:6px;padding:0 16px 16px;align-items:center}
      .corner{font-size:.75em;color:var(--secondary-text-color)}
      .col,.row{font-weight:500;font-size:.9em;text-align:center;overflow:hidden;text-overflow:ellipsis}
      .row{text-align:left;padding-right:8px;white-space:nowrap}
      .cell{height:44px;border-radius:10px;border:2px solid var(--divider-color);background:var(--card-background-color);cursor:pointer;transition:background .15s}
      .cell:hover{border-color:var(--primary-color)}
      .cell.active{background:var(--primary-color);border-color:var(--primary-color)}
      .cell.active::after{content:"\u25cf";color:var(--text-primary-color);font-size:1.2em}
    </style>`;
    this._root.innerHTML = html;
    this._root.querySelectorAll(".cell").forEach((b) =>
      b.addEventListener("click", () =>
        hass.callService("select", "select_option", { entity_id: b.dataset.e, option: b.dataset.o })
      )
    );
  }
}

if (!customElements.get(CARD)) {
  customElements.define(CARD, TesmartMatrixCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD,
    name: "TESmart Matrix Card",
    description: "Kreuzschiene Eingaenge \u00d7 Ausgaenge, Klick schaltet",
    preview: false,
  });
  console.info("%c TESMART-MATRIX-CARD %c geladen ", "background:#18BCF2;color:#1B2838;font-weight:bold", "");
}
