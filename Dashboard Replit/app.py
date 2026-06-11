"""Dashboard KPI Produit Hartô — Stock · Ventes · Qualité.

Lancement local :  streamlit run app.py
Sur Replit       :  bouton Run (voir .replit)

Mise à jour des données : déposer les 3 derniers exports dans le dossier ./data
(noms contenant "appro", "CA", "ADV"), puis recharger la page.
"""
import os
import datetime as dt
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import data as D

st.set_page_config(page_title="KPI Produit Hartô", layout="wide", page_icon="📊")

GREEN, AMBER, RED, BLUE, INK = "#4a8a5c", "#d99a2b", "#c0453b", "#3b6ec4", "#1d1c1a"
GROUP = {"TopBest": GREEN, "Best": GREEN, "Repeat+": GREEN,
         "Repeat-": AMBER, "New": AMBER, "Non reconduit": RED, "Non classé": "#b9b3a8"}
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")

st.markdown("""<style>
.block-container{padding-top:1.4rem;max-width:1450px}
[data-testid="stMetric"]{background:#fff;border:1px solid #e6e2db;border-left:4px solid #c4633b;
  border-radius:10px;padding:12px 14px}
[data-testid="stMetricLabel"]{color:#7a756d}
h1,h2,h3{color:#1d1c1a}
</style>""", unsafe_allow_html=True)


# ----------------------------------------------------- chargement (caché)
@st.cache_data(show_spinner="Chargement des fichiers…")
def load_all(appro_p, ca_p, claims_p, _mtimes):
    appro = D.load_appro(appro_p)
    ca = D.load_ca(ca_p)
    claims = D.load_claims(claims_p)
    listing_map = D.load_listing(appro_p)  # usine autoritaire = Listing article
    ca, claims = D.enrich(ca, claims, appro, listing_map=listing_map)
    ventes = D.load_ventes(appro_p)        # commandes (≠ CA = facturé)
    D.attach_meta(ventes, appro, listing_map)
    return appro, ca, claims, ventes


def resolve_files():
    os.makedirs(DATA_DIR, exist_ok=True)
    return (D.find_file(DATA_DIR, "appro"), D.find_file(DATA_DIR, "CA"),
            D.find_file(DATA_DIR, "ADV"))


def save_upload(up, kind):
    path = os.path.join(DATA_DIR, f"_upload_{kind}.xlsx")
    with open(path, "wb") as f:
        f.write(up.getbuffer())
    return path


# ----------------------------------------------------- sidebar : fichiers + filtres
st.sidebar.title("📊 KPI Produit Hartô")
st.sidebar.caption("Stock · Ventes · Qualité")

appro_p, ca_p, claims_p = resolve_files()
with st.sidebar.expander("📁 Fichiers source", expanded=not all([appro_p, ca_p, claims_p])):
    st.write("Déposez les 3 exports dans le dossier **data/** (noms : *appro*, *CA*, *ADV*) "
             "ou chargez-les ici :")
    u1 = st.file_uploader("Fichier d'appro", type="xlsx", key="u1")
    u2 = st.file_uploader("Fichier CA", type="xlsx", key="u2")
    u3 = st.file_uploader("Master fichier ADV", type="xlsx", key="u3")
    if u1: appro_p = save_upload(u1, "appro")
    if u2: ca_p = save_upload(u2, "ca")
    if u3: claims_p = save_upload(u3, "adv")
    for label, p in [("Appro", appro_p), ("CA", ca_p), ("ADV", claims_p)]:
        st.write(("✅ " if p else "❌ ") + label + (f" — {os.path.basename(p)}" if p else " manquant"))

if not all([appro_p, ca_p, claims_p]):
    st.warning("Déposez les 3 fichiers (Appro, CA, ADV) dans le dossier **data/** "
               "ou via la barre latérale pour afficher le dashboard.")
    st.stop()

mtimes = tuple(os.path.getmtime(p) for p in [appro_p, ca_p, claims_p])
appro, ca, claims, ventes = load_all(appro_p, ca_p, claims_p, mtimes)
opt = D.options(appro)

st.sidebar.markdown("### Filtres")
# période
dmin, dmax = ca["date"].min().date(), ca["date"].max().date()
preset = st.sidebar.selectbox("Période", ["Mois en cours", "2026 (YTD)", "12 derniers mois",
                                          "Année 2025", "Tout l'historique"])
today = dmax
if preset == "Mois en cours":
    d0 = today.replace(day=1)
elif preset == "2026 (YTD)":
    d0 = dt.date(2026, 1, 1)
elif preset == "12 derniers mois":
    d0 = today - dt.timedelta(days=365)
elif preset == "Année 2025":
    d0, today = dt.date(2025, 1, 1), dt.date(2025, 12, 31)
else:
    d0 = dmin
gammes = st.sidebar.multiselect("Gamme", opt["gammes"])
usines = st.sidebar.multiselect("Usine", opt["usines"])
qualifs = st.sidebar.multiselect("Qualif (cycle de vie)", opt["qualifs"])

# filtres appliqués
fa = D.apply_filters(appro, gammes, usines, qualifs)            # stock = à date
fca = D.apply_filters(ca, gammes, usines, qualifs, d0, today)   # facturé (taux de claim)
fvt = D.apply_filters(ventes, gammes, usines, qualifs, d0, today)  # commandes (onglet Ventes)
fcl = D.apply_filters(claims, gammes, usines, qualifs, d0, today)
st.sidebar.caption(f"Période : {d0} → {today}")
st.sidebar.caption("Stock = photo à date (non filtré par période)")


def eur(x, k=True):
    return f"{x/1000:,.0f} k€".replace(",", " ") if k else f"{x:,.0f} €".replace(",", " ")


def bar_value(df, x, y, colors, suffix="", title=None, horizontal=False):
    fig = px.bar(df, x=y if horizontal else x, y=x if horizontal else y,
                 orientation="h" if horizontal else "v")
    fig.update_traces(marker_color=colors,
                      text=[f"{v:g}{suffix}" for v in df[y]],
                      textposition="outside", cliponaxis=False)
    fig.update_layout(height=300, margin=dict(l=10, r=10, t=30, b=10),
                      title=title, showlegend=False, plot_bgcolor="white",
                      yaxis_title=None, xaxis_title=None)
    return fig


# ----------------------------------------------------- onglets
st.title("Dashboard KPI — Performance Produit")
t_syn, t_ven, t_stk, t_qua = st.tabs(["Synthèse", "Ventes", "Stock", "Qualité"])

# ===== SYNTHESE =====
with t_syn:
    ks = D.kpi_stock(fa)
    kq = D.kpi_qualite(fcl, fca)
    c = st.columns(4)
    c[0].metric("Taux de claim", f"{kq['taux']:.2f} %", f"objectif < {D.OBJ['claim_global']:.0f} %",
                delta_color="off")
    c[1].metric("Valo de stock dispo", eur(ks["valo_dispo"]),
                f"objectif {D.OBJ['valo_stock_min']:.0f}-{D.OBJ['valo_stock_keur']:.0f} k€", delta_color="off")
    c[2].metric("Coût de non-qualité", eur(kq["cout"]), f"{kq['nb']} claims", delta_color="off")
    c[3].metric("Tx rupture TopBest+Best", f"{ks['rup_topbest']:.1f} %",
                f"objectif {D.OBJ['rupture_topbest']:.0f} %", delta_color="off")

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Valorisation du stock dispo par qualif")
        vq = D.valo_par_qualif(fa)
        fig = px.pie(vq, names="qualif", values="valo", hole=.45,
                     color="qualif", color_discrete_map=GROUP)
        fig.update_traces(textinfo="percent", texttemplate="%{percent:.0%}")
        fig.update_layout(height=330, margin=dict(l=10, r=10, t=10, b=10),
                          legend_title=None)
        st.plotly_chart(fig, width='stretch')
        st.caption("Vert = stock qualité (TopBest·Best·Repeat+) · ambre = neutre (Repeat-·New) "
                   "· rouge = non-quali (Non reconduit)")
    with col2:
        st.subheader("Atteinte des objectifs")
        topbest_pct = vq[vq["qualif"].isin(["TopBest", "Best"])]["pct"].sum()
        repeat_pct = vq[vq["qualif"].isin(["Repeat+", "Repeat-"])]["pct"].sum()
        rows = [
            ("Taux de claim", f"{kq['taux']:.2f} %", f"< {D.OBJ['claim_global']:.0f} %",
             kq["taux"] < D.OBJ["claim_global"]),
            ("Couverture moyenne", f"{ks['couv_mois']:.1f} mois", f"{D.OBJ['couverture_mois']:.0f} mois",
             ks["couv_mois"] <= D.OBJ["couverture_mois"]),
            ("Rupture TopBest+Best", f"{ks['rup_topbest']:.1f} %", "0 %", ks["rup_topbest"] == 0),
            ("Part Top+Best (valo)", f"{topbest_pct:.0f} %", f"{D.OBJ['mix_topbest']:.0f} %",
             topbest_pct >= D.OBJ["mix_topbest"]),
            ("Part Repeat (valo)", f"{repeat_pct:.0f} %", f"{D.OBJ['mix_repeat']:.0f} %",
             repeat_pct >= D.OBJ["mix_repeat"]),
        ]
        tbl = pd.DataFrame(rows, columns=["KPI", "Réalisé", "Objectif", "ok"])
        tbl["Statut"] = tbl["ok"].map({True: "✅ atteint", False: "⚠️ écart"})
        st.dataframe(tbl[["KPI", "Réalisé", "Objectif", "Statut"]], hide_index=True,
                     width='stretch')

# ===== VENTES =====
with t_ven:
    # Onglet Ventes = COMMANDES (onglet Ventes du fichier d'appro), pas le CA facturé
    kv = D.kpi_ventes(fvt)
    c = st.columns(4)
    c[0].metric("Commandes HT", eur(kv["ca"]), "Total H.T. commandé", delta_color="off")
    c[1].metric("Quantités commandées", f"{kv['qte']:,.0f}".replace(",", " "))
    c[2].metric("Panier moyen / ligne", eur(kv["panier"], k=False))
    c[3].metric("Réfs commandées", f"{fvt['sku'].nunique():,.0f}".replace(",", " "))
    st.subheader("Commandes HT mensuelles")
    cm = D.ca_mensuel(fvt)
    fig = px.bar(cm, x="mois", y="ca"); fig.update_traces(marker_color="#c4633b")
    fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10),
                      plot_bgcolor="white", yaxis_title="Total H.T. commandé (€)", xaxis_title=None)
    st.plotly_chart(fig, width='stretch')
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Commandes par gamme")
        cg = D.ca_par_gamme(fvt)
        fig = px.pie(cg, names="gamme", values="ca", hole=.4)
        fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fig, width='stretch')
    with col2:
        st.subheader("Commandes par qualif (cycle de vie)")
        cq = (fvt.groupby("qualif")["ca"].sum()
              .reindex(D.QUALIF_ORDER + ["Non classé"]).dropna().reset_index())
        fig = px.pie(cq, names="qualif", values="ca", hole=.4)
        fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fig, width='stretch')
    st.subheader("Top / Flop produits")
    tf = D.top_flop(fvt)
    desc = appro.set_index("sku")["designation"]; desc = desc[~desc.index.duplicated()]
    qual = appro.set_index("sku")["qualif"]; qual = qual[~qual.index.duplicated()]
    tf["Désignation"] = tf["sku"].map(desc).fillna("")
    tf["Qualif"] = tf["sku"].map(qual).fillna("Non classé")
    tf["Montant HT"] = tf["ca"].map(lambda v: eur(v))
    st.dataframe(tf[["sku", "Désignation", "gamme", "Qualif", "qte", "Montant HT"]].rename(
        columns={"sku": "SKU", "gamme": "Gamme", "qte": "Qté cmd"}),
        hide_index=True, width='stretch')

# ===== STOCK =====
with t_stk:
    ks = D.kpi_stock(fa)
    c = st.columns(4)
    c[0].metric("Valo stock dispo", eur(ks["valo_dispo"]), f"{ks['nb_refs']} réfs", delta_color="off")
    c[1].metric("Couverture moyenne", f"{ks['couv_mois']:.1f} mois",
                f"objectif {D.OBJ['couverture_mois']:.0f} mois", delta_color="off")
    c[2].metric("Tx rupture TopBest+Best", f"{ks['rup_topbest']:.1f} %", "objectif 0 %", delta_color="off")
    c[3].metric("Valo stock non-quali", eur(ks["valo_nonquali"]), "Non reconduit", delta_color="off")
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Valo stock dispo par cycle de vie")
        vq = D.valo_par_qualif(fa)
        colors = [GROUP.get(q, "#999") for q in vq["qualif"]]
        fig = px.bar(vq, x="qualif", y="valo")
        fig.update_traces(marker_color=colors,
                          text=[f"{v/1000:.1f} k€<br>{p:.0f} %" for v, p in zip(vq["valo"], vq["pct"])],
                          textposition="inside", insidetextanchor="middle")
        fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10),
                          plot_bgcolor="white", yaxis_title="Valo dispo (€)", xaxis_title=None)
        st.plotly_chart(fig, width='stretch')
    with col2:
        st.subheader("Couverture par cycle de vie (semaines)")
        cv = D.couverture_par_qualif(fa)
        cible = D.OBJ["couverture_mois"] * 4.33
        colors = [RED if v > cible else GREEN for v in cv["couv_sem"]]
        st.plotly_chart(bar_value(cv, "qualif", "couv_sem", colors, " s"), width='stretch')
        st.caption(f"Cible {D.OBJ['couverture_mois']:.0f} mois ≈ {cible:.0f} semaines")
    st.subheader("Taux de rupture par cycle de vie")
    rp = D.rupture_par_qualif(fa)
    colors = [RED if q in ("TopBest", "Best") and t > 0 else
              (GREEN if t == 0 else AMBER) for q, t in zip(rp["qualif"], rp["taux"])]
    fig = px.bar(rp, x="qualif", y="taux")
    fig.update_traces(marker_color=colors,
                      text=[f"{n} réfs" for n in rp["nb"]], textposition="outside", cliponaxis=False)
    fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10),
                      plot_bgcolor="white", yaxis_title="Taux de rupture (%)", xaxis_title=None)
    st.plotly_chart(fig, width='stretch')
    st.caption("Nombre de réfs en rupture indiqué sur chaque barre · cible 0 % sur TopBest/Best")
    st.subheader("Couverture & risque par SKU")
    rt = D.stock_risk_table(fa)
    st.dataframe(rt.rename(columns={"sku": "SKU", "designation": "Désignation", "gamme": "Gamme",
                 "qualif": "Qualif", "stock_dispo": "Stock dispo", "stock_phys": "Stock physique",
                 "couv_sem": "Couv. (sem.)", "alerte": "Alerte"}),
                 hide_index=True, width='stretch')

# ===== QUALITE =====
with t_qua:
    kq = D.kpi_qualite(fcl, fca)
    c = st.columns(4)
    c[0].metric("Taux de claim global", f"{kq['taux']:.2f} %", f"objectif < {D.OBJ['claim_global']:.0f} %",
                delta_color="off")
    c[1].metric("Produits défectueux", f"{kq['defec']:,.0f}".replace(",", " "))
    c[2].metric("Coût total non-qualité", eur(kq["cout"]), delta_color="off")
    c[3].metric("Coût moyen / claim", eur(kq["cout_moyen"], k=False), delta_color="off")
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Taux de claim par usine")
        cu = D.claim_par_usine(fcl, fca)
        cu = cu[cu["taux"].notna()]
        colors = [GREEN if t <= o else RED for t, o in zip(cu["taux"], cu["objectif"])]
        fig = go.Figure(go.Bar(y=cu["usine"], x=cu["taux"], orientation="h",
                               marker_color=colors, text=[f"{t:.1f} % (obj <{o:.0f}%)"
                               for t, o in zip(cu["taux"], cu["objectif"])], textposition="auto"))
        fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10),
                          plot_bgcolor="white", xaxis_title="Taux de claim (%)")
        st.plotly_chart(fig, width='stretch')
        st.caption("Taux = qté défectueuse ÷ qté vendue (clés usine rapprochées Appro/Fournisseur)")
    with col2:
        st.subheader("Évolution mensuelle du claim")
        cm = D.claim_mensuel(fcl)
        fig = go.Figure()
        fig.add_bar(x=cm["mois"], y=cm["defec"], name="Qté défectueuse", marker_color=BLUE)
        fig.add_trace(go.Scatter(x=cm["mois"], y=cm["cout"], name="Coût NQ (€)",
                                 yaxis="y2", line=dict(color=RED)))
        fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), plot_bgcolor="white",
                          yaxis=dict(title="Qté"), yaxis2=dict(title="Coût €", overlaying="y",
                          side="right"), legend=dict(orientation="h", y=1.1))
        st.plotly_chart(fig, width='stretch')
    col3, col4 = st.columns(2)
    with col3:
        st.subheader("Coût de non-qualité par cycle de vie")
        cc = D.coq_par(fcl, "qualif")
        st.plotly_chart(bar_value(cc, "cat", "cout", [RED] * len(cc), " €"
                        if cc["cout"].max() < 1000 else ""), width='stretch')
    with col4:
        st.subheader("Coût de non-qualité par gamme")
        cg = D.coq_par(fcl, "gamme")
        st.plotly_chart(bar_value(cg, "cat", "cout", [RED] * len(cg)), width='stretch')
    st.subheader("Top SKU en claim")
    ts = D.top_sku_claim(fcl)
    ts["Coût"] = ts["cout"].map(lambda v: eur(v, k=False))
    st.dataframe(ts[["sku", "gamme", "usine", "defec", "Coût"]].rename(
        columns={"sku": "SKU", "gamme": "Gamme", "usine": "Usine", "defec": "Qté déf."}),
        hide_index=True, width='stretch')

st.caption("Sources : Fichier d'appro · Nouveau fichier CA Hartô · Master fichier ADV — "
           "mise à jour par dépôt des fichiers dans data/")
