# -*- coding: utf-8 -*-
"""Génère un dashboard HTML autonome (vraies données embarquées, filtres en JS).

Usage : déposer les 3 fichiers dans ./data puis  python generer_dashboard.py
Sortie : "Dashboard KPI Hartô.html" (à ouvrir d'un double-clic).
"""
import os
import json
import pandas as pd
import data as D

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")


def _find(keyword):
    for folder in (DATA_DIR, HERE, os.path.dirname(HERE)):
        p = D.find_file(folder, keyword)
        if p:
            return p
    return None


def build_payload():
    ap_p = _find("appro")
    ca_p = _find("CA")
    cl_p = _find("ADV")
    if not all([ap_p, ca_p, cl_p]):
        raise SystemExit("Fichiers manquants dans ./data (appro / CA / ADV).")
    appro = D.load_appro(ap_p)
    ca = D.load_ca(ca_p)
    claims = D.load_claims(cl_p)
    listing_map = D.load_listing(ap_p)  # usine autoritaire = Listing article
    ca, claims = D.enrich(ca, claims, appro, listing_map=listing_map)
    ventes = D.load_ventes(ap_p)
    D.attach_meta(ventes, appro, listing_map)

    sku_usine = listing_map
    qmap = appro.set_index("sku")["qualif"]
    qmap = qmap[~qmap.index.duplicated()].to_dict()

    APPRO = [{
        "s": r.sku, "d": (str(r.designation)[:40] if pd.notna(r.designation) else ""),
        "u": r.usine_key, "g": r.gamme, "q": r.qualif,
        "v": 1 if r.vendable else 0,
        "m": round(float(r.moy_ventes), 2), "dp": round(float(r.stock_dispo), 1),
        "ph": round(float(r.stock_phys), 1), "c": round(float(r.couv_sem), 1),
        "vl": round(float(r.valo), 1), "vd": round(float(r.valo_dispo), 1),
        "vc": round(float(r.valo_cmd), 1), "sc": round(float(r.stock_cmd), 1),
    } for r in appro.itertuples()]

    cagg = ca.groupby(["mois", "sku", "gamme"], dropna=False).agg(
        qte=("qte", "sum"), ca=("ca", "sum")).reset_index()
    CA = [{
        "m": r.mois, "s": r.sku, "g": r.gamme,
        "u": sku_usine.get(r.sku), "qt": round(float(r.qte), 1),
        "ca": round(float(r.ca)),
    } for r in cagg.itertuples() if r.qte or r.ca]

    vagg = ventes.groupby(["mois", "sku", "gamme"], dropna=False).agg(
        qte=("qte", "sum"), ca=("ca", "sum")).reset_index()
    VENTES = [{
        "m": r.mois, "s": r.sku, "g": r.gamme,
        "u": sku_usine.get(r.sku), "q": qmap.get(r.sku, "Non classé"),
        "qt": round(float(r.qte), 1), "ca": round(float(r.ca)),
    } for r in vagg.itertuples() if r.qte or r.ca]

    CLAIMS = [{
        "m": r.mois, "s": r.sku, "u": r.usine_key, "g": r.gamme, "q": r.qualif,
        "df": round(float(r.defec), 1), "ct": round(float(r.cout)),
        "a": (str(r.action) if pd.notna(r.action) else None),
        "cat": (str(r.categorie) if pd.notna(r.categorie) else None),
    } for r in claims.itertuples()]

    maxm = max(c["m"] for c in CA)
    months = sorted({c["m"] for c in CA} | {c["m"] for c in VENTES})
    import datetime as dt
    y, m = int(maxm[:4]), int(maxm[5:])
    r12_start = f"{y-1 if m < 12 else y}-{(m % 12) + 1:02d}"
    ranges = {
        "mois": [maxm, maxm],
        "ytd": [f"{y}-01", maxm],
        "r12": [r12_start, maxm],
        "2025": ["2025-01", "2025-12"],
        "tout": [months[0], maxm],
    }
    opt = D.options(appro)
    return {
        "appro": APPRO, "ca": CA, "ventes": VENTES, "claims": CLAIMS,
        "ranges": ranges, "maxm": maxm,
        "gammes": opt["gammes"], "usines": opt["usines"], "qualifs": opt["qualifs"],
        "obj": D.OBJ,
    }


def main():
    payload = build_payload()
    js = "const DB=" + json.dumps(payload, ensure_ascii=False) + ";"
    html = TEMPLATE.replace("/*__DATA__*/", js)
    out = os.path.join(HERE, "Dashboard KPI Hartô.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print("OK ->", out, f"({len(html)//1024} Ko)")


TEMPLATE = r"""<!DOCTYPE html><html lang="fr"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Dashboard KPI Produit Hartô</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/chartjs-plugin-datalabels/2.2.0/chartjs-plugin-datalabels.min.js"></script>
<style>
@import url('https://fonts.googleapis.com/css2?family=Montserrat:wght@400;500;600;700&display=swap');
:root{--bg:#f4f2ee;--panel:#fff;--ink:#1d1c1a;--muted:#7a756d;--line:#e6e2db;--accent:#c4633b;--accent2:#3b6ec4;--good:#4a8a5c;--warn:#d99a2b;--bad:#c0453b}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:"Montserrat","Segoe UI",Helvetica,Arial,sans-serif;background:var(--bg);color:var(--ink);font-size:14px}
header{padding:16px 26px;background:var(--ink);color:#fff;display:flex;align-items:baseline;gap:16px}
header h1{font-size:18px;font-weight:600}header .sub{color:#b8b2a8;font-size:12.5px}
.filters{background:var(--panel);border-bottom:1px solid var(--line);padding:12px 26px;display:flex;flex-wrap:wrap;gap:16px;align-items:center;position:sticky;top:0;z-index:5}
.fgroup{display:flex;align-items:center;gap:7px;flex-wrap:wrap}
.flabel{font-size:11px;text-transform:uppercase;letter-spacing:.5px;color:var(--muted);font-weight:600}
select{padding:5px 8px;border:1px solid var(--line);border-radius:6px;background:#fff;font-size:13px}
.chip{padding:4px 11px;border:1px solid var(--line);border-radius:20px;background:#fff;cursor:pointer;font-size:12.5px;color:var(--muted);user-select:none}
.chip.active{background:var(--ink);color:#fff;border-color:var(--ink)}
.reset{margin-left:auto;font-size:12px;color:var(--accent);cursor:pointer;text-decoration:underline}
nav{display:flex;gap:2px;padding:0 26px;background:var(--panel);border-bottom:1px solid var(--line)}
.tab{padding:12px 18px;cursor:pointer;font-weight:500;color:var(--muted);border-bottom:2px solid transparent;font-size:13.5px}
.tab.active{color:var(--ink);border-bottom-color:var(--accent)}
main{padding:22px 26px;max-width:1450px;margin:0 auto}
.view{display:none}.view.active{display:block}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(195px,1fr));gap:14px;margin-bottom:20px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:14px 16px}
.card.hero{border-left:4px solid var(--accent)}
.card .k{font-size:11px;text-transform:uppercase;letter-spacing:.5px;color:var(--muted);font-weight:600;margin-bottom:8px}
.card .v{font-size:25px;font-weight:700;line-height:1}
.card .obj{font-size:11.5px;margin-top:7px;color:var(--muted)}.card .obj b{color:var(--ink)}
.card .st{font-size:12px;margin-top:4px;font-weight:600}.ok{color:var(--good)}.ko{color:var(--bad)}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:16px}
.grid3{display:grid;grid-template-columns:2fr 1fr;gap:16px;margin-bottom:16px}
@media(max-width:900px){.grid2,.grid3{grid-template-columns:1fr}}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:16px;margin-bottom:16px}
.panel h3{font-size:13px;font-weight:600;margin-bottom:4px}.panel .hint{font-size:11.5px;color:var(--muted);margin-bottom:12px}
.legend3{display:flex;gap:14px;font-size:11.5px;color:var(--muted);margin-bottom:10px;flex-wrap:wrap}
.legend3 span{display:inline-flex;align-items:center;gap:5px}.dot{width:10px;height:10px;border-radius:2px;display:inline-block}
.chartbox{position:relative;height:280px}.chartbox.sm{height:240px}
table{width:100%;border-collapse:collapse;font-size:12.5px}
th,td{text-align:left;padding:7px 9px;border-bottom:1px solid var(--line)}
th{color:var(--muted);text-transform:uppercase;font-size:10.5px;letter-spacing:.5px}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
.pill{padding:2px 8px;border-radius:12px;font-size:11px;font-weight:600}
.p-green{background:#e3f0e6;color:var(--good)}.p-amber{background:#f8efd9;color:#9c6f12}.p-red{background:#f7e0de;color:var(--bad)}.p-blue{background:#e0e8f7;color:var(--accent2)}
footer{padding:18px 26px;color:var(--muted);font-size:11.5px;text-align:center}
</style></head><body>
<header><h1>Dashboard KPI — Performance Produit</h1><span class="sub">Hartô · Stock · Ventes · Qualité · <span id="dateMaj"></span></span></header>
<div class="filters">
  <div class="fgroup"><span class="flabel">Période</span>
    <select id="fPeriode">
      <option value="ytd">2026 (YTD)</option>
      <option value="mois">Mois en cours</option>
      <option value="r12">12 derniers mois</option>
      <option value="2025">Année 2025</option>
      <option value="tout">Tout l'historique</option>
      <option value="custom">Plage de mois (du…au)…</option>
      <option value="multi">Plusieurs mois (au choix)…</option>
    </select>
    <span id="customRange" style="display:none;gap:6px;align-items:center">
      <span class="flabel">Du</span><select id="fDu"></select>
      <span class="flabel">Au</span><select id="fAu"></select>
    </span>
    <span id="multiRange" style="display:none;gap:5px;align-items:center;flex-wrap:wrap"></span></div>
  <div class="fgroup"><span class="flabel">Gamme</span><span id="fGamme"></span></div>
  <div class="fgroup"><span class="flabel">Usine</span><span id="fUsine"></span></div>
  <div class="fgroup"><span class="flabel">Qualif</span><span id="fQualif"></span></div>
  <span class="reset" id="reset">Réinitialiser</span>
</div>
<nav>
  <div class="tab active" data-tab="synth">Synthèse</div>
  <div class="tab" data-tab="ventes">Ventes</div>
  <div class="tab" data-tab="stock">Stock</div>
  <div class="tab" data-tab="qualite">Qualité</div>
</nav>
<main>
  <section class="view active" id="synth">
    <div class="cards" id="synthCards"></div>
    <div class="panel"><h3>Couverture de stock par cycle de vie (mois)</h3><div class="hint">stock dispo ÷ vente moyenne mensuelle (8 derniers mois)</div>
        <div class="legend3"><span><i class="dot" style="background:#4a8a5c"></i> dans la cible</span><span><i class="dot" style="background:#c0453b"></i> sous-couvert (&lt; cible)</span><span><i class="dot" style="background:#d99a2b"></i> sur-stock (&gt; cible)</span></div>
        <div class="chartbox"><canvas id="cValoQ"></canvas></div></div>
  </section>
  <section class="view" id="ventes">
    <div class="cards" id="ventesCards"></div>
    <div class="panel"><h3>Commandes HT mensuelles</h3><div class="hint">Total H.T. commandé · onglet Ventes (commandes)</div><div class="chartbox"><canvas id="cCAm"></canvas></div></div>
    <div class="grid2">
      <div class="panel"><h3>Commandes par gamme</h3><div class="hint">part des commandes (Total H.T.)</div><div class="chartbox"><canvas id="cCAg"></canvas></div></div>
      <div class="panel"><h3>Commandes par qualif (cycle de vie)</h3><div class="hint">part des commandes (Total H.T.)</div><div class="chartbox"><canvas id="cCAq"></canvas></div></div>
    </div>
    <div class="grid2">
      <div class="panel"><h3>Stock commandé (quantité) par qualif</h3><div class="hint">quantité en commande fournisseur · stock à venir</div><div class="chartbox"><canvas id="cCmdQ"></canvas></div></div>
      <div class="panel"><h3>Concordance achat ↔ ventes par qualif</h3><div class="hint">le stock acheté permettra-t-il de réaliser les ventes ?</div><div id="concord"></div></div>
    </div>
    <div class="panel"><h3>Top / Flop produits</h3><div class="hint">sur la période et les filtres actifs</div><div id="topFlop"></div></div>
  </section>
  <section class="view" id="stock">
    <div class="cards" id="stockCards"></div>
    <div class="grid2">
      <div class="panel"><h3>Valo stock dispo par cycle de vie</h3><div class="hint">valeur k€ + part dans la barre</div><div class="chartbox"><canvas id="cStValo"></canvas></div></div>
      <div class="panel"><h3>Couverture par cycle de vie (semaines)</h3><div class="hint" id="couvHint"></div><div class="chartbox"><canvas id="cStCouv"></canvas></div></div>
    </div>
    <div class="panel"><h3>Taux de rupture par cycle de vie</h3><div class="hint">nb de réfs en rupture sur chaque barre · cible 0 % sur TopBest/Best</div><div class="chartbox"><canvas id="cStRup"></canvas></div></div>
    <div class="panel"><h3>Couverture & risque par SKU</h3><div class="hint">réfs vendables, triées par criticité</div><div id="riskTable"></div></div>
  </section>
  <section class="view" id="qualite">
    <div class="cards" id="qualCards"></div>
    <div class="panel"><h3>Évolution du taux de claim — 8 mois (par usine)</h3><div class="hint">% mensuel · survol = nb de claims · clique pour afficher/masquer une usine</div><div id="fTrendU" style="display:flex;gap:5px;flex-wrap:wrap;margin-bottom:8px"></div><div class="chartbox"><canvas id="cQTrend"></canvas></div></div>
    <div class="panel"><h3>Analyse MBN</h3>
      <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:14px">
        <div><div class="hint">Claims par gamme (qté déf.)</div><div class="chartbox sm"><canvas id="cMBNg"></canvas></div></div>
        <div><div class="hint">Coût de non-qualité par gamme</div><div class="chartbox sm"><canvas id="cMBNc"></canvas></div></div>
        <div><div class="hint" style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">Type de claim · <select id="fGammeMBN"></select></div><div class="chartbox sm"><canvas id="cMBNt"></canvas></div></div>
      </div>
    </div>
    <div class="panel"><h3>Analyse Sundek</h3>
      <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:14px">
        <div><div class="hint">Claims par gamme (qté déf.)</div><div class="chartbox sm"><canvas id="cSUNg"></canvas></div></div>
        <div><div class="hint">Coût de non-qualité par gamme</div><div class="chartbox sm"><canvas id="cSUNc"></canvas></div></div>
        <div><div class="hint" style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">Type de claim · <select id="fGammeSUN"></select></div><div class="chartbox sm"><canvas id="cSUNt"></canvas></div></div>
      </div>
    </div>
    <div class="panel"><h3>Top 10 des pires taux de claim</h3><div class="hint">taux = qté déf. ÷ qté vendue · tout l'historique · réfs ≥ 5 ventes</div><div id="topRate"></div></div>
  </section>
</main>
<footer>Dashboard généré à partir de : Fichier d'appro · Nouveau fichier CA Hartô · Master fichier ADV — données réelles embarquées</footer>
<script>
/*__DATA__*/
Chart.register(ChartDataLabels);
const Q=["TopBest","Best","Repeat+","Repeat-","New","Non reconduit"];
const ACTIVE_U=["DOMINARI","LUZEVA","MBN","SUNDEK","TIENHUNG"];
const GC={TopBest:"#4a8a5c",Best:"#4a8a5c","Repeat+":"#4a8a5c","Repeat-":"#d99a2b","New":"#d99a2b","Non reconduit":"#c0453b","Non classé":"#b9b3a8"};
const PAL=["#c4633b","#3b6ec4","#4a8a5c","#d99a2b","#7a756d","#9c5fb5","#5aa1a1","#b5773b"];
const RED="#c0453b",GREEN="#4a8a5c",AMBER="#d99a2b",BLUE="#3b6ec4",INK="#1d1c1a";
Chart.defaults.font.family="Montserrat,Segoe UI,Helvetica,Arial,sans-serif";Chart.defaults.font.size=11.5;Chart.defaults.color="#7a756d";
Chart.defaults.plugins.datalabels.display=false;
const MONTHS=[...new Set(DB.ca.map(o=>o.m))].sort();
const state={periode:"ytd",du:MONTHS[0],au:MONTHS[MONTHS.length-1],months:new Set(),gammes:new Set(),usines:new Set(),qualifs:new Set(),gMBN:"__ALL__",gSUN:"__ALL__",trendU:new Set(["MBN","SUNDEK"])};
const charts={};
const DESC={};DB.appro.forEach(o=>{DESC[o.s]=o.d;});
document.getElementById("dateMaj").textContent="données au "+DB.maxm;
// peupler les sélecteurs de mois Du / Au
(function(){
  const du=document.getElementById("fDu"),au=document.getElementById("fAu");
  MONTHS.forEach(m=>{du.appendChild(new Option(m,m));au.appendChild(new Option(m,m));});
  du.value=state.du;au.value=state.au;
  du.onchange=e=>{state.du=e.target.value;if(state.au<state.du)state.au=state.du,au.value=state.au;render();};
  au.onchange=e=>{state.au=e.target.value;if(state.au<state.du)state.du=state.au,du.value=state.du;render();};
  const mr=document.getElementById("multiRange");
  MONTHS.forEach(m=>{const c=document.createElement("span");c.className="chip";c.textContent=m;
    c.onclick=()=>{if(state.months.has(m)){state.months.delete(m);c.classList.remove("active");}else{state.months.add(m);c.classList.add("active");}render();};
    mr.appendChild(c);});
})();

// ---- filtres UI
function chips(host,values,key){
  const h=document.getElementById(host);
  const all=document.createElement("span");all.className="chip active";all.textContent="Toutes";
  all.onclick=()=>{state[key].clear();[...h.children].forEach(c=>c.classList.remove("active"));all.classList.add("active");render();};
  h.appendChild(all);
  values.forEach(v=>{const c=document.createElement("span");c.className="chip";c.textContent=v;
    c.onclick=()=>{all.classList.remove("active");if(state[key].has(v)){state[key].delete(v);c.classList.remove("active");}else{state[key].add(v);c.classList.add("active");}
      if(state[key].size===0){all.classList.add("active");}render();};
    h.appendChild(c);});
}
chips("fGamme",DB.gammes,"gammes");chips("fUsine",DB.usines.filter(u=>ACTIVE_U.includes(u)),"usines");chips("fQualif",DB.qualifs,"qualifs");
document.getElementById("fPeriode").onchange=e=>{state.periode=e.target.value;
  document.getElementById("customRange").style.display=state.periode==="custom"?"inline-flex":"none";
  document.getElementById("multiRange").style.display=state.periode==="multi"?"inline-flex":"none";render();};
document.getElementById("reset").onclick=()=>{state.periode="ytd";document.getElementById("fPeriode").value="ytd";
  document.getElementById("customRange").style.display="none";document.getElementById("multiRange").style.display="none";
  state.months.clear();state.gammes.clear();state.usines.clear();state.qualifs.clear();
  document.querySelectorAll(".filters .chip").forEach(c=>c.classList.toggle("active",c.textContent==="Toutes"));render();};
document.querySelectorAll(".tab").forEach(t=>t.onclick=()=>{
  document.querySelectorAll(".tab").forEach(x=>x.classList.remove("active"));
  document.querySelectorAll(".view").forEach(x=>x.classList.remove("active"));
  t.classList.add("active");document.getElementById(t.dataset.tab).classList.add("active");render();});

// ---- filtres data
function inP(m){
  if(state.periode==="multi")return state.months.size?state.months.has(m):true;
  if(state.periode==="custom")return m>=state.du&&m<=state.au;
  const r=DB.ranges[state.periode];return m>=r[0]&&m<=r[1];}
function okGUQ(o,useU,useQ){
  if(state.gammes.size&&!state.gammes.has(o.g))return false;
  if(useU&&state.usines.size&&!state.usines.has(o.u))return false;
  if(useQ&&state.qualifs.size&&!state.qualifs.has(o.q))return false;
  return true;
}
const fStock=()=>DB.appro.filter(o=>okGUQ(o,true,true));
const fCA=()=>DB.ca.filter(o=>inP(o.m)&&okGUQ(o,true,true));
const fClaims=()=>DB.claims.filter(o=>inP(o.m)&&okGUQ(o,true,true));
const fVentes=()=>DB.ventes.filter(o=>inP(o.m)&&okGUQ(o,true,true));

// ---- helpers
const sum=(a,k)=>a.reduce((s,o)=>s+(o[k]||0),0);
const eurK=v=>(v/1000).toLocaleString("fr-FR",{maximumFractionDigits:0})+" k€";
const eur=v=>v.toLocaleString("fr-FR",{maximumFractionDigits:0})+" €";
const pct=v=>v.toLocaleString("fr-FR",{maximumFractionDigits:1})+" %";
function groupSum(a,key,val){const m={};a.forEach(o=>{const k=o[key];m[k]=(m[k]||0)+(o[val]||0);});return m;}
function destroy(id){if(charts[id]){charts[id].destroy();delete charts[id];}}
function mk(id,cfg){destroy(id);const el=document.getElementById(id);if(el)charts[id]=new Chart(el,cfg);}
function card(k,v,obj,st){return `<div class="card${obj!==undefined?" hero":""}"><div class="k">${k}</div><div class="v">${v}</div>`+(obj?`<div class="obj">${obj}</div>`:"")+(st?`<div class="st ${st[1]}">${st[0]}</div>`:"")+`</div>`;}

// ---- KPI stock
function valoByQ(rows){const g=groupSum(rows,"q","vd");const arr=Q.map(q=>({q,v:g[q]||0}));const t=arr.reduce((s,o)=>s+o.v,0)||1;arr.forEach(o=>o.p=o.v/t*100);return arr;}
function ruptByQ(rows){return Q.map(q=>{const base=rows.filter(o=>o.q===q);const rup=base.filter(o=>o.dp<=0);return{q,taux:base.length?rup.length/base.length*100:0,nb:rup.length};});}
function couvByQ(rows){return Q.map(q=>{const s=rows.filter(o=>o.q===q);const moy=sum(s,"m");return{q,sem:moy?sum(s,"dp")/moy*4.33:0};});}
function couvMois(rows){const moy=sum(rows,"m");return moy?sum(rows,"dp")/moy:0;}

function render(){
  const fa=fStock(),fc=fCA(),fl=fClaims(),fvt=fVentes();
  // ---- valeurs communes
  const valoDispo=sum(fa,"vd"),valoTot=sum(fa,"vl");
  const cm=couvMois(fa);
  const rq=ruptByQ(fa);
  const baseTB=fa.filter(o=>(o.q==="TopBest"||o.q==="Best"));const nbRupTB=baseTB.filter(o=>o.dp<=0).length;const rupTB=baseTB.length?nbRupTB/baseTB.length*100:0;
  const valoNQ=sum(fa.filter(o=>o.q==="Non reconduit"),"vl");
  const defec=sum(fl,"df"),coutNQ=sum(fl,"ct"),nbCl=fl.length;
  const vendus=sum(fc,"qt");
  const tauxClaim=vendus?defec/vendus*100:0;
  const vq=valoByQ(fa);
  const tbPct=vq.filter(o=>o.q==="TopBest"||o.q==="Best").reduce((s,o)=>s+o.p,0);
  const rpPct=vq.filter(o=>o.q==="Repeat+").reduce((s,o)=>s+o.p,0);
  // (badges valo retirés)

  // ===== SYNTHESE cards
  const O=DB.obj;
  const tauxUsine=u=>{const d=fl.filter(o=>o.u===u).reduce((s,o)=>s+o.df,0);const v=fc.filter(o=>o.u===u).reduce((s,o)=>s+o.qt,0);return v?d/v*100:null;};
  const fmtU=t=>t==null?"–":t.toLocaleString("fr-FR",{maximumFractionDigits:1})+" %";
  const tMBN=tauxUsine("MBN"), tSUN=tauxUsine("SUNDEK");
  const objSUN=O.claim_usine["SUNDEK"]??O.claim_global, objMBN=O.claim_usine["MBN"]??O.claim_global;
  const vmap={};vq.forEach(o=>vmap[o.q]=o.v);
  const valoBreak="TopBest "+eurK(vmap["TopBest"]||0)+" · Best "+eurK(vmap["Best"]||0)+" · Repeat+ "+eurK(vmap["Repeat+"]||0);
  const ruptOf=qs=>{const b=fa.filter(o=>qs.includes(o.q));const r=b.filter(o=>o.dp<=0).length;return{t:b.length?r/b.length*100:0,n:r,b:b.length};};
  const rTB=ruptOf(["TopBest"]), rTBR=ruptOf(["TopBest","Best","Repeat+"]);
  document.getElementById("synthCards").innerHTML=
    card("Taux de claim Sundek",fmtU(tSUN),"objectif < "+objSUN+" %",[tSUN!=null&&tSUN<objSUN?"✅ atteint":"⚠️ écart",tSUN!=null&&tSUN<objSUN?"ok":"ko"])+
    card("Taux de claim MBN",fmtU(tMBN),"objectif < "+objMBN+" %",[tMBN!=null&&tMBN<objMBN?"✅ atteint":"⚠️ écart",tMBN!=null&&tMBN<objMBN?"ok":"ko"])+
    card("Valo de stock dispo",eurK(valoDispo),valoBreak+" · obj 100-120 k€",[(valoDispo/1000>=100&&valoDispo/1000<=120)?"✅ dans la fourchette":(valoDispo/1000<100?"⚠️ sous la fourchette":"⚠️ au-dessus"),(valoDispo/1000>=100&&valoDispo/1000<=120)?"ok":"ko"])+
    card("Tx rupture TopBest",pct(rTB.t),rTB.n+" / "+rTB.b+" SKU · objectif 0 %",[rTB.t===0?"✅ atteint":"⚠️ écart",rTB.t===0?"ok":"ko"])+
    card("Tx rupture Top+Best+Repeat+",pct(rTBR.t),rTBR.n+" / "+rTBR.b+" SKU · objectif < 10 %",[rTBR.t<10?"✅ atteint":"⚠️ écart",rTBR.t<10?"ok":"ko"]);
  // couverture de stock par cycle de vie (mois) = stock dispo / ventes moy. mensuelles (8 derniers mois)
  const allMv=[...new Set(DB.ventes.map(o=>o.m))].sort(); const last8=new Set(allMv.slice(-8));
  const sales8={}; DB.ventes.filter(o=>okGUQ(o,true,true)&&last8.has(o.m)).forEach(o=>{sales8[o.s]=(sales8[o.s]||0)+o.qt;});
  const covQ=Q.map(q=>{let stock=0,rate=0;fa.forEach(o=>{if(o.q===q){stock+=Math.max(0,o.dp);rate+=(sales8[o.s]||0)/8;}});return rate>0?stock/rate:0;});
  const COVOBJ={TopBest:[3,4],Best:[3,4],"Repeat+":[3,4],"Repeat-":[2,3],New:[5,6],"Non reconduit":[0,0]};
  const covColor=(q,v)=>{const o=COVOBJ[q];return v<o[0]?RED:(v>o[1]?AMBER:GREEN);};
  mk("cValoQ",{type:"bar",data:{labels:Q.map(q=>{const o=COVOBJ[q];return [q,"obj "+(o[0]===o[1]?o[0]+" m":o[0]+"-"+o[1]+" m")];}),datasets:[{data:covQ.map(v=>+v.toFixed(1)),backgroundColor:Q.map((q,i)=>covColor(q,covQ[i]))}]},
    options:{maintainAspectRatio:false,plugins:{legend:{display:false},
      datalabels:{display:true,anchor:"end",align:"end",color:INK,font:{weight:"bold"},formatter:v=>v+" m"}},
      scales:{x:{ticks:{font:{weight:"bold"},color:c=>{const o=COVOBJ[Q[c.index]],v=covQ[c.index];return (v>=o[0]&&v<=o[1])?GREEN:RED;}}},y:{ticks:{callback:v=>v+" m"},suggestedMax:Math.max.apply(null,covQ.concat([6]))+1.5}}}});
  // (tableau d'objectifs retiré)

  // ===== VENTES (commandes — onglet Ventes du fichier d'appro)
  const cmdTot=sum(fvt,"ca"),qteCmd=sum(fvt,"qt");
  document.getElementById("ventesCards").innerHTML=
    card("Commandes HT",eurK(cmdTot),"Total H.T. commandé","")+card("Quantités commandées",Math.round(qteCmd).toLocaleString("fr-FR"),"","")+
    card("Panier moyen / ligne",qteCmd?eur(cmdTot/qteCmd):"–","","")+card("Réfs commandées",new Set(fvt.map(o=>o.s)).size,"","");
  const cam=groupSum(fvt,"m","ca");const months=Object.keys(cam).sort();
  mk("cCAm",{type:"bar",data:{labels:months,datasets:[{data:months.map(m=>cam[m]),backgroundColor:"#c4633b"}]},
    options:{maintainAspectRatio:false,plugins:{legend:{display:false}},scales:{y:{ticks:{callback:v=>(v/1000)+"k"}}}}});
  const cag=groupSum(fvt,"g","ca");const ge=Object.entries(cag).sort((a,b)=>b[1]-a[1]).slice(0,8);
  mk("cCAg",{type:"doughnut",data:{labels:ge.map(e=>e[0]),datasets:[{data:ge.map(e=>e[1]),backgroundColor:PAL}]},
    options:{maintainAspectRatio:false,plugins:{legend:{position:"right"}}}});
  const caq=groupSum(fvt,"q","ca");const ql=[...Q,"Non classé"].filter(q=>caq[q]);
  mk("cCAq",{type:"doughnut",data:{labels:ql,datasets:[{data:ql.map(q=>caq[q]),backgroundColor:ql.map(q=>GC[q]||"#999")}]},
    options:{maintainAspectRatio:false,plugins:{legend:{position:"right"},
      datalabels:{display:true,color:"#fff",font:{weight:"bold",size:12},formatter:(v,c)=>{const t=c.dataset.data.reduce((a,b)=>a+b,0);const p=Math.round(v/t*100);return p>=6?p+"%":"";}}}}});
  // valo de stock commandé (achat) par qualif + concordance
  const cmdQ={};fa.forEach(o=>{cmdQ[o.q]=(cmdQ[o.q]||0)+(o.sc||0);});
  const qcq=groupSum(fvt,"q","qt");
  const cqL=[...Q,"Non classé"].filter(q=>cmdQ[q]);
  mk("cCmdQ",{type:"doughnut",data:{labels:cqL,datasets:[{data:cqL.map(q=>cmdQ[q]),backgroundColor:cqL.map(q=>GC[q]||"#999")}]},
    options:{maintainAspectRatio:false,plugins:{legend:{position:"right"},datalabels:{display:true,color:"#fff",font:{weight:"bold",size:12},formatter:(v,c)=>{const t=c.dataset.data.reduce((a,b)=>a+b,0);const p=Math.round(v/t*100);return p>=6?p+"%":"";}}}}});
  const vTot=Object.values(qcq).reduce((a,b)=>a+b,0)||1, aTot=Object.values(cmdQ).reduce((a,b)=>a+b,0)||1;
  const concRows=Q.map(q=>{const vs=(qcq[q]||0)/vTot*100, as=(cmdQ[q]||0)/aTot*100; return {q,vs,as,ok:as>=vs-5};});
  const sousc=concRows.filter(r=>["TopBest","Best","Repeat+"].includes(r.q)&&!r.ok).map(r=>r.q);
  const verdict=sousc.length===0?'<span class="pill p-green">Concordant — l\'achat couvre la demande sur TopBest/Best/Repeat+</span>':'<span class="pill p-red">À surveiller — sous-couverture achat : '+sousc.join(", ")+'</span>';
  document.getElementById("concord").innerHTML=verdict+"<table style='margin-top:8px'><thead><tr><th>Qualif</th><th class='num'>% ventes (qté)</th><th class='num'>% achat (qté)</th><th>Statut</th></tr></thead><tbody>"+
    concRows.map(r=>`<tr><td>${r.q}</td><td class='num'>${Math.round(r.vs)} %</td><td class='num'>${Math.round(r.as)} %</td><td><span class="pill ${r.ok?"p-green":"p-amber"}">${r.ok?"couvert":"sous-couvert"}</span></td></tr>`).join("")+"</tbody></table>";
  const bySku={};fvt.forEach(o=>{(bySku[o.s]=bySku[o.s]||{s:o.s,g:o.g,q:o.q,qt:0,ca:0});bySku[o.s].qt+=o.qt;bySku[o.s].ca+=o.ca;});
  let arr=Object.values(bySku).sort((a,b)=>b.ca-a.ca);
  const tf=arr.slice(0,8).concat(arr.slice(-4));
  document.getElementById("topFlop").innerHTML="<table><thead><tr><th>SKU</th><th>Désignation</th><th>Gamme</th><th>Qualif</th><th class='num'>Qté cmd</th><th class='num'>Montant HT</th></tr></thead><tbody>"+
    tf.map((o,i)=>`<tr><td>${o.s}</td><td>${DESC[o.s]||""}</td><td>${o.g}</td><td>${o.q||""}</td><td class='num'>${Math.round(o.qt)}</td><td class='num'>${eurK(o.ca)}</td></tr>`).join("")+"</tbody></table>";

  // ===== STOCK
  document.getElementById("stockCards").innerHTML=
    card("Valo stock dispo",eurK(valoDispo),new Set(fa.map(o=>o.s)).size+" réfs","")+
    card("Couverture moyenne",cm.toFixed(1)+" mois","objectif "+O.couverture_mois+" mois","")+
    card("Tx rupture TopBest+Best",pct(rupTB),"objectif 0 %","")+
    card("Valo stock non-quali",eurK(valoNQ),"Non reconduit","");
  mk("cStValo",{type:"bar",data:{labels:Q,datasets:[{data:vq.map(o=>o.v),backgroundColor:Q.map(q=>GC[q])}]},
    options:{maintainAspectRatio:false,plugins:{legend:{display:false},
      datalabels:{display:true,anchor:"end",align:"start",color:"#fff",font:{weight:"bold",size:11},
        formatter:(v,c)=>v?(v/1000).toFixed(1)+" k€\n"+Math.round(vq[c.dataIndex].p)+"%":""}},
      scales:{y:{ticks:{callback:v=>(v/1000)+"k"}}}}});
  const cv=couvByQ(fa);const cible=O.couverture_mois*4.33;
  document.getElementById("couvHint").textContent="cible "+O.couverture_mois+" mois ≈ "+Math.round(cible)+" semaines";
  mk("cStCouv",{type:"bar",data:{labels:Q,datasets:[{data:cv.map(o=>+o.sem.toFixed(1)),backgroundColor:cv.map(o=>o.sem>cible?RED:GREEN)}]},
    options:{maintainAspectRatio:false,plugins:{legend:{display:false},datalabels:{display:true,anchor:"end",align:"end",color:INK,font:{weight:"bold"},formatter:v=>v}},scales:{y:{ticks:{callback:v=>v+" s"}}}}});
  mk("cStRup",{type:"bar",data:{labels:Q,datasets:[{data:rq.map(o=>+o.taux.toFixed(1)),backgroundColor:rq.map(o=>(o.q==="TopBest"||o.q==="Best")&&o.taux>0?RED:(o.taux===0?GREEN:AMBER))}]},
    options:{maintainAspectRatio:false,plugins:{legend:{display:false},
      datalabels:{display:true,anchor:"end",align:"end",color:INK,font:{weight:"bold"},formatter:(v,c)=>rq[c.dataIndex].nb+" réfs"},
      tooltip:{callbacks:{label:c=>c.parsed.y+" % · "+rq[c.dataIndex].nb+" réfs"}}},scales:{y:{ticks:{callback:v=>v+" %"}}}}});
  let rk=fa.filter(o=>o.v).map(o=>{let a="sain";if(o.dp<=0&&o.m>0)a="rupture";else if(o.c>cible)a="surstock";
    const prio={TopBest:0,Best:1,"Repeat+":2}[o.q]??5;const ao={rupture:0,surstock:1,sain:2}[a];return{...o,a,k:ao*10+prio};});
  rk.sort((x,y)=>x.k-y.k);rk=rk.slice(0,25);
  const pillFor=a=>a==="rupture"?"p-red":(a==="surstock"?"p-amber":"p-green");
  document.getElementById("riskTable").innerHTML="<table><thead><tr><th>SKU</th><th>Gamme</th><th>Qualif</th><th class='num'>Dispo</th><th class='num'>Physique</th><th class='num'>Couv.(sem)</th><th>Alerte</th></tr></thead><tbody>"+
    rk.map(o=>`<tr><td>${o.s}</td><td>${o.g}</td><td>${o.q}</td><td class='num'>${Math.round(o.dp)}</td><td class='num'>${Math.round(o.ph)}</td><td class='num'>${Math.round(o.c)}</td><td><span class="pill ${pillFor(o.a)}">${o.a}</span></td></tr>`).join("")+"</tbody></table>";

  // ===== QUALITE
  const caFacture=sum(fc,"ca");const coqPctCA=caFacture?coutNQ/caFacture*100:0;
  document.getElementById("qualCards").innerHTML=
    card("Taux de claim global",pct(tauxClaim),"objectif < "+O.claim_global+" %","")+
    card("Coût total non-qualité",eurK(coutNQ),"","")+
    card("Coût NQ / CA facturé",pct(coqPctCA),"part du CA facturé","")+
    card("Coût moyen / claim",nbCl?eur(coutNQ/nbCl):"–","","");
  // évolution taux de claim 8 mois par usine
  const Uc={MBN:"#c4633b",SUNDEK:"#3b6ec4",TIENHUNG:"#4a8a5c",DOMINARI:"#d99a2b",LUZEVA:"#9c5fb5",COREP:"#b9b3a8"};
  const allMq=[...new Set(DB.ca.map(o=>o.m))].sort();const m8=allMq.slice(-8);
  const trendList=["MBN","SUNDEK","TIENHUNG","DOMINARI","LUZEVA","COREP"];
  const trDs=trendList.filter(u=>state.trendU.has(u)).map(u=>{
    const rate=m8.map(m=>{const d=DB.claims.filter(o=>o.m===m&&o.u===u).reduce((s,o)=>s+o.df,0);const v=DB.ca.filter(o=>o.m===m&&o.u===u).reduce((s,o)=>s+o.qt,0);return v?+(d/v*100).toFixed(2):0;});
    const cnt=m8.map(m=>DB.claims.filter(o=>o.m===m&&o.u===u).length);
    const hi=(u==="MBN"||u==="SUNDEK");
    return {label:u,data:rate,_cnt:cnt,borderColor:Uc[u]||"#999",backgroundColor:"transparent",borderWidth:hi?3.5:1.5,tension:.3,pointRadius:hi?3:2};});
  const refDs=[{label:"Objectif Sundek 3 %",data:m8.map(()=>3),borderColor:"#3b6ec4",borderDash:[6,4],borderWidth:1.5,pointRadius:0,fill:false},{label:"Objectif MBN 7 %",data:m8.map(()=>7),borderColor:"#c4633b",borderDash:[6,4],borderWidth:1.5,pointRadius:0,fill:false}];
  mk("cQTrend",{type:"line",data:{labels:m8,datasets:trDs.concat(refDs)},options:{maintainAspectRatio:false,
    plugins:{legend:{position:"bottom",labels:{boxWidth:12,font:{size:10}}},
      tooltip:{callbacks:{label:c=>{var cn=c.dataset._cnt?c.dataset._cnt[c.dataIndex]:null;return c.dataset.label+" : "+c.parsed.y+" %"+(cn!=null?" ("+cn+" claims)":"");}}}},
    scales:{y:{ticks:{callback:v=>v+" %"}}}}});
  // camemberts par usine (MBN, Sundek)
  function pieD(id,obj,mode){const e=Object.entries(obj).filter(x=>x[1]>0).sort((a,b)=>b[1]-a[1]).slice(0,8);
    mk(id,{type:"doughnut",data:{labels:e.map(x=>x[0]),datasets:[{data:e.map(x=>x[1]),backgroundColor:PAL.concat(PAL)}]},
      options:{maintainAspectRatio:false,plugins:{legend:{position:"bottom",labels:{boxWidth:9,font:{size:8.5}}},
        datalabels:{display:true,color:"#fff",font:{weight:"bold",size:10},formatter:(v,c)=>{const t=c.dataset.data.reduce((a,b)=>a+b,0);const p=Math.round(v/t*100);return p>=8?p+"%":"";}},
        tooltip:{callbacks:{label:c=>c.label+" : "+(mode==="eur"?eur(c.parsed):c.parsed+(mode==="def"?" déf.":""))}}}}});}
  function usineSection(usine,pfx,selG){
    const cl=DB.claims.filter(o=>inP(o.m)&&o.u===usine);
    pieD(pfx+"g",groupSum(cl,"g","df"),"def");
    pieD(pfx+"c",groupSum(cl,"g","ct"),"eur");
    const clc=(selG&&selG!=="__ALL__")?cl.filter(o=>o.g===selG):cl;
    const cm={};clc.forEach(o=>{const c=o.cat||"Non renseigné";cm[c]=(cm[c]||0)+1;});
    pieD(pfx+"t",cm,"cnt");
  }
  usineSection("MBN","cMBN",state.gMBN);
  usineSection("SUNDEK","cSUN",state.gSUN);
  // top 10 pires taux de claim (tout historique, filtres gamme/usine/qualif, refs >=5 ventes)
  const flAll=DB.claims.filter(o=>okGUQ(o,true,true));const fcAll=DB.ca.filter(o=>okGUQ(o,true,true));
  const vendBySku={};fcAll.forEach(o=>{vendBySku[o.s]=(vendBySku[o.s]||0)+o.qt;});
  const defBySku={};flAll.forEach(o=>{defBySku[o.s]=(defBySku[o.s]||0)+o.df;});
  const rateArr=Object.keys(defBySku).map(s=>{const v=vendBySku[s]||0;return{s,df:defBySku[s],v,t:v?defBySku[s]/v*100:null};}).filter(o=>o.t!==null&&o.df>0&&o.v>=5).sort((a,b)=>b.t-a.t).slice(0,10);
  document.getElementById("topRate").innerHTML="<table><thead><tr><th>SKU</th><th>Désignation</th><th class='num'>Taux claim</th><th class='num'>Qté déf.</th><th class='num'>Qté vendue</th></tr></thead><tbody>"+
    rateArr.map(o=>`<tr><td>${o.s}</td><td>${DESC[o.s]||""}</td><td class='num'>${o.t.toFixed(1)} %</td><td class='num'>${Math.round(o.df)}</td><td class='num'>${Math.round(o.v)}</td></tr>`).join("")+"</tbody></table>";
}
(function(){
  [["fGammeMBN","gMBN"],["fGammeSUN","gSUN"]].forEach(function(pp){
    var sel=document.getElementById(pp[0]); if(!sel)return;
    sel.appendChild(new Option("Toutes gammes","__ALL__"));
    DB.gammes.forEach(function(g){sel.appendChild(new Option(g,g));});
    sel.value=state[pp[1]];
    sel.onchange=function(e){state[pp[1]]=e.target.value;render();};
  });
})();
(function(){
  var host=document.getElementById("fTrendU"); if(!host)return;
  var UC={MBN:"#c4633b",SUNDEK:"#3b6ec4",TIENHUNG:"#4a8a5c",DOMINARI:"#d99a2b",LUZEVA:"#9c5fb5",COREP:"#b9b3a8"};
  ["MBN","SUNDEK","TIENHUNG","DOMINARI","LUZEVA","COREP"].forEach(function(u){
    var c=document.createElement("span"); c.className="chip"+(state.trendU.has(u)?" active":"");
    c.innerHTML='<i style="display:inline-block;width:9px;height:9px;border-radius:50%;background:'+UC[u]+';margin-right:5px;vertical-align:middle"></i>'+u;
    c.onclick=function(){ if(state.trendU.has(u))state.trendU.delete(u); else state.trendU.add(u); c.classList.toggle("active"); render(); };
    host.appendChild(c);
  });
})();
render();
</script></body></html>"""


if __name__ == "__main__":
    main()
