/* Génère le slide PPTX "Synthèse Performance Produit" à partir des données
   à jour embarquées dans "Dashboard KPI Hartô.html".
   Usage : node generer_slide.js [chemin du .html] [chemin de sortie .pptx]
   Prérequis : npm install pptxgenjs                                          */
const fs = require("fs"), path = require("path");
const pptxgen = require("pptxgenjs");

// ---- localiser le dashboard HTML ----
const cands = [process.argv[2],
  path.join(__dirname, "..", "Dashboard KPI Hartô.html"),
  path.join(__dirname, "Dashboard KPI Hartô.html"),
  "Dashboard KPI Hartô.html"].filter(Boolean);
const htmlPath = cands.find(p => { try { return fs.existsSync(p); } catch { return false; } });
if (!htmlPath) { console.error("Dashboard HTML introuvable."); process.exit(1); }
const out = process.argv[3] || path.join(path.dirname(htmlPath), "Synthese KPI Produit Harto.pptx");

// ---- extraire DB ----
const html = fs.readFileSync(htmlPath, "utf8");
const DB = JSON.parse(html.match(/const DB=(\{.*?\});\nChart\.register/s)[1]);

// ---- calculs (mêmes formules que le dashboard, période YTD) ----
const Q = ["TopBest", "Best", "Repeat+", "Repeat-", "New", "Non reconduit"];
const r = DB.ranges.ytd, inP = m => m >= r[0] && m <= r[1];
const fl = DB.claims.filter(o => inP(o.m)), fc = DB.ca.filter(o => inP(o.m)), fa = DB.appro;
const claim = u => { const d = fl.filter(o => o.u === u).reduce((s, o) => s + o.df, 0);
  const v = fc.filter(o => o.u === u).reduce((s, o) => s + o.qt, 0); return v ? d / v * 100 : null; };
const tSUN = claim("SUNDEK"), tMBN = claim("MBN");
const vm = {}; fa.forEach(o => vm[o.q] = (vm[o.q] || 0) + o.vd);
const valoDispo = fa.reduce((s, o) => s + o.vd, 0);
const rof = qs => { const b = fa.filter(o => qs.includes(o.q)); const x = b.filter(o => o.dp <= 0).length;
  return { t: b.length ? x / b.length * 100 : 0, n: x, b: b.length }; };
const rTB = rof(["TopBest"]), rTBR = rof(["TopBest", "Best", "Repeat+"]);

// ---- formatage FR ----
const pc = (v, d = 2) => v == null ? "–" : v.toFixed(d).replace(".", ",") + " %";
const ke = v => (v / 1000).toFixed(1).replace(".", ",") + " k€";
const moisLbl = DB.maxm;

// ---- couleurs ----
const INK="1d1c1a",MUTED="7a756d",GREEN="4a8a5c",RED="c0453b",ACC="c4633b",BLUE="3b6ec4",LINE="e6e2db",CARD="f4f2ee";
const okC = b => b ? GREEN : RED;

const p = new pptxgen(); p.layout = "LAYOUT_WIDE"; p.author = "Hartô"; p.title = "Synthèse Performance Produit";
const s = p.addSlide(); s.background = { color: "FFFFFF" };
const sh = () => ({ type: "outer", color: "000000", blur: 7, offset: 2, angle: 135, opacity: 0.10 });

s.addText("Synthèse — Performance Produit", { x: 0.6, y: 0.45, w: 12.1, h: 0.6, fontFace: "Montserrat", fontSize: 32, bold: true, color: INK, margin: 0 });
s.addText("Hartô · YTD 2026 — données arrêtées à " + moisLbl, { x: 0.62, y: 1.08, w: 12, h: 0.35, fontFace: "Montserrat", fontSize: 13.5, color: MUTED, margin: 0 });

const cy = 1.75, ch = 5.0, cw = 3.74, gap = 0.45, x0 = 0.6;
const X = [x0, x0 + cw + gap, x0 + 2 * (cw + gap)];
const titles = ["Taux de claim", "Valo de stock dispo", "Taux de rupture"], dots = [BLUE, ACC, RED];
X.forEach((x, i) => {
  s.addShape(p.shapes.ROUNDED_RECTANGLE, { x, y: cy, w: cw, h: ch, fill: { color: CARD }, line: { color: LINE, width: 1 }, rectRadius: 0.09, shadow: sh() });
  s.addShape(p.shapes.OVAL, { x: x + 0.3, y: cy + 0.32, w: 0.17, h: 0.17, fill: { color: dots[i] } });
  s.addText(titles[i], { x: x + 0.55, y: cy + 0.22, w: cw - 0.8, h: 0.4, fontFace: "Montserrat", fontSize: 17, bold: true, color: INK, margin: 0, valign: "middle" });
});

function block(x, topY, label, big, bigColor, subRuns) {
  const ix = x + 0.3, iw = cw - 0.6;
  s.addText(label, { x: ix, y: topY, w: iw, h: 0.28, fontFace: "Montserrat", fontSize: 11, bold: true, color: MUTED, charSpacing: 2, margin: 0 });
  s.addText(big, { x: ix, y: topY + 0.28, w: iw, h: 0.7, fontFace: "Montserrat", fontSize: 34, bold: true, color: bigColor, margin: 0 });
  s.addText(subRuns, { x: ix, y: topY + 1.02, w: iw, h: 0.55, fontFace: "Montserrat", fontSize: 11.5, margin: 0, lineSpacingMultiple: 1.05 });
}
const okMark = b => ({ text: b ? "✓ atteint" : "✗ écart", options: { color: okC(b), bold: true } });

// Card 1 — claim
const sunOK = tSUN != null && tSUN < 3, mbnOK = tMBN != null && tMBN < 7;
block(X[0], cy + 1.05, "SUNDEK", pc(tSUN), okC(sunOK), [{ text: "objectif < 3 %", options: { breakLine: true, color: MUTED } }, okMark(sunOK)]);
s.addShape(p.shapes.LINE, { x: X[0] + 0.3, y: cy + 2.75, w: cw - 0.6, h: 0, line: { color: LINE, width: 1 } });
block(X[0], cy + 2.95, "MBN", pc(tMBN), okC(mbnOK), [{ text: "objectif < 7 %", options: { breakLine: true, color: MUTED } }, okMark(mbnOK)]);

// Card 2 — valo (fourchette OK 100-120 k€)
const vk = valoDispo / 1000, valoOK = vk >= 100 && vk <= 120;
const valoMsg = valoOK ? "✓ dans la fourchette" : (vk < 100 ? "✗ sous la fourchette" : "✗ au-dessus");
const ix = X[1] + 0.3, iw = cw - 0.6;
s.addText("STOCK DISPONIBLE", { x: ix, y: cy + 1.05, w: iw, h: 0.28, fontFace: "Montserrat", fontSize: 11, bold: true, color: MUTED, charSpacing: 2, margin: 0 });
s.addText(ke(valoDispo), { x: ix, y: cy + 1.3, w: iw, h: 0.85, fontFace: "Montserrat", fontSize: 42, bold: true, color: INK, margin: 0 });
s.addText([{ text: "objectif 100-120 k€  ", options: { color: MUTED } }, { text: valoMsg, options: { color: okC(valoOK), bold: true } }], { x: ix, y: cy + 2.2, w: iw, h: 0.35, fontFace: "Montserrat", fontSize: 11.5, margin: 0 });
s.addShape(p.shapes.LINE, { x: ix, y: cy + 2.78, w: iw, h: 0, line: { color: LINE, width: 1 } });
s.addText("DONT STOCK QUALITÉ", { x: ix, y: cy + 2.95, w: iw, h: 0.28, fontFace: "Montserrat", fontSize: 10.5, bold: true, color: MUTED, charSpacing: 2, margin: 0 });
[["TopBest", vm["TopBest"] || 0], ["Best", vm["Best"] || 0], ["Repeat+", vm["Repeat+"] || 0]].forEach((row, j) => {
  const yy = cy + 3.3 + j * 0.46;
  s.addText(row[0], { x: ix, y: yy, w: iw * 0.55, h: 0.4, fontFace: "Montserrat", fontSize: 14, color: INK, margin: 0, valign: "middle" });
  s.addText(ke(row[1]), { x: ix + iw * 0.45, y: yy, w: iw * 0.55, h: 0.4, fontFace: "Montserrat", fontSize: 15, bold: true, color: GREEN, align: "right", margin: 0, valign: "middle" });
});

// Card 3 — rupture
const tbOK = rTB.t === 0, tbrOK = rTBR.t < 10;
block(X[2], cy + 1.05, "TOPBEST", pc(rTB.t, 1), okC(tbOK), [{ text: rTB.n + " / " + rTB.b + " SKU en rupture", options: { breakLine: true, color: MUTED } }, { text: "objectif 0 %  ", options: { color: MUTED } }, okMark(tbOK)]);
s.addShape(p.shapes.LINE, { x: X[2] + 0.3, y: cy + 2.75, w: cw - 0.6, h: 0, line: { color: LINE, width: 1 } });
block(X[2], cy + 2.95, "TOP+BEST+REPEAT+", pc(rTBR.t, 1), okC(tbrOK), [{ text: rTBR.n + " / " + rTBR.b + " SKU en rupture", options: { breakLine: true, color: MUTED } }, { text: "objectif < 10 %  ", options: { color: MUTED } }, okMark(tbrOK)]);

s.addText("Source : Dashboard KPI Produit Hartô — Fichier d'appro · Fichier CA · Master ADV", { x: 0.6, y: 7.0, w: 12.1, h: 0.3, fontFace: "Montserrat", fontSize: 9.5, italic: true, color: MUTED, margin: 0 });

p.writeFile({ fileName: out }).then(f => console.log("OK ->", out));
