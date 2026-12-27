/* Carte et tableau de bord de la station WS90 pour Home Assistant.
   Les entités sont retrouvées toutes seules : rien à configurer. */
"use strict";

const TEXTES = {
  fr: {
    ressenti: "Ressenti", mini: "Mini", maxi: "Maxi", rafale: "Rafale", vent: "Vent",
    temp24: "Température sur 24 h", pluie7: "Pluie sur 7 jours", vide: "Le graphique apparaîtra après quelques mesures",
    absente: "Aucune station WS90. Ajoute l'intégration « Shelly Ecowitt WS90 » dans Paramètres → Appareils et services.",
    muette: "La station ne répond plus depuis", attente: "En attente des premières données de la station…",
    points: { n: "N", e: "E", s: "S", o: "O" },
    cond: { sunny: "Ensoleillé", "clear-night": "Nuit claire", partlycloudy: "Éclaircies", cloudy: "Nuageux", rainy: "Il pleut", pouring: "Forte pluie", "snowy-rainy": "Neige ou pluie verglaçante", windy: "Vent fort" },
    courts: { rain_today: "Pluie du jour", humidity: "Humidité", pressure_sea: "Pression", forecast: "Prévision", uv_index: "UV", illuminance: "Lumière", sunshine_today: "Soleil du jour", battery: "Batterie" },
    vues: { meteo: "Météo", mesures: "Toutes les mesures", graphiques: "Graphiques" },
    groupes: { alertes: "Alertes", temperature: "Température", humidite: "Humidité", vent: "Vent", pluie: "Pluie", pression: "Pression et prévision", soleil: "Soleil et ciel", records: "Records", station: "Station" },
    description: "Station météo WS90 : ciel animé, vent, pluie et graphiques",
    tableau: "Station WS90", tableauDesc: "Météo, graphiques et toutes les mesures de la station, sans rien configurer",
  },
  en: {
    ressenti: "Feels like", mini: "Low", maxi: "High", rafale: "Gust", vent: "Wind",
    temp24: "Temperature, last 24 h", pluie7: "Rain, last 7 days", vide: "The chart will appear after a few readings",
    absente: 'No WS90 station. Add the "Shelly Ecowitt WS90" integration in Settings → Devices & services.',
    muette: "The station has been silent since", attente: "Waiting for the station's first readings…",
    points: { n: "N", e: "E", s: "S", o: "W" },
    cond: { sunny: "Sunny", "clear-night": "Clear night", partlycloudy: "Partly cloudy", cloudy: "Cloudy", rainy: "Raining", pouring: "Pouring", "snowy-rainy": "Snow or freezing rain", windy: "Windy" },
    courts: { rain_today: "Rain today", humidity: "Humidity", pressure_sea: "Pressure", forecast: "Forecast", uv_index: "UV", illuminance: "Light", sunshine_today: "Sunshine today", battery: "Battery" },
    vues: { meteo: "Weather", mesures: "All measurements", graphiques: "Charts" },
    groupes: { alertes: "Alerts", temperature: "Temperature", humidite: "Humidity", vent: "Wind", pluie: "Rain", pression: "Pressure and forecast", soleil: "Sun and sky", records: "Records", station: "Station" },
    description: "WS90 weather station: animated sky, wind, rain and charts",
    tableau: "WS90 station", tableauDesc: "Weather, charts and every measurement of the station, no setup needed",
  },
};
const textes = (hass) => TEXTES[(hass?.locale?.language || hass?.language || navigator.language || "en").slice(0, 2)] || TEXTES.en;

const GROUPES = {
  alertes: ["raining", "strong_wind", "storm", "frost_risk", "freezing", "fog_risk", "high_heat", "high_uv", "pressure_drop"],
  temperature: ["temperature", "feels_like", "temperature_min_today", "temperature_max_today", "temperature_range_today", "feels_like_min_today", "feels_like_max_today", "temperature_change_1h", "temperature_change_24h", "temperature_min_yesterday", "temperature_max_yesterday", "wind_chill", "humidex", "humidex_level", "heat_index", "apparent_temperature", "wet_bulb"],
  humidite: ["humidity", "dew_point", "dew_point_level", "frost_point", "humidity_min_today", "humidity_max_today", "absolute_humidity", "vapour_pressure", "vapour_pressure_deficit"],
  vent: ["wind_speed", "wind_gust", "wind_direction", "wind_cardinal", "beaufort", "beaufort_description", "wind_speed_10m", "wind_gust_10m", "wind_direction_10m", "gust_direction", "gust_factor", "wind_speed_max_today", "wind_gust_max_today", "wind_gust_max_yesterday"],
  pluie: ["rain_sensor", "rain_rate", "rain_level", "rain_today", "rain_1h", "rain_24h", "rain_event", "rain_yesterday", "rain_week", "rain_month", "rain_year", "rain_total", "rain_rate_max_today", "last_rain", "dry_days"],
  pression: ["forecast", "pressure_trend", "pressure_sea", "pressure", "pressure_change_1h", "pressure_change_3h", "pressure_sea_min_today", "pressure_sea_max_today", "air_density"],
  soleil: ["sky", "daylight", "illuminance", "irradiance", "uv_index", "uv_level", "uv_index_max_today", "illuminance_max_today", "sunshine_today", "solar_energy_today", "cloud_base"],
  records: ["record_temperature_max", "record_temperature_min", "record_wind_gust_max", "record_rain_day_max", "reset_records", "reset_today"],
  station: ["online", "battery", "battery_low", "voltage", "battery_voltage", "linkquality", "rssi", "last_seen", "source", "packets", "button"],
};

/** { appareil: { clé: entity_id } } pour toutes les stations WS90. */
function stations(hass) {
  const r = {};
  for (const e of Object.values(hass.entities || {}))
    if (e.platform === "ws90" && e.translation_key) (r[e.device_id] ??= {})[e.translation_key] = e.entity_id;
  return r;
}

const NS = "http://www.w3.org/2000/svg";
const svg = (balise, attributs = {}, texte) => {
  const e = document.createElementNS(NS, balise);
  for (const k in attributs) e.setAttribute(k, attributs[k]);
  if (texte != null) e.textContent = texte;
  return e;
};
const html = (balise, classe, ...enfants) => {
  const e = document.createElement(balise);
  if (classe) e.className = classe;
  e.append(...enfants);
  return e;
};

const STYLE = `
:host{display:block;container-type:inline-size}
ha-card{overflow:hidden;height:100%}
button{font:inherit;color:inherit;background:none;border:0;padding:0;margin:0;text-align:inherit;cursor:pointer;min-width:0}
:focus-visible{outline:2px solid var(--primary-color,#257de0);outline-offset:2px}
.ciel{position:relative;isolation:isolate;overflow:hidden;color:#fff;padding:22px 24px;display:flex;flex-wrap:wrap;gap:16px 28px;justify-content:space-between;align-items:center;background:linear-gradient(165deg,var(--c1),var(--c2));transition:background 1s;--c1:#355a80;--c2:#5d7f9f}
.ciel :focus-visible{outline-color:#fff}
.ciel[data-c=sunny]{--c1:#1158a8;--c2:#2f7fc0}
.ciel[data-c=partlycloudy]{--c1:#2a5e92;--c2:#4a7ea8}
.ciel[data-c=cloudy]{--c1:#46586a;--c2:#66798a}
.ciel[data-c=rainy],.ciel[data-c=snowy-rainy]{--c1:#2c4257;--c2:#4d687e}
.ciel[data-c=pouring]{--c1:#1d2c3b;--c2:#3b5265}
.ciel[data-c=windy]{--c1:#2f5e74;--c2:#4c7f92}
.ciel[data-c=clear-night]{--c1:#0a1230;--c2:#26356b}
.ciel.nuit:not([data-c=clear-night]){--c1:#141b2c;--c2:#33405a}
.decor{position:absolute;inset:0;z-index:-1;pointer-events:none}
.astre{position:absolute;right:34%;top:-46px;width:150px;height:150px;border-radius:50%;background:radial-gradient(circle,#ffe9a8 0 30%,#ffd45c66 46%,transparent 70%);animation:pulse 7s ease-in-out infinite}
.lune{position:absolute;right:38%;top:20px;width:44px;height:44px;border-radius:50%;box-shadow:inset -13px -5px 0 0 #f4f0dc;transform:rotate(-20deg)}
.etoile{position:absolute;width:2px;height:2px;border-radius:50%;background:#fff;animation:scintille 4s ease-in-out infinite}
.nuage{position:absolute;width:190px;height:54px;border-radius:60px;background:#fff;opacity:.13;animation:derive linear infinite}
.nuage::before,.nuage::after{content:"";position:absolute;border-radius:50%;background:inherit}
.nuage::before{width:84px;height:84px;left:30px;top:-38px}.nuage::after{width:62px;height:62px;right:32px;top:-24px}
.goutte{position:absolute;top:-24px;width:1.5px;height:20px;background:linear-gradient(transparent,#dcefffbb);animation:tombe linear infinite}
.flocon{position:absolute;top:-10px;width:5px;height:5px;border-radius:50%;background:#fffc;animation:tombe linear infinite}
.souffle{position:absolute;height:2px;width:120px;border-radius:2px;background:linear-gradient(90deg,transparent,#fff7,transparent);animation:derive linear infinite}
@keyframes pulse{50%{transform:scale(1.08)}}
@keyframes scintille{50%{opacity:.2}}
@keyframes derive{from{transform:translateX(-220px)}to{transform:translateX(1300px)}}
@keyframes tombe{to{transform:translate(-26px,420px)}}
.temp{font-size:clamp(60px,15cqw,92px);line-height:1;font-weight:300;letter-spacing:-.04em;display:block}
.temp small{font-size:.36em;vertical-align:1.05em;letter-spacing:0;margin-left:.08em}
.phrase{font-size:20px;font-weight:500;margin-top:6px}
.sous{display:flex;flex-wrap:wrap;gap:2px 16px;margin-top:6px;font-size:14px}
.sous b,.ventinfo b{font-weight:600}
.vent{display:flex;align-items:center;gap:16px}
.vent svg{width:132px;height:132px;flex:none}
.ventinfo{font-size:14px;line-height:1.5}.ventinfo .gros{font-size:26px;line-height:1.2;display:block}
.aiguille{transition:transform 1s ease-out;transform-origin:80px 80px}
.avis{padding:12px 24px;font-size:14px;background:var(--warning-color,#fbb315);color:#191919}
.grille{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:1px;background:var(--divider-color)}
.case{background:var(--ha-card-background,var(--card-background-color));padding:14px 18px;display:grid;grid-template-columns:auto 1fr;gap:0 12px;align-items:center;align-content:center}
.case:hover{background:color-mix(in srgb,var(--primary-text-color) 4%,var(--ha-card-background,var(--card-background-color)))}
.case ha-state-icon{grid-row:1/3;color:var(--secondary-text-color);--mdc-icon-size:24px}
.case .v{font-size:18px;font-weight:500;color:var(--primary-text-color);overflow-wrap:anywhere}
.case .n{font-size:13px;color:var(--secondary-text-color);overflow:hidden;text-overflow:ellipsis}
.graphs{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(280px,100%),1fr));gap:8px 24px;padding:16px 18px 14px;border-top:1px solid var(--divider-color)}
.graph{position:relative;min-width:0;--trait:#257de0}
.sombre .graph{--trait:#338ced}
.graph h3{margin:0 0 4px;font-size:13px;font-weight:500;color:var(--secondary-text-color)}
.graph svg{display:block;width:100%;height:124px;touch-action:pan-y}
.graph text{font-size:11px;fill:var(--secondary-text-color)}
.bulle{position:absolute;top:22px;pointer-events:none;padding:5px 9px;border-radius:8px;font-size:12px;white-space:nowrap;background:var(--card-background-color);color:var(--primary-text-color);border:1px solid var(--divider-color);box-shadow:0 3px 10px #0003}
@container (max-width:640px){.grille{grid-template-columns:repeat(2,minmax(0,1fr))}.case{padding:13px 14px}.astre{right:-34px;top:-40px}.lune{right:28px}}
.absente{padding:24px;color:var(--primary-text-color)}
[hidden]{display:none!important}
@media (prefers-reduced-motion:reduce){.decor *{animation:none!important}.goutte{top:30%}.aiguille{transition:none}}
`;

class WS90Card extends HTMLElement {
  setConfig(config) {
    this._config = config || {};
    this._pret = false;
    if (this._hass) this.hass = this._hass;
  }
  static getStubConfig() { return {}; }
  getCardSize() { return 8; }
  getGridOptions() { return { columns: "full", min_columns: 6, rows: "auto" }; }

  connectedCallback() {
    this._horloge = setInterval(() => this._charger(), 300000);
    this._taille = new ResizeObserver(() => this._dessiner());
    this._taille.observe(this);
    if (this._pret) this._charger();
  }
  disconnectedCallback() {
    clearInterval(this._horloge);
    this._taille?.disconnect();
  }

  set hass(hass) {
    const avant = this._hass;
    this._hass = hass;
    if (!this._config) return;
    if (!avant || avant.entities !== hass.entities || !this._ids) {
      const toutes = stations(hass);
      this._ids = toutes[this._config.device_id] || Object.values(toutes)[0] || null;
    }
    const change = !this._pret || !avant || avant.locale !== hass.locale || avant.themes !== hass.themes ||
      hass.states["sun.sun"]?.state !== avant.states["sun.sun"]?.state ||
      Object.values(this._ids || {}).some((id) => avant.states[id] !== hass.states[id]);
    if (change) this._afficher();
  }

  _etat(cle) {
    const e = this._hass.states[this._ids?.[cle]];
    return e && !["unknown", "unavailable"].includes(e.state) ? e : null;
  }
  _texte(cle) {
    const e = this._etat(cle);
    return e ? this._hass.formatEntityState(e) : "–";
  }
  _nombre(v, d) {
    const l = this._hass.locale?.language || "fr";
    return Number(v).toLocaleString(l, { minimumFractionDigits: d, maximumFractionDigits: d });
  }
  _details(cle) {
    const entityId = this._ids?.[cle];
    if (entityId) this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId }, bubbles: true, composed: true }));
  }
  _lien(cle, classe, ...enfants) {
    const b = html("button", classe, ...enfants);
    b.type = "button";
    b.addEventListener("click", () => this._details(cle));
    return b;
  }

  _construire() {
    const racine = this.shadowRoot || this.attachShadow({ mode: "open" });
    const style = html("style");
    style.textContent = STYLE;
    const carte = document.createElement("ha-card");
    racine.replaceChildren(style, carte);
    this._carte = carte;
    this._pret = true;
    this._decorActuel = null;
    if (!this._ids) return;
    const t = textes(this._hass);
    const r = (this._refs = {});
    r.decor = html("div", "decor");
    r.temp = this._lien("temperature", "temp");
    r.phrase = html("div", "phrase");
    r.sous = html("div", "sous");
    r.rose = svg("svg", { viewBox: "0 0 160 160", role: "img" });
    r.ventinfo = html("div", "ventinfo");
    this._rose(r.rose, t);
    r.ciel = html("div", "ciel", r.decor, html("div", "", r.temp, r.phrase, r.sous),
      this._lien("wind_speed", "vent", r.rose, r.ventinfo));
    r.avis = html("div", "avis");
    r.avis.setAttribute("role", "status");
    r.cases = {};
    r.grille = html("div", "grille");
    for (const cle of ["rain_today", "humidity", "pressure_sea", "forecast", "uv_index", "illuminance", "sunshine_today", "battery"]) {
      if (!this._ids[cle]) continue;
      const c = (r.cases[cle] = { icone: document.createElement("ha-state-icon"), v: html("span", "v"), n: html("span", "n") });
      r.grille.append(this._lien(cle, "case", c.icone, c.v, c.n));
    }
    carte.append(r.ciel, r.avis, r.grille);
    if (this._config.charts !== false) {
      r.gTemp = this._graphique(t.temp24);
      r.gPluie = this._graphique(t.pluie7);
      carte.append(html("div", "graphs", r.gTemp.boite, r.gPluie.boite));
      this._charger();
    }
  }

  _rose(s, t) {
    s.append(svg("circle", { cx: 80, cy: 80, r: 60, fill: "#ffffff14", stroke: "#ffffff80", "stroke-width": 1.5 }));
    for (let i = 0; i < 16; i++) {
      const a = (i * Math.PI) / 8, l = i % 4 ? 55 : 51;
      s.append(svg("line", { x1: 80 + Math.sin(a) * l, y1: 80 - Math.cos(a) * l, x2: 80 + Math.sin(a) * 60, y2: 80 - Math.cos(a) * 60, stroke: "#ffffffb0" }));
    }
    for (const [k, x, y] of [["n", 80, 14], ["e", 151, 85], ["s", 80, 156], ["o", 9, 85]])
      s.append(svg("text", { x, y, "text-anchor": "middle", fill: "#fff", "font-size": 13, "font-weight": 600 }, t.points[k]));
    // La flèche montre où va le vent ; les lettres au centre disent d'où il vient.
    this._aiguille = svg("path", { class: "aiguille", d: "M80 28v22M80 110v22M71 122l9 11 9-11", fill: "none", stroke: "#fff", "stroke-width": 4, "stroke-linecap": "round", "stroke-linejoin": "round" });
    this._cardinal = svg("text", { x: 80, y: 87, "text-anchor": "middle", fill: "#fff", "font-size": 20, "font-weight": 600 });
    s.append(this._aiguille, this._cardinal);
  }

  _afficher() {
    if (!this._pret || !!this._refs !== !!this._ids) { this._refs = null; this._construire(); }
    const t = textes(this._hass);
    if (!this._ids) {
      this._carte.replaceChildren(html("div", "absente", t.absente));
      return;
    }
    const r = this._refs, cond = this._etat("weather")?.state || "cloudy";
    const nuit = this._hass.states["sun.sun"]?.state === "below_horizon";
    this._carte.classList.toggle("sombre", !!this._hass.themes?.darkMode);
    r.ciel.dataset.c = cond;
    r.ciel.classList.toggle("nuit", nuit);
    this._decor(cond, nuit);

    const temp = this._etat("temperature");
    r.temp.replaceChildren(temp ? this._nombre(temp.state, 1) : "–", html("small", "", temp?.attributes.unit_of_measurement || "°C"));
    r.phrase.textContent = this._etat("weather") ? t.cond[cond] || cond : "";
    const info = (nom, cle) => html("span", "", `${nom} `, html("b", "", this._texte(cle)));
    r.sous.replaceChildren(info(t.ressenti, "feels_like"), info(t.mini, "temperature_min_today"), info(t.maxi, "temperature_max_today"));

    const dir = this._etat("wind_direction");
    this._aiguille.style.visibility = dir ? "" : "hidden";
    if (dir) this._tourner(Number(dir.state));
    this._cardinal.textContent = dir ? this._texte("wind_cardinal") : "–";
    r.rose.setAttribute("aria-label", `${t.vent} ${this._texte("wind_cardinal")}`);
    r.ventinfo.replaceChildren(html("b", "gros", this._texte("wind_speed")), html("div", "", this._texte("beaufort_description")),
      html("div", "", `${t.rafale} `, html("b", "", this._texte("wind_gust"))),
      html("div", "", `${t.maxi} `, html("b", "", this._texte("wind_gust_max_today"))));

    const vue = this._etat("last_seen"), enLigne = this._etat("online")?.state === "on";
    r.avis.hidden = enLigne;
    if (!enLigne) r.avis.textContent = vue ? `${t.muette} ${new Date(vue.state).toLocaleString(this._hass.locale?.language, { dateStyle: "short", timeStyle: "short" })}` : t.attente;

    const complement = { pressure_sea: "pressure_trend", uv_index: "uv_level", illuminance: "sky", rain_today: "rain_level" };
    for (const [cle, c] of Object.entries(r.cases)) {
      const e = this._hass.states[this._ids[cle]];
      c.icone.hass = this._hass;
      c.icone.stateObj = e;
      c.v.textContent = cle === "uv_index" && this._etat(cle) ? this._nombre(this._etat(cle).state, 1) : this._texte(cle);
      c.v.title = c.v.textContent;
      const nom = this._hass.entities[this._ids[cle]]?.name || e?.attributes.friendly_name || cle;
      const plus = !["none", "aucune", undefined].includes(this._etat(complement[cle])?.state) && complement[cle];
      c.n.textContent = t.courts[cle] + (plus ? ` · ${this._texte(plus)}` : "");
      c.n.parentElement.title = nom;
    }
  }

  _tourner(cible) {
    // Prend le plus court chemin, sans faire un tour complet entre 359° et 1°.
    const a = this._angle ?? cible;
    this._angle = a + ((((cible - a) % 360) + 540) % 360) - 180;
    this._aiguille.style.transform = `rotate(${this._angle}deg)`;
  }

  _decor(cond, nuit) {
    const cle = cond + nuit;
    if (this._decorActuel === cle) return;
    this._decorActuel = cle;
    const d = this._refs.decor, h = () => Math.random();
    d.replaceChildren();
    const ajouter = (classe, n, style) => {
      for (let i = 0; i < n; i++) { const e = html("i", classe); Object.assign(e.style, style(i)); d.append(e); }
    };
    if (nuit && ["clear-night", "partlycloudy"].includes(cond)) {
      ajouter("etoile", 34, () => ({ left: `${h() * 100}%`, top: `${h() * 85}%`, animationDelay: `${-h() * 4}s` }));
      ajouter("lune", 1, () => ({}));
    }
    if (!nuit && ["sunny", "partlycloudy", "windy"].includes(cond)) ajouter("astre", 1, () => ({}));
    const nuages = { partlycloudy: 2, cloudy: 5, rainy: 4, pouring: 6, "snowy-rainy": 4, windy: 2 }[cond] || 0;
    ajouter("nuage", nuages, (i) => ({ top: `${8 + ((i * 37) % 62)}%`, animationDuration: `${70 + h() * 60}s`, animationDelay: `${-h() * 120}s` }));
    if (["rainy", "pouring"].includes(cond))
      ajouter("goutte", cond === "pouring" ? 80 : 36, () => ({ left: `${h() * 104}%`, animationDuration: `${0.7 + h() * 0.5}s`, animationDelay: `${-h() * 2}s` }));
    if (cond === "snowy-rainy") ajouter("flocon", 40, () => ({ left: `${h() * 104}%`, animationDuration: `${5 + h() * 5}s`, animationDelay: `${-h() * 9}s` }));
    if (cond === "windy") ajouter("souffle", 8, () => ({ top: `${h() * 95}%`, animationDuration: `${4 + h() * 4}s`, animationDelay: `${-h() * 8}s` }));
  }

  // ---- graphiques ----

  _graphique(titre) {
    const g = { boite: html("div", "graph", html("h3", "", titre)), svg: svg("svg", { tabindex: 0, role: "img" }), bulle: html("div", "bulle"), titre };
    g.bulle.hidden = true;
    g.boite.append(g.svg, g.bulle);
    const viser = (i) => g.viser?.(i);
    g.svg.addEventListener("pointermove", (e) => viser(g.proche?.(e.clientX)));
    g.svg.addEventListener("pointerleave", () => viser(null));
    g.svg.addEventListener("blur", () => viser(null));
    g.svg.addEventListener("focus", () => g.svg.matches(":focus-visible") && viser(g.points.length - 1));
    g.svg.addEventListener("keydown", (e) => {
      const pas = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
      if (pas && g.viser) { e.preventDefault(); viser(Math.max(0, Math.min(g.points.length - 1, (g.i ?? g.points.length) + pas))); }
    });
    g.points = [];
    return g;
  }

  async _charger() {
    if (!this._hass || !this._refs?.gTemp) return;
    const maintenant = Date.now(), refs = this._refs;
    const debut = new Date(maintenant - 864e5), jour = new Date();
    jour.setHours(0, 0, 0, 0);
    jour.setDate(jour.getDate() - 6);
    const [hist, stats] = await Promise.all([
      this._hass.callWS({ type: "history/history_during_period", start_time: debut.toISOString(), end_time: new Date(maintenant).toISOString(), entity_ids: [this._ids.temperature], minimal_response: true, no_attributes: true }).catch(() => ({})),
      this._hass.callWS({ type: "recorder/statistics_during_period", start_time: jour.toISOString(), period: "day", statistic_ids: [this._ids.rain_total], types: ["change"] }).catch(() => ({})),
    ]);
    if (refs !== this._refs) return;
    const pts = (hist[this._ids.temperature] || []).map((p) => ({ t: (p.lu ?? p.lc) * 1000, v: parseFloat(p.s) })).filter((p) => isFinite(p.v));
    if (pts.length) pts[0].t = Math.max(pts[0].t, debut.getTime());
    // Une valeur par tranche de 10 minutes suffit à cette taille.
    refs.gTemp.points = pts.filter((p, i) => i === pts.length - 1 || Math.floor(p.t / 6e5) !== Math.floor(pts[i + 1].t / 6e5));
    const parJour = new Map((stats[this._ids.rain_total] || []).map((s) => [new Date(s.start).toDateString(), Math.max(0, s.change || 0)]));
    // Les statistiques ont jusqu'à une heure de retard : aujourd'hui vient du capteur.
    const auj = this._etat("rain_today");
    if (auj) parJour.set(new Date().toDateString(), Number(auj.state));
    refs.gPluie.points = parJour.size ? [...Array(7)].map((_, i) => { const d = new Date(jour); d.setDate(d.getDate() + i); return { t: d.getTime(), v: parJour.get(d.toDateString()) ?? null }; }) : [];
    this._dessiner();
  }

  _dessiner() {
    if (!this._refs?.gTemp) return;
    const lang = this._hass.locale?.language, unite = (cle) => this._hass.states[this._ids[cle]]?.attributes.unit_of_measurement || "";
    this._ligne(this._refs.gTemp, unite("temperature"), lang);
    this._barres(this._refs.gPluie, unite("rain_total"), lang);
  }

  _cadre(g, min, max, dec) {
    const W = Math.max(200, g.boite.clientWidth), H = 124, L = 34, R = 6, T = 8, B = 20;
    g.svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    g.svg.replaceChildren();
    g.bulle.hidden = true;
    const y = (v) => T + ((max - v) / (max - min)) * (H - T - B);
    for (const v of [min, (min + max) / 2, max]) {
      g.svg.append(svg("line", { x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: "var(--divider-color)" }));
      g.svg.append(svg("text", { x: L - 6, y: y(v) + 4, "text-anchor": "end" }, this._nombre(v, dec)));
    }
    return { W, H, L, R, T, B, y };
  }
  _vide(g) {
    g.viser = g.proche = null;
    const W = Math.max(200, g.boite.clientWidth);
    g.svg.setAttribute("viewBox", `0 0 ${W} 124`);
    g.svg.replaceChildren(svg("text", { x: W / 2, y: 64, "text-anchor": "middle" }, textes(this._hass).vide));
    g.svg.setAttribute("aria-label", `${g.titre} : ${textes(this._hass).vide}`);
  }
  _bulle(g, x, W, ...contenu) {
    g.bulle.replaceChildren(...contenu);
    g.bulle.hidden = false;
    const l = g.bulle.offsetWidth;
    g.bulle.style.left = `${x + 10 + l > W ? x - 10 - l : x + 10}px`;
  }

  _ligne(g, unite, lang) {
    const p = g.points;
    if (p.length < 2) return this._vide(g);
    const vs = p.map((q) => q.v), bas = Math.min(...vs), haut = Math.max(...vs);
    const min = Math.floor(bas - 0.5), ecart = Math.max(2, Math.ceil(haut + 0.5) - min), max = min + ecart + (ecart % 2);
    const { W, H, L, R, T, B, y } = this._cadre(g, min, max, 0);
    const fin = Date.now(), debut = fin - 864e5, x = (t) => L + ((t - debut) / 864e5) * (W - L - R);
    const heure = new Date(debut);
    heure.setMinutes(0, 0, 0);
    for (; heure < fin; heure.setHours(heure.getHours() + 1))
      if (heure.getHours() % 6 === 0 && x(+heure) > L + 12 && x(+heure) < W - 18)
        g.svg.append(svg("text", { x: x(+heure), y: H - 4, "text-anchor": "middle" }, heure.toLocaleTimeString(lang, { hour: "numeric" })));
    // La température n'est enregistrée que lorsqu'elle change : on prolonge jusqu'à maintenant.
    const traits = [...p, { t: fin, v: p[p.length - 1].v }];
    g.svg.append(svg("path", { d: traits.map((q, i) => `${i ? "L" : "M"}${x(q.t).toFixed(1)} ${y(q.v).toFixed(1)}`).join(""), fill: "none", stroke: "var(--trait)", "stroke-width": 2, "stroke-linejoin": "round" }));
    const vise = svg("line", { y1: T, y2: H - B, stroke: "var(--secondary-text-color)", visibility: "hidden" });
    const point = svg("circle", { r: 4, fill: "var(--trait)", stroke: "var(--card-background-color)", "stroke-width": 2, visibility: "hidden" });
    g.svg.append(vise, point);
    g.svg.setAttribute("aria-label", `${g.titre} : ${this._nombre(bas, 1)} – ${this._nombre(haut, 1)} ${unite}`);
    g.proche = (cx) => {
      const t = debut + ((cx - g.svg.getBoundingClientRect().left - L) / (W - L - R)) * 864e5;
      return p.reduce((m, q, i) => (Math.abs(q.t - t) < Math.abs(p[m].t - t) ? i : m), 0);
    };
    g.viser = (i) => {
      g.i = i;
      for (const e of [vise, point]) e.setAttribute("visibility", i == null ? "hidden" : "visible");
      if (i == null) return void (g.bulle.hidden = true);
      const q = p[i], px = x(q.t);
      vise.setAttribute("x1", px); vise.setAttribute("x2", px);
      point.setAttribute("cx", px); point.setAttribute("cy", y(q.v));
      this._bulle(g, px, W, html("b", "", `${this._nombre(q.v, 1)} ${unite}`), ` ${new Date(q.t).toLocaleTimeString(lang, { hour: "2-digit", minute: "2-digit" })}`);
    };
  }

  _barres(g, unite, lang) {
    const p = g.points;
    if (!p.length) return this._vide(g);
    const plafond = Math.max(...p.map((q) => q.v || 0)), max = [1, 2, 5, 10, 20, 50, 100, 200, 500].find((m) => m >= plafond) || Math.ceil(plafond);
    const { W, H, L, R, y } = this._cadre(g, 0, max, max < 4 ? 1 : 0);
    const pas = (W - L - R) / p.length, l = Math.min(28, pas - 6);
    const barres = p.map((q, i) => {
      const x = L + pas * (i + 0.5), h = y(0) - y(q.v || 0), r = Math.min(4, h);
      const b = svg("path", { fill: "var(--trait)", d: q.v ? `M${x - l / 2} ${y(0)}v${-(h - r)}q0 ${-r} ${r} ${-r}h${l - 2 * r}q${r} 0 ${r} ${r}v${h - r}z` : "" });
      g.svg.append(b, svg("text", { x, y: H - 4, "text-anchor": "middle" }, new Date(q.t).toLocaleDateString(lang, { weekday: "short" })));
      return b;
    });
    const total = p.reduce((s, q) => s + (q.v || 0), 0);
    g.svg.setAttribute("aria-label", `${g.titre} : ${this._nombre(total, 1)} ${unite}`);
    g.proche = (cx) => Math.max(0, Math.min(p.length - 1, Math.floor((cx - g.svg.getBoundingClientRect().left - L) / pas)));
    g.viser = (i) => {
      g.i = i;
      barres.forEach((b, k) => b.setAttribute("opacity", i == null || k === i ? 1 : 0.45));
      if (i == null) return void (g.bulle.hidden = true);
      this._bulle(g, L + pas * (i + 0.5), W, html("b", "", p[i].v == null ? "–" : `${this._nombre(p[i].v, 1)} ${unite}`), ` ${new Date(p[i].t).toLocaleDateString(lang, { weekday: "long", day: "numeric" })}`);
    };
  }
}

/** Tableau de bord généré : carte, toutes les mesures par thème, graphiques. */
class WS90Dashboard extends HTMLElement {
  static async generate(config, hass) {
    const t = textes(hass), toutes = Object.entries(stations(hass));
    if (!toutes.length) return { views: [{ title: t.vues.meteo, cards: [{ type: "custom:ws90-card" }] }] };
    const views = [];
    for (const [appareil, ids] of toutes) {
      const suffixe = toutes.length > 1 ? ` – ${hass.devices[appareil]?.name_by_user || hass.devices[appareil]?.name || ""}` : "";
      const chemin = (n) => (toutes.length > 1 ? `${n}-${appareil.slice(0, 6)}` : n);
      const tuile = (cle) => ({ type: "tile", entity: ids[cle], name: { type: "entity" }, grid_options: { columns: 12 } });
      const section = (g, colonnes = 1) => ({
        type: "grid", column_span: colonnes,
        cards: [{ type: "heading", heading: t.groupes[g] }, ...GROUPES[g].filter((c) => ids[c]).map(tuile)],
      });
      const courbe = (titre, cles, heures = 24) => ({
        type: "grid",
        cards: [{ type: "history-graph", title: titre, hours_to_show: heures, grid_options: { columns: "full" }, entities: cles.filter((c) => ids[c]).map((c) => ({ entity: ids[c], name: { type: "entity" } })) }],
      });
      views.push(
        { title: t.vues.meteo + suffixe, path: chemin("meteo"), icon: "mdi:weather-partly-cloudy", type: "sections", max_columns: 3,
          sections: [{ type: "grid", column_span: 2, cards: [{ type: "custom:ws90-card", device_id: appareil }] }, section("alertes")] },
        { title: t.vues.mesures + suffixe, path: chemin("mesures"), icon: "mdi:format-list-bulleted-type", type: "sections", max_columns: 4,
          sections: Object.keys(GROUPES).filter((g) => g !== "alertes").map((g) => section(g)) },
        { title: t.vues.graphiques + suffixe, path: chemin("graphiques"), icon: "mdi:chart-line", type: "sections", max_columns: 2,
          sections: [
            courbe(t.groupes.temperature, ["temperature", "feels_like", "dew_point"]),
            courbe(t.groupes.vent, ["wind_speed_10m", "wind_gust"]),
            courbe(t.groupes.pluie, ["rain_today", "rain_rate"], 72),
            courbe(t.groupes.pression, ["pressure_sea"], 72),
            courbe(t.groupes.humidite, ["humidity"]),
            courbe(t.groupes.soleil, ["irradiance", "uv_index"]),
          ] },
      );
    }
    return { views };
  }
}

const definir = (nom, classe) => customElements.get(nom) || customElements.define(nom, classe);
definir("ws90-card", WS90Card);
definir("ll-strategy-dashboard-ws90", WS90Dashboard);

const T0 = textes({ language: document.documentElement.lang || navigator.language });
(window.customCards ??= []).push({ type: "ws90-card", name: "Station WS90", description: T0.description, preview: true, documentationURL: "https://github.com/martinxeur/Home-Assistant-WS90" });
(window.customStrategies ??= []).push({ type: "ws90", strategyType: "dashboard", name: T0.tableau, description: T0.tableauDesc, documentationURL: "https://github.com/martinxeur/Home-Assistant-WS90" });
