"""Aussehen und Verhalten der Kanal-Übersicht (CSS, JavaScript, Grundgerüst).

zahlen_holen.py füllt nur noch die %%PLATZHALTER%% mit den Zahlen. Hier steht kein f-String,
deshalb darf CSS/JS normale geschweifte Klammern enthalten.
"""

CSS = r"""
:root {
  --bg:#f5f4ef; --bg2:#ecebe4; --panel:#ffffff; --panel2:#faf9f6; --fg:#1b1a18; --muted:#6a6862; --line:#e4e1d8;
  --ok:#23804a; --warn:#b35c00; --bad:#c0392b; --accent:#c96442; --accent2:#e58a68;
  --c-tt:#257de0; --c-yt:#f47230; --c-ig:#00b894; --grid:#ebe8df;
  --shadow:0 1px 2px rgba(30,25,15,.05), 0 8px 24px -12px rgba(30,25,15,.18);
  --r:16px;
}
:root[data-theme=dark] {
  --bg:#161513; --bg2:#1d1c19; --panel:#22211e; --panel2:#1c1b18; --fg:#f3f1ea; --muted:#a6a39a; --line:#36342f;
  --ok:#6cc08b; --warn:#f0a04b; --bad:#ef7b6d; --accent:#e07a57; --accent2:#c96442;
  --c-tt:#4b9bf2; --c-yt:#f98a4f; --c-ig:#2fd1ad; --grid:#33312c;
  --shadow:0 1px 2px rgba(0,0,0,.3), 0 10px 28px -12px rgba(0,0,0,.6);
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme=light]) {
    --bg:#161513; --bg2:#1d1c19; --panel:#22211e; --panel2:#1c1b18; --fg:#f3f1ea; --muted:#a6a39a; --line:#36342f;
    --ok:#6cc08b; --warn:#f0a04b; --bad:#ef7b6d; --accent:#e07a57; --accent2:#c96442;
    --c-tt:#4b9bf2; --c-yt:#f98a4f; --c-ig:#2fd1ad; --grid:#33312c;
    --shadow:0 1px 2px rgba(0,0,0,.3), 0 10px 28px -12px rgba(0,0,0,.6);
  }
}
* { box-sizing:border-box; }
html { scroll-behavior:smooth; scroll-padding-top:76px; }
body { margin:0; background:radial-gradient(1200px 500px at 85% -10%, color-mix(in srgb, var(--accent) 10%, transparent), transparent 60%), var(--bg);
  color:var(--fg); font:15px/1.5 "Segoe UI Variable", "Segoe UI", system-ui, -apple-system, sans-serif; -webkit-font-smoothing:antialiased; }
a { color:inherit; }
code { background:var(--bg2); padding:1px 6px; border-radius:6px; font-size:.9em; }
.num, td.zahl, .big, .kpi b { font-variant-numeric:tabular-nums; }

/* Kopfleiste */
.top { position:sticky; top:0; z-index:20; backdrop-filter:blur(14px) saturate(1.4); background:color-mix(in srgb, var(--bg) 82%, transparent); border-bottom:1px solid var(--line); }
.top-in { max-width:1240px; margin:0 auto; padding:10px 20px; display:flex; align-items:center; gap:18px; }
.logo { display:flex; align-items:center; gap:10px; font:600 17px/1 Georgia, "Times New Roman", serif; white-space:nowrap; }
.logo i { width:32px; height:32px; border-radius:10px; background:linear-gradient(135deg,var(--accent),var(--accent2)); display:grid; place-items:center; color:#fff; font:700 17px/1 Georgia, serif; font-style:normal; box-shadow:0 4px 12px -4px var(--accent); }
.nav { display:flex; gap:2px; overflow-x:auto; scrollbar-width:none; flex:1; }
.nav a { text-decoration:none; color:var(--muted); font-weight:600; font-size:13px; padding:7px 11px; border-radius:9px; white-space:nowrap; }
.nav a:hover { background:var(--bg2); color:var(--fg); }
.tools { display:flex; align-items:center; gap:8px; }
.icon-btn { border:1px solid var(--line); background:var(--panel); color:var(--fg); width:36px; height:36px; border-radius:10px; cursor:pointer; font-size:16px; display:grid; place-items:center; }
.fahrplan { font:600 13px system-ui, sans-serif; padding:9px 12px; border-radius:10px; border:1px solid var(--line); background:var(--panel); color:var(--fg); text-decoration:none; white-space:nowrap; }
.fahrplan:hover { border-color:var(--accent); }
.icon-btn:hover { border-color:var(--accent); }
#erneuern { display:inline-flex; align-items:center; gap:6px; text-decoration:none; font:600 13px system-ui, sans-serif; padding:9px 14px; border-radius:10px; border:0; background:var(--accent); color:#fff; cursor:pointer; box-shadow:0 6px 16px -8px var(--accent); white-space:nowrap; }
#erneuern:hover { filter:brightness(1.06); }
#erneuern:disabled { opacity:.65; cursor:wait; }

main { max-width:1240px; margin:0 auto; padding:22px 20px 60px; display:flex; flex-direction:column; gap:26px; }
section { scroll-margin-top:76px; }
.shead { display:flex; align-items:baseline; justify-content:space-between; flex-wrap:wrap; gap:6px 16px; margin:0 0 12px; }
.shead h2 { margin:0; font:600 21px/1.2 Georgia, "Times New Roman", serif; letter-spacing:-.01em; }
.shead p, .note { margin:0; color:var(--muted); font-size:13px; }
.panel { background:var(--panel); border:1px solid var(--line); border-radius:var(--r); padding:18px; box-shadow:var(--shadow); }
.wrap { overflow-x:auto; }

/* Kopfbereich */
.hero { display:flex; justify-content:space-between; gap:18px; flex-wrap:wrap; align-items:flex-end; }
.hero h1 { margin:0; font:600 34px/1.1 Georgia, "Times New Roman", serif; letter-spacing:-.02em; }
.hero h1 span { color:var(--accent); }
.stand { display:flex; gap:8px; flex-wrap:wrap; }
.chip { display:inline-flex; align-items:center; gap:6px; padding:4px 10px; border-radius:99px; border:1px solid var(--line); background:var(--panel); font-size:12px; color:var(--muted); white-space:nowrap; }
.chip i { width:8px; height:8px; border-radius:50%; background:var(--ok); }
.chip.alt i { background:var(--warn); } .chip.aus i { background:var(--bad); }
.chip b { color:var(--fg); font-weight:600; }

/* Kennzahlen */
.kpis { display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:12px; }
.kpi { background:var(--panel); border:1px solid var(--line); border-radius:14px; padding:14px 16px; box-shadow:var(--shadow); position:relative; overflow:hidden; }
.kpi::after { content:""; position:absolute; inset:auto -20px -30px auto; width:90px; height:90px; border-radius:50%; background:color-mix(in srgb, var(--accent) 9%, transparent); }
.kpi small { display:block; color:var(--muted); font-size:12px; font-weight:600; letter-spacing:.02em; }
.kpi b { display:block; font:600 30px/1.15 Georgia, serif; margin:4px 0 2px; position:relative; z-index:1; }
.kpi em { font-style:normal; font-size:12px; color:var(--muted); position:relative; z-index:1; }
.delta { color:var(--ok); font-weight:600; } .delta.neg { color:var(--bad); } .delta.null { color:var(--muted); font-weight:400; }

/* Plattformkarten */
.cards { display:grid; grid-template-columns:repeat(auto-fit,minmax(300px,1fr)); gap:16px; }
.card { background:var(--panel); border:1px solid var(--line); border-radius:var(--r); padding:18px 18px 16px; box-shadow:var(--shadow); position:relative; overflow:hidden; }
.card::before { content:""; position:absolute; left:0; right:0; top:0; height:4px; background:var(--pc); }
.card.tt { --pc:var(--c-tt); } .card.yt { --pc:var(--c-yt); } .card.ig { --pc:var(--c-ig); }
.card .head { display:flex; justify-content:space-between; align-items:center; margin-bottom:6px; }
.card h3 { margin:0; font-size:17px; display:flex; align-items:center; gap:8px; }
.card h3 i { width:11px; height:11px; border-radius:50%; background:var(--pc); box-shadow:0 0 0 4px color-mix(in srgb, var(--pc) 20%, transparent); }
.card .head a { font-size:12px; color:var(--muted); text-decoration:none; border:1px solid var(--line); padding:3px 9px; border-radius:99px; }
.card .head a:hover { color:var(--fg); border-color:var(--pc); }
.big { font:600 40px/1.05 Georgia, serif; letter-spacing:-.02em; }
.lbl { color:var(--muted); font-size:12px; }
.cardtop { display:flex; justify-content:space-between; align-items:flex-end; gap:12px; margin:6px 0 10px; }
.spark { width:130px; height:44px; flex:none; }
.spark path.l { fill:none; stroke:var(--pc); stroke-width:2; stroke-linejoin:round; stroke-linecap:round; }
.spark path.f { fill:color-mix(in srgb, var(--pc) 16%, transparent); stroke:none; }
.stats { display:grid; grid-template-columns:repeat(3,1fr); gap:8px; margin-top:6px; }
.stats div { background:var(--panel2); border:1px solid var(--line); border-radius:10px; padding:8px 10px; }
.stats dt { color:var(--muted); font-size:11px; font-weight:600; } .stats dd { margin:0; font:600 16px/1.3 system-ui, sans-serif; font-variant-numeric:tabular-nums; }
.stats dd.warn { color:var(--warn); }
.best { margin-top:10px; font-size:13px; color:var(--muted); display:flex; gap:6px; align-items:center; flex-wrap:wrap; }
.best b { color:var(--fg); }

/* Auffälligkeiten */
.insights { display:grid; grid-template-columns:repeat(auto-fit,minmax(260px,1fr)); gap:12px; }
.insight { background:linear-gradient(180deg, color-mix(in srgb, var(--accent) 7%, var(--panel)), var(--panel)); border:1px solid var(--line); border-radius:14px; padding:14px 16px; font-size:14px; box-shadow:var(--shadow); }
.insight b { color:var(--accent); }
.insight small { display:block; color:var(--muted); font-size:11px; font-weight:700; letter-spacing:.06em; text-transform:uppercase; margin-bottom:4px; }

/* Verlauf */
.vkopf { display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; }
.seg { display:flex; gap:3px; background:var(--bg2); border:1px solid var(--line); border-radius:10px; padding:3px; }
.seg button { font:600 12.5px system-ui, sans-serif; border:0; background:transparent; color:var(--muted); padding:6px 12px; border-radius:7px; cursor:pointer; white-space:nowrap; }
.seg button[aria-selected="true"], .seg button.an { background:var(--panel); color:var(--fg); box-shadow:0 1px 3px rgba(0,0,0,.14); }
.legende { display:flex; gap:16px; margin:12px 0 4px; font-size:13px; color:var(--muted); flex-wrap:wrap; }
.legende i, i.punkt { display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:6px; vertical-align:-1px; }
.vbox { position:relative; }
#vsvg { width:100%; height:auto; display:block; overflow:visible; }
#vsvg text { fill:var(--muted); font:12px system-ui, sans-serif; } #vsvg text.wert { fill:var(--fg); font-weight:600; }
#vtip { position:absolute; pointer-events:none; background:var(--panel); border:1px solid var(--line); border-radius:10px; padding:9px 11px; font-size:13px; box-shadow:0 8px 24px rgba(0,0,0,.18); white-space:nowrap; z-index:3; }
#vtip b { display:block; margin-bottom:4px; } #vtip i { display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:6px; } #vtip span { display:flex; justify-content:space-between; gap:14px; }

/* Plan */
.plan { display:grid; grid-template-columns:repeat(auto-fill,minmax(270px,1fr)); gap:12px; }
.tag { background:var(--panel); border:1px solid var(--line); border-radius:14px; padding:12px 14px; box-shadow:var(--shadow); }
.tag h4 { margin:0 0 8px; font-size:14px; display:flex; align-items:center; gap:8px; }
.badge { font-size:10.5px; font-weight:700; letter-spacing:.05em; text-transform:uppercase; padding:2px 7px; border-radius:99px; background:var(--accent); color:#fff; }
.badge.grau { background:var(--bg2); color:var(--muted); }
.badge.dia { background:color-mix(in srgb, var(--ok) 18%, transparent); color:var(--ok); }
.badge.solo { background:color-mix(in srgb, var(--accent) 18%, transparent); color:var(--accent); }
.badge.alt { background:var(--bg2); color:var(--muted); }
.slot { padding:7px 0; border-top:1px dashed var(--line); }
.slot > span { display:block; font-size:11px; color:var(--muted); font-weight:700; letter-spacing:.05em; text-transform:uppercase; margin-bottom:4px; }
.chips { display:flex; flex-wrap:wrap; gap:5px; }
.pchip { font-size:12px; padding:3px 9px; border-radius:8px; border:1px solid color-mix(in srgb, var(--pc) 45%, var(--line)); background:color-mix(in srgb, var(--pc) 9%, var(--panel)); white-space:nowrap; }
.pchip.tt { --pc:var(--c-tt); } .pchip.yt { --pc:var(--c-yt); } .pchip.ig { --pc:var(--c-ig); }
.pchip small { color:var(--muted); } .pchip.d { box-shadow:inset 3px 0 0 var(--pc); }

/* Tabellen */
table { width:100%; border-collapse:collapse; font-variant-numeric:tabular-nums; }
th { text-align:left; color:var(--muted); font-size:12px; font-weight:700; border-bottom:1px solid var(--line); padding:8px 10px; white-space:nowrap; }
td { border-bottom:1px solid var(--line); padding:9px 10px; white-space:nowrap; vertical-align:middle; }
tbody tr:hover td, tbody tr:hover th { background:var(--panel2); }
td.num, th.num { text-align:right; }
.kommentare td.ktext { white-space:normal; min-width:240px; } .leer { color:var(--muted); } .warn { color:var(--warn); }
.mehr { font:600 13px system-ui, sans-serif; border:1px solid var(--line); background:var(--panel2); color:var(--fg); padding:9px 18px; border-radius:10px; cursor:pointer; }
.mehr:hover { border-color:var(--accent); color:var(--accent); }
.tools2 { display:flex; gap:10px; flex-wrap:wrap; align-items:center; margin:0 0 12px; }
.tools2 input { font:14px system-ui, sans-serif; padding:8px 12px; border-radius:10px; border:1px solid var(--line); background:var(--panel2); color:var(--fg); min-width:200px; }
.tools2 input:focus { outline:2px solid color-mix(in srgb, var(--accent) 50%, transparent); border-color:var(--accent); }
.vergleich thead th { font-size:13px; color:var(--fg); cursor:pointer; user-select:none; }
.vergleich thead th:hover { color:var(--accent); }
.vergleich thead th[data-r]::after { content:" ↕"; opacity:.35; } .vergleich thead th.asc::after { content:" ↑"; opacity:1; color:var(--accent); } .vergleich thead th.desc::after { content:" ↓"; opacity:1; color:var(--accent); }
.vergleich tbody th { font-weight:600; font-size:14px; color:var(--fg); text-align:left; border-bottom:1px solid var(--line); padding:9px 10px; white-space:nowrap; }
.vergleich tbody th small { display:block; color:var(--muted); font-weight:400; font-size:11px; }
.vz { min-width:150px; }
.vz b { font-size:15px; } .vz small { display:block; color:var(--muted); font-size:11.5px; }
.vz.best b { color:var(--ok); } .vz.leer { color:var(--muted); font-size:12.5px; }
.bar { display:block; height:5px; border-radius:99px; background:var(--bg2); margin:4px 0 3px; overflow:hidden; }
.bar::after { content:""; display:block; height:100%; width:var(--w); background:var(--pc); border-radius:99px; }
.bar.tt { --pc:var(--c-tt); } .bar.yt { --pc:var(--c-yt); } .bar.ig { --pc:var(--c-ig); } .bar.ac { --pc:var(--accent); }
tr.summe th, tr.summe td { border-top:2px solid var(--fg); border-bottom:none; background:var(--panel2); }

/* Stil-Test */
.stil { display:grid; grid-template-columns:repeat(auto-fit,minmax(300px,1fr)); gap:14px; }
.sbox { border:1px solid var(--line); border-radius:14px; padding:14px 16px; background:var(--panel2); }
.sbox h4 { margin:0 0 10px; display:flex; align-items:center; gap:8px; font-size:15px; }
.sgrid { display:grid; grid-template-columns:auto 1fr 1fr auto; gap:6px 12px; align-items:center; font-size:13.5px; }
.sgrid > div:nth-child(-n+4) { color:var(--muted); font-size:11px; font-weight:700; text-transform:uppercase; letter-spacing:.05em; }
.sgrid .r { text-align:right; font-variant-numeric:tabular-nums; }
.dl { font-weight:700; font-size:12.5px; padding:2px 8px; border-radius:99px; }
.dl.p { color:var(--ok); background:color-mix(in srgb, var(--ok) 14%, transparent); } .dl.n { color:var(--bad); background:color-mix(in srgb, var(--bad) 13%, transparent); } .dl.z { color:var(--muted); background:var(--bg2); }
.hinweis { margin-top:12px; font-size:12.5px; color:var(--muted); border-left:3px solid var(--accent); padding-left:10px; }
.zwei { display:grid; grid-template-columns:repeat(auto-fit,minmax(340px,1fr)); gap:16px; }
.rang { display:grid; grid-template-columns:24px 1fr auto; gap:4px 10px; align-items:center; }
.rang .n { color:var(--muted); font-weight:700; font-size:13px; }
.rang .t b { font-size:14px; } .rang .t small { color:var(--muted); font-size:11.5px; }
.rang .v { font-weight:600; font-variant-numeric:tabular-nums; }
.rang .bar { grid-column:2 / 4; margin:0 0 8px; }

/* Kommentare */
.komm { display:flex; flex-direction:column; gap:10px; }
.k { display:grid; grid-template-columns:auto 1fr; gap:2px 12px; padding:10px 12px; background:var(--panel2); border:1px solid var(--line); border-radius:12px; border-left:4px solid var(--pc); }
.k.tt { --pc:var(--c-tt); } .k.yt { --pc:var(--c-yt); } .k.ig { --pc:var(--c-ig); }
.k.neu { border-style:dashed; border-left-style:solid; } .k a { color:var(--accent); }
.k .m { color:var(--muted); font-size:12px; grid-column:1/-1; } .k .m b { color:var(--fg); } .k p { margin:0; grid-column:1/-1; }

.fuss { color:var(--muted); font-size:12.5px; display:flex; flex-direction:column; gap:10px; }
.fuss .stand { margin-top:2px; }
#erneuern-info { color:var(--muted); font-size:12px; text-align:right; max-width:260px; }

@media (max-width:760px) {
  .top-in { flex-wrap:wrap; gap:8px 10px; padding:8px 14px; } .nav { order:3; flex-basis:100%; }
  main { padding:16px 14px 50px; gap:22px; } .hero h1 { font-size:27px; } .big { font-size:34px; }
  .logo span { display:none; } #erneuern-info { display:none; }
}
@media print { .top { display:none; } body { background:#fff; } }
@keyframes ein { from { opacity:0; transform:translateY(8px); } to { opacity:1; transform:none; } }
section, .hero { animation:ein .45s ease both; }
@media (prefers-reduced-motion: reduce) { section, .hero { animation:none; } html { scroll-behavior:auto; } }
"""

JS = r"""
const VERLAUF = %%VERLAUF%%;
const gh = %%GH%%;
(() => {
  // Farbschema: automatisch / hell / dunkel
  const wurzel = document.documentElement, tbtn = document.getElementById("theme");
  const stufen = ["auto", "hell", "dunkel"], sym = { auto: "◐", hell: "☀", dunkel: "☾" };
  let stufe = localStorage.getItem("uwe-theme") || "auto";
  const setze = () => { if (stufe === "auto") wurzel.removeAttribute("data-theme"); else wurzel.setAttribute("data-theme", stufe === "hell" ? "light" : "dark");
    tbtn.textContent = sym[stufe]; tbtn.title = "Farbschema: " + stufe; };
  setze();
  tbtn.addEventListener("click", () => { stufe = stufen[(stufen.indexOf(stufe) + 1) % 3]; localStorage.setItem("uwe-theme", stufe); setze(); zeichnen(); });
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => zeichnen());

  // Verlauf-Diagramm
  const P = [["TikTok", "--c-tt"], ["YouTube", "--c-yt"], ["Instagram", "--c-ig"]];
  const svg = document.getElementById("vsvg"), tip = document.getElementById("vtip"), note = document.getElementById("vnote");
  const W = 1000, H = 340, L = 64, R = 150, T = 14, B = 34;
  const zahl = n => n == null ? "–" : Math.round(n).toLocaleString("de-DE");
  const datum = d => d.toLocaleString("de-DE", { weekday: "short", day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" });
  const NS = "http://www.w3.org/2000/svg";
  const el = (n, a, txt) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); if (txt != null) e.textContent = txt; svg.appendChild(e); return e; };
  const farbe = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  function schritt(max) { const roh = max / 4, p = 10 ** Math.floor(Math.log10(roh || 1)); return [1, 2, 2.5, 5, 10].map(f => f * p).find(s => s >= roh) || p; }
  let metrik = "aufrufe", bereich = 0;
  function zeichnen() {
    svg.textContent = ""; tip.hidden = true;
    let alle = VERLAUF.map(v => ({ t: new Date(v.t), w: P.map(([p]) => v[p] ? v[p][metrik] : null) }));
    let pkt = alle;
    if (bereich) { const f = alle.filter(p => +p.t >= Date.now() - bereich * 3600e3); if (f.length >= 2) pkt = f; }
    if (!pkt.length) return;
    const t0 = +pkt[0].t, t1 = +pkt[pkt.length - 1].t, span = Math.max(t1 - t0, 3600e3);
    const min = metrik === "aufrufe" && bereich ? Math.min(...pkt.flatMap(p => p.w.filter(x => x != null))) : 0;
    const max = Math.max(1, ...pkt.flatMap(p => p.w.filter(x => x != null)));
    const st = schritt(max - min), top = Math.ceil(max * 1.05 / st) * st || st, bot = Math.floor(min / st) * st;
    const x = t => L + (pkt.length < 2 ? (W - L - R) / 2 : (t - t0) / span * (W - L - R));
    const y = v => T + (1 - (v - bot) / Math.max(top - bot, 1)) * (H - T - B);
    for (let v = bot; v <= top + 1e-9; v += st) {
      el("line", { x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: farbe("--grid"), "stroke-width": 1 });
      el("text", { x: L - 8, y: y(v) + 4, "text-anchor": "end" }, zahl(v));
    }
    const ticks = Math.min(6, pkt.length);
    for (let i = 0; i < ticks; i++) {
      const t = pkt.length < 2 ? t0 : t0 + span * i / Math.max(ticks - 1, 1);
      el("text", { x: x(t), y: H - 10, "text-anchor": ticks < 2 ? "middle" : i === 0 ? "start" : i === ticks - 1 ? "end" : "middle" },
        new Date(t).toLocaleString("de-DE", { day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" }));
    }
    const enden = [];
    P.forEach(([name, cv], i) => {
      const reihe = pkt.filter(p => p.w[i] != null);
      if (!reihe.length) return;
      const c = farbe(cv);
      if (reihe.length > 1) {
        const d = reihe.map((p, k) => (k ? "L" : "M") + x(+p.t) + "," + y(p.w[i])).join("");
        el("path", { d: d + "L" + x(+reihe[reihe.length - 1].t) + "," + y(bot) + "L" + x(+reihe[0].t) + "," + y(bot) + "Z", fill: c, opacity: .08 });
        el("path", { d, fill: "none", stroke: c, "stroke-width": 2.4, "stroke-linejoin": "round", "stroke-linecap": "round" });
      }
      const last = reihe[reihe.length - 1];
      if (reihe.length < 30) reihe.forEach(p => el("circle", { cx: x(+p.t), cy: y(p.w[i]), r: 4, fill: c, stroke: farbe("--panel"), "stroke-width": 2 }));
      enden.push({ name, c, wert: last.w[i], ly: y(last.w[i]), lx: x(+last.t) });
    });
    enden.sort((a, b) => a.ly - b.ly);
    for (let k = 1; k < enden.length; k++) enden[k].ly = Math.max(enden[k].ly, enden[k - 1].ly + 18);
    enden.forEach(e => {
      el("circle", { cx: e.lx + 14, cy: e.ly, r: 4, fill: e.c });
      const w = el("text", { x: e.lx + 24, y: e.ly + 4, class: "wert" }, zahl(e.wert));
      el("text", { x: e.lx + 24 + w.getBBox().width + 6, y: e.ly + 4 }, e.name);
    });
    const linie = el("line", { y1: T, y2: H - B, stroke: farbe("--muted"), "stroke-width": 1, "stroke-dasharray": "3 3", visibility: "hidden" });
    const flaeche = el("rect", { x: L - 20, y: 0, width: W - L - R + 40, height: H, fill: "transparent" });
    const zeigen = ev => {
      const r = svg.getBoundingClientRect(), mx = (ev.clientX - r.left) / r.width * W;
      let best = pkt[0]; for (const p of pkt) if (Math.abs(x(+p.t) - mx) < Math.abs(x(+best.t) - mx)) best = p;
      const bx = x(+best.t); linie.setAttribute("x1", bx); linie.setAttribute("x2", bx); linie.setAttribute("visibility", "visible");
      tip.innerHTML = "<b>" + datum(best.t) + "</b>" + P.map(([n, cv], i) => "<span><span><i style='background:var(" + cv + ")'></i>" + n + "</span><strong>" + zahl(best.w[i]) + "</strong></span>").join("");
      tip.hidden = false;
      const px = bx / W * r.width, links = px > r.width * 0.6;
      tip.style.left = (links ? px - tip.offsetWidth - 12 : px + 12) + "px"; tip.style.top = "10px";
    };
    flaeche.addEventListener("pointermove", zeigen);
    flaeche.addEventListener("pointerleave", () => { tip.hidden = true; linie.setAttribute("visibility", "hidden"); });
    const tage = (t1 - t0) / 864e5;
    note.textContent = pkt.length < 2 ? "Der Verlauf startet gerade: bei jedem Abruf kommt ein Punkt dazu."
      : pkt.length + " Messpunkte, " + datum(pkt[0].t) + " bis " + datum(pkt[pkt.length - 1].t) + (tage < 1 ? " · füllt sich laufend weiter" : "");
  }
  window.zeichnen = zeichnen;
  document.querySelectorAll("#metriken button").forEach(b => b.addEventListener("click", () => {
    document.querySelectorAll("#metriken button").forEach(o => o.setAttribute("aria-selected", o === b)); metrik = b.dataset.m; zeichnen(); }));
  document.querySelectorAll("#bereiche button").forEach(b => b.addEventListener("click", () => {
    document.querySelectorAll("#bereiche button").forEach(o => o.setAttribute("aria-selected", o === b)); bereich = +b.dataset.h; zeichnen(); }));
  zeichnen();

  // Videotabelle: sortieren und filtern
  const tb = document.querySelector("#vtabelle tbody"), zeilen = tb ? [...tb.querySelectorAll("tr[data-t]")] : [];
  const sumRow = tb ? tb.querySelector("tr.summe") : null;
  let sortKey = "datum", sortDir = -1, filterText = "", filterStil = "alle", alleZeigen = false;
  const KURZ_ANZ = 20;
  function tabelle() {
    const f = zeilen.filter(r => (filterStil === "alle" || r.dataset.stil === filterStil) && r.dataset.t.includes(filterText.toLowerCase()));
    f.sort((a, b) => ((+a.dataset[sortKey] || 0) - (+b.dataset[sortKey] || 0)) * sortDir || a.dataset.t.localeCompare(b.dataset.t));
    const kurz = !alleZeigen && !filterText && filterStil === "alle" && f.length > KURZ_ANZ + 4;
    zeilen.forEach(r => r.hidden = true); f.forEach((r, i) => { r.hidden = kurz && i >= KURZ_ANZ; tb.insertBefore(r, sumRow); });
    const z = document.getElementById("vanzahl"); if (z) z.textContent = (kurz ? KURZ_ANZ : f.length) + " von " + zeilen.length + " Videos";
    const mb = document.getElementById("vmehr"); if (mb) { mb.hidden = !kurz && !alleZeigen; mb.textContent = alleZeigen ? "Weniger anzeigen" : "Alle " + zeilen.length + " Videos anzeigen"; if (!kurz && !alleZeigen) mb.hidden = true; }
  }
  document.querySelectorAll("#vtabelle thead th[data-s]").forEach(th => th.addEventListener("click", () => {
    const k = th.dataset.s; sortDir = sortKey === k ? -sortDir : -1; sortKey = k;
    document.querySelectorAll("#vtabelle thead th").forEach(o => o.classList.remove("asc", "desc")); th.classList.add(sortDir > 0 ? "asc" : "desc"); tabelle(); }));
  const mehr = document.getElementById("vmehr"); if (mehr) mehr.addEventListener("click", () => { alleZeigen = !alleZeigen; tabelle(); });
  const fi = document.getElementById("vfilter"); if (fi) fi.addEventListener("input", () => { filterText = fi.value; tabelle(); });
  document.querySelectorAll("#stilfilter button").forEach(b => b.addEventListener("click", () => {
    document.querySelectorAll("#stilfilter button").forEach(o => o.classList.toggle("an", o === b)); filterStil = b.dataset.s; tabelle(); }));
  tabelle();

  // "vor X Min." der Datenstand-Chips live mitlaufen lassen (sonst bleibt der Text vom Bauzeitpunkt stehen)
  const chips = [...document.querySelectorAll(".chip[data-t]")];
  const wieLange = () => chips.forEach(c => {
    const min = (Date.now() - new Date(c.dataset.t)) / 60000;
    const b = c.querySelector("b"), name = b.textContent;
    c.lastChild.textContent = " vor " + (min < 90 ? Math.round(min) + " Min." : min < 2880 ? Math.round(min / 60) + " Std." : Math.round(min / 1440) + " Tagen");
    c.classList.remove("alt", "aus");
    if (c.dataset.f === "1") c.classList.add("aus"); else if (!(min < 150 || (c.dataset.h === "1" && min < 4320))) c.classList.add("alt");
  });
  wieLange(); setInterval(wieLange, 30e3);

  // Selbst neu laden: alle 10 Minuten und beim Zurückkommen zur Seite
  const geladen = Date.now();
  const frisch = () => location.replace(location.pathname + "?t=" + Date.now() + location.hash);
  const vielleichtFrisch = () => { if (document.visibilityState === "visible" && Date.now() - geladen > 10 * 60e3) frisch(); };
  setInterval(vielleichtFrisch, 60e3);
  document.addEventListener("visibilitychange", vielleichtFrisch);
  window.addEventListener("focus", vielleichtFrisch);
  window.addEventListener("pageshow", e => { if (e.persisted) vielleichtFrisch(); });

  // Knopf "Zahlen jetzt erneuern"
  const knopf = document.getElementById("erneuern"), info = document.getElementById("erneuern-info");
  const text0 = knopf.textContent;
  if (knopf.tagName === "BUTTON" && gh) knopf.addEventListener("click", async () => {
    knopf.disabled = true; knopf.textContent = "Wird gestartet …";
    try {
      const r = await fetch("https://api.github.com/repos/" + gh.repo + "/actions/workflows/zahlen.yml/dispatches", {
        method: "POST", headers: { "Authorization": "Bearer " + gh.token, "Accept": "application/vnd.github+json" }, body: JSON.stringify({ ref: "main" }) });
      if (r.status !== 204) throw new Error("GitHub antwortet " + r.status + (r.status === 401 ? " (Schlüssel abgelaufen?)" : ""));
      let rest = 180;
      const tick = () => {
        knopf.textContent = "Läuft … " + Math.floor(rest / 60) + ":" + String(rest % 60).padStart(2, "0");
        info.textContent = "Die neuen Zahlen werden geholt. Die Seite lädt danach von selbst neu.";
        if (rest-- <= 0) frisch(); else setTimeout(tick, 1000);
      };
      tick();
    } catch (e) { knopf.disabled = false; knopf.textContent = text0; info.textContent = "Hat nicht geklappt: " + (e.message || e); }
  });
  else if (knopf.tagName === "BUTTON") knopf.addEventListener("click", async () => {
    knopf.disabled = true; knopf.textContent = "Wird erneuert …"; info.textContent = "Das dauert ein paar Sekunden.";
    try {
      const r = await fetch("/aktualisieren", { method: "POST" }); const t = await r.text();
      if (!r.ok) throw new Error(t); location.reload();
    } catch (e) {
      knopf.disabled = false; knopf.textContent = text0;
      info.textContent = location.protocol === "file:" ? "Geht nur über http://localhost:8080 (nicht als Datei geöffnet)." : "Hat nicht geklappt: " + (e.message || e);
    }
  });
})();
"""

TEMPLATE = r"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark"><meta name="theme-color" content="#c96442">
<title>Uwe löst das – Kanal-Übersicht</title>
<style>%%CSS%%</style></head>
<body>
<header class="top"><div class="top-in">
  <div class="logo"><i>U</i><span>Uwe löst das</span></div>
  <nav class="nav">
    <a href="#ueberblick">Überblick</a><a href="#verlauf">Verlauf</a><a href="#plan">Sendeplan</a><a href="#stil">Stil-Test</a>
    <a href="#top">Bestenliste</a><a href="#videos">Alle Videos</a><a href="#kommentare">Kommentare</a>
  </nav>
  <div class="tools"><a class="fahrplan" href="http://uwe/" target="_blank" rel="noopener" title="Bewertungsseite am PC, am Handy mit Tailscale">Fahrplan ↗</a><button id="theme" class="icon-btn" type="button" title="Farbschema">◐</button>%%KNOPF%%</div>
</div></header>
<main>
  <div class="hero" id="ueberblick">
    <div><h1>Kanal-Übersicht <span>·</span> Uwe löst das</h1>
      <div class="stand" style="margin-top:10px">%%QUELLEN%%</div></div>
    <div id="erneuern-info">%%KNOPFINFO%%</div>
  </div>
  <section class="kpis">%%KPIS%%</section>
  <section class="cards">%%KARTEN%%</section>
  <section><div class="insights">%%INSIGHTS%%</div></section>
  <section class="panel" id="verlauf">
    <div class="vkopf"><div class="shead" style="margin:0"><h2>Verlauf</h2></div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <div class="seg" id="bereiche"><button data-h="24" aria-selected="false">24 Std.</button><button data-h="72" aria-selected="false">3 Tage</button><button data-h="0" aria-selected="true">Alles</button></div>
        <div class="seg" id="metriken"><button data-m="aufrufe" aria-selected="true">Aufrufe</button><button data-m="follower" aria-selected="false">Abonnenten &amp; Follower</button><button data-m="kommentare" aria-selected="false">Kommentare</button></div>
      </div></div>
    <div class="legende"><span><i style="background:var(--c-tt)"></i>TikTok</span><span><i style="background:var(--c-yt)"></i>YouTube</span><span><i style="background:var(--c-ig)"></i>Instagram</span></div>
    <div class="vbox"><svg id="vsvg" viewBox="0 0 1000 340" role="img" aria-label="Verlauf"></svg><div id="vtip" hidden></div></div>
    <p class="note" id="vnote" style="margin:6px 0 0"></p>
  </section>
  <section id="plan"><div class="shead"><h2>Sendeplan</h2><p>Was in den nächsten Tagen online geht · Gruppen-Folgen sind mit Balken markiert</p></div>
    <div class="plan">%%PLAN%%</div></section>
  <section id="stil"><div class="shead"><h2>Stil-Test: Gruppe, Solo und Erzähler</h2><p>Gruppe = mehrere Figuren, Solo = Uwe redet selbst allein, Erzähler = eine Stimme erzählt · nur Videos ab dem 14.12., die schon online sind</p></div>
    <div class="panel"><div class="stil">%%STIL%%</div>
    <p class="hinweis">%%STILHINWEIS%%</p></div></section>
  <section id="top"><div class="shead"><h2>Bestenliste</h2><p>Aufrufe auf allen drei Plattformen zusammen</p></div>
    <div class="zwei"><div class="panel"><h3 style="margin:0 0 12px;font-size:15px">Die 8 stärksten Videos</h3><div class="rang">%%TOP%%</div></div>
    <div class="panel"><h3 style="margin:0 0 12px;font-size:15px">Morgens oder abends?</h3>%%SLOTS%%</div></div></section>
  <section id="videos"><div class="shead"><h2>Alle Videos im Vergleich</h2><p id="vanzahl"></p></div>
    <div class="panel"><div class="tools2"><input id="vfilter" type="search" placeholder="Video suchen …" aria-label="Video suchen">
      <div class="seg" id="stilfilter"><button class="an" data-s="alle">Alle</button><button data-s="gruppe">Gruppe</button><button data-s="solo">Solo</button><button data-s="erzaehler">Erzähler</button></div>
      <span class="note">Spaltenköpfe anklicken zum Sortieren. Grün = hier lief das Video am besten. Der Balken zeigt den Anteil am stärksten Video der Plattform.</span></div>
    <div class="wrap"><table class="vergleich" id="vtabelle"><thead><tr>
      <th data-s="t0">Video</th><th data-s="datum">Online</th><th data-s="gesamt" class="num">Gesamt</th><th data-s="tt">TikTok</th><th data-s="yt">YouTube</th><th data-s="ig">Instagram</th></tr></thead>
    <tbody>%%VIDEOS%%</tbody></table></div>
    <p style="text-align:center;margin:12px 0 0"><button id="vmehr" class="mehr" type="button" hidden>Alle Videos anzeigen</button></p></div></section>
  <section><div class="shead"><h2>Zuletzt veröffentlicht</h2><p>Die 12 neuesten Veröffentlichungen</p></div>
    <div class="panel"><div class="wrap"><table><thead><tr><th>Veröffentlicht</th><th>Plattform</th><th>Video</th><th class="num">Aufrufe</th><th class="num">Likes</th><th class="num">Komm.</th><th class="num">Ø geschaut</th></tr></thead>
    <tbody>%%ZULETZT%%</tbody></table></div></div></section>
  <section id="kommentare"><div class="shead"><h2>Neueste Kommentare von Zuschauern</h2><p>Die 10 neuesten, ohne eigene Kommentare. YouTube und Instagram kommen automatisch. TikTok meldet nur, dass es neue gibt, den Text liest Claude ab.</p></div>
    <div class="komm">%%KOMMENTARE%%</div></section>
  <div class="fuss"><div>Seite gebaut: %%GEBAUT%% · Alle Zahlen kommen automatisch über die offiziellen Schnittstellen. Die Seite lädt sich alle 10 Minuten neu.</div>
    <div>%%STAND%%</div></div>
</main>
<script>%%JS%%</script>
</body></html>
"""
