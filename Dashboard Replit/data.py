"""Chargement et calcul des KPI à partir des 3 fichiers source Hartô.

Fichiers attendus (déposés dans le dossier ./data, n'importe quelle version) :
  - un fichier dont le nom contient "appro"   -> onglet "Appro"
  - un fichier dont le nom contient "CA"      -> onglet "FICHIER CA"
  - un fichier dont le nom contient "ADV"     -> onglet "CLAIMS PRODUITS"
"""
import os
import glob
import re
import warnings
import pandas as pd

warnings.simplefilter("ignore")

# ---- Exclusions : lignes non-produit à sortir des KPI ----
EXCL_GAMMES = {"FDP", "FRANCO DE PORT", "FRAIS DE PORT", "DOUANE", "SAV"}
_EXCL_RE = re.compile(r"frais de port|franco de port|frais de dossier|frais de douane|\bSAV\b", re.I)


def _excl_rows(df, use_qualif=False):
    """Masque des lignes à exclure : frais de port/dossier/douane et tout 'SAV'."""
    g = df["gamme"].astype(str).str.strip().str.upper()
    m = g.isin(EXCL_GAMMES)
    if "designation" in df:
        m = m | df["designation"].astype(str).str.contains(_EXCL_RE)
    if use_qualif and "qualif" in df:
        m = m | (df["qualif"].astype(str).str.strip().str.upper() == "SAV")
    return m


# ---- Objectifs (cibles de pilotage) ----
OBJ = {
    "claim_global": 3.0,          # %
    "claim_usine": {"MBN": 7.0, "SUNDEK": 3.0, "TIENHUNG": 3.0},  # défaut: 3 %
    "valo_stock_keur": 120.0,     # k€ (max de la fourchette)
    "valo_stock_min": 100.0,      # k€ (min de la fourchette OK 100-120)
    "mix_topbest": 50.0,          # % de la valo
    "mix_repeat": 26.0,           # % de la valo
    "rupture_topbest": 0.0,       # %
    "couverture_mois": 4.0,       # mois
}
ACTIVE_USINES = {"DOMINARI", "LUZEVA", "MBN", "SUNDEK", "TIENHUNG"}
QUALITE = ["TopBest", "Best", "Repeat+"]
NEUTRE = ["Repeat-", "New"]
NONQUALI = ["Non reconduit"]
QUALIF_ORDER = ["TopBest", "Best", "Repeat+", "Repeat-", "New", "Non reconduit"]


def _num(s):
    return pd.to_numeric(s, errors="coerce")


def canon_usine(x):
    """Clé usine canonique pour rapprocher Appro (Nouvelle usine) et claims (Fournisseur)."""
    if pd.isna(x):
        return None
    s = str(x).upper().strip()
    if "-" in s:
        s = s.split("-")[-1]
    s = re.sub(r"[^A-Z]", "", s)
    return s or None


SUPPLIER_CODE_TO_USINE = {
    "C0000299": "MBN", "FCNSUNDE": "SUNDEK", "FFRLUZEV": "LUZEVA",
    "T5782": "TIENHUNG", "FLTDOMIN": "DOMINARI", "FPTCOREP": "COREP",
    "FINMARWA": "MARWAR",
}


def usine_from_fournisseur(val):
    """Convertit un 'Fournisseur par défaut' (Listing article) en clé usine."""
    if pd.isna(val):
        return None
    s = str(val).strip()
    code = s.split(" - ")[0].strip()
    if code in SUPPLIER_CODE_TO_USINE:
        return SUPPLIER_CODE_TO_USINE[code]
    name = s.split(" - ", 1)[1] if " - " in s else s
    return canon_usine(name)


def load_listing(path):
    """SKU -> usine, depuis l'onglet 'Listing article' (col A = code, col C = fournisseur).

    Source autoritaire pour l'usine : 'Nouvelle usine' de l'Appro change quand un
    SKU bascule d'usine, ce qui fausserait le taux de claim et le rattachement CA.
    """
    la = pd.read_excel(path, sheet_name="Listing article", header=0,
                       engine="openpyxl", usecols=[0, 2])
    la.columns = ["sku", "fourn"]
    la["sku"] = la["sku"].astype(str).str.strip()
    la["usine"] = la["fourn"].apply(usine_from_fournisseur)
    return dict(zip(la["sku"], la["usine"]))


def find_file(folder, keyword):
    """Premier .xlsx du dossier dont le nom contient le mot-clé (insensible à la casse)."""
    for f in sorted(glob.glob(os.path.join(folder, "*.xlsx"))):
        name = os.path.basename(f).lower()
        if keyword.lower() in name and not name.startswith("~$"):
            return f
    return None


# ---------------------------------------------------------------- chargement
def load_appro(path):
    df = pd.read_excel(path, sheet_name="Appro", header=1, engine="openpyxl")
    df.columns = [str(c).replace("\n", " ").strip() for c in df.columns]
    keep = {
        "Nouveau SKU": "sku", "Nouvelle usine": "usine", "Gamme": "gamme",
        "Qualif": "qualif", "Vendable": "vendable", "Désignation OK": "designation",
        "Moy des ventes mensuelles": "moy_ventes", "Stock Physique": "stock_phys",
        "Stock commandé": "stock_cmd",
        "Stock dispo à ojd": "stock_dispo", "Couverture physique": "couv_sem",
        "Valo stock": "valo", "Valo stock Dispo": "valo_dispo",
        "Dernier cout de revient": "cout_revient", "valo en commande": "valo_cmd",
    }
    df = df[[c for c in keep if c in df.columns]].rename(columns=keep)
    df = df[df["sku"].notna()].copy()
    df["sku"] = df["sku"].astype(str).str.replace(r"\.0$", "", regex=True).str.strip()
    for c in ["moy_ventes", "stock_phys", "stock_cmd", "stock_dispo", "couv_sem", "valo",
              "valo_dispo", "cout_revient", "valo_cmd"]:
        if c in df:
            df[c] = _num(df[c]).fillna(0)
    df["gamme"] = df["gamme"].astype(str).str.strip().str.upper()
    df["qualif"] = df["qualif"].astype(str).str.strip()
    df["usine_key"] = df["usine"].apply(canon_usine)
    df["vendable"] = df["vendable"].apply(lambda v: str(v).lower() in ("true", "1", "oui", "vrai"))
    df = df[~_excl_rows(df, use_qualif=True)].copy()
    return df


def load_ca(path):
    cols = ["Date", "Référence", "Quantité corrigée", "CA HT produit corrigé", "Gamme", "Désignation"]
    df = pd.read_excel(path, sheet_name="FICHIER CA", header=0, engine="openpyxl", usecols=cols)
    df = df.rename(columns={"Date": "date", "Référence": "sku",
                            "Quantité corrigée": "qte", "CA HT produit corrigé": "ca",
                            "Gamme": "gamme", "Désignation": "designation"})
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["qte"] = _num(df["qte"]).fillna(0)
    df["ca"] = _num(df["ca"]).fillna(0)
    df["sku"] = df["sku"].astype(str).str.replace(r"\.0$", "", regex=True).str.strip()
    df["gamme"] = df["gamme"].astype(str).str.strip().str.upper()
    df = df[~_excl_rows(df)]
    df = df[df["date"].notna()]
    df["mois"] = df["date"].dt.to_period("M").astype(str)
    return df


def load_claims(path):
    cols = ["Mois claim", "Fournisseur", "Reference", "Gamme", "Qté defec.",
            "Coût total claim", "Catégorie principale", "Designation Française", "Action"]
    df = pd.read_excel(path, sheet_name="CLAIMS PRODUITS", header=0, engine="openpyxl", usecols=cols)
    df = df.rename(columns={"Mois claim": "date", "Fournisseur": "fournisseur",
                            "Reference": "sku", "Gamme": "gamme", "Qté defec.": "defec",
                            "Coût total claim": "cout", "Catégorie principale": "categorie",
                            "Designation Française": "designation", "Action": "action"})
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["defec"] = _num(df["defec"]).fillna(0)
    df["cout"] = _num(df["cout"]).fillna(0)
    df["sku"] = df["sku"].astype(str).str.replace(r"\.0$", "", regex=True).str.strip()
    df["gamme"] = df["gamme"].astype(str).str.strip().str.upper()
    df = df[~_excl_rows(df)]
    df["usine_key"] = df["fournisseur"].apply(canon_usine)
    df = df[df["date"].notna()]
    df["mois"] = df["date"].dt.to_period("M").astype(str)
    return df


def load_ventes(path):
    """Commandes clients depuis l'onglet 'Ventes' du fichier d'appro (≠ CA = facturé)."""
    cols = ["Créé le", "Nouveau SKU", "Qté commandée", "Total H.T.", "Gamme", "Désignation OK"]
    df = pd.read_excel(path, sheet_name="Ventes", header=0, engine="openpyxl", usecols=cols)
    df = df.rename(columns={"Créé le": "date", "Nouveau SKU": "sku",
                            "Qté commandée": "qte", "Total H.T.": "ca",
                            "Gamme": "gamme", "Désignation OK": "designation"})
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["qte"] = _num(df["qte"]).fillna(0)
    df["ca"] = _num(df["ca"]).fillna(0)
    df["sku"] = df["sku"].astype(str).str.replace(r"\.0$", "", regex=True).str.strip()
    df["gamme"] = df["gamme"].astype(str).str.strip().str.upper()
    df = df[~_excl_rows(df)]
    df = df[df["ca"] != 0]            # exclure les commandes à 0 € de CA
    df = df[df["date"].notna()]
    df["mois"] = df["date"].dt.to_period("M").astype(str)
    return df


def attach_meta(df, appro, listing_map=None):
    """Ajoute qualif (Appro) et usine (Listing article) sur un df de commandes."""
    ref = appro.set_index("sku")["qualif"]
    ref = ref[~ref.index.duplicated(keep="first")]
    df["qualif"] = df["sku"].map(ref).fillna("Non classé")
    if listing_map:
        df["usine_key"] = df["sku"].map(listing_map)
    return df


def enrich(ca, claims, appro, listing_map=None):
    """Ajoute qualif (Appro) et usine sur CA/claims via le SKU.

    L'usine fait autorité depuis le Listing article (fournisseur par défaut),
    PAS depuis 'Nouvelle usine' de l'Appro (qui change quand un SKU change d'usine).
    """
    if listing_map:
        appro["usine_key"] = appro["sku"].map(listing_map).fillna(appro["usine_key"])
    ref = appro.set_index("sku")[["usine_key", "qualif", "gamme"]]
    ref = ref[~ref.index.duplicated(keep="first")]
    ca["qualif"] = ca["sku"].map(ref["qualif"])
    claims["qualif"] = claims["sku"].map(ref["qualif"])
    if listing_map:
        ca["usine_key"] = ca["sku"].map(listing_map)
        claims["usine_key"] = claims["sku"].map(listing_map).fillna(claims["usine_key"])
    else:
        ca["usine_key"] = ca["sku"].map(ref["usine_key"])
        claims["usine_key"] = claims["usine_key"].fillna(claims["sku"].map(ref["usine_key"]))
    # claims renvoient souvent des SKU anciens absents de l'Appro courant
    claims["qualif"] = claims["qualif"].fillna("Non classé")
    return ca, claims


# ---------------------------------------------------------------- filtres
def options(appro):
    return {
        "gammes": sorted([g for g in appro["gamme"].unique() if g and g not in ("0", "NAN")]),
        "usines": sorted([u for u in appro["usine_key"].dropna().unique()
                          if u and u in ACTIVE_USINES]),
        "qualifs": [q for q in QUALIF_ORDER if q in set(appro["qualif"])],
    }


def apply_filters(df, gammes=None, usines=None, qualifs=None, date_min=None, date_max=None):
    out = df
    if gammes:
        out = out[out["gamme"].isin([g.upper() for g in gammes])]
    if usines and "usine_key" in out:
        out = out[out["usine_key"].isin(usines)]
    if qualifs and "qualif" in out:
        out = out[out["qualif"].isin(qualifs)]
    if date_min is not None and "date" in out:
        out = out[out["date"] >= pd.Timestamp(date_min)]
    if date_max is not None and "date" in out:
        out = out[out["date"] <= pd.Timestamp(date_max)]
    return out


# ---------------------------------------------------------------- KPI
def kpi_stock(appro):
    vend = appro[appro["vendable"]]
    valo = appro["valo"].sum()
    valo_dispo = appro["valo_dispo"].sum()
    # couverture moyenne globale (mois) = stock dispo / ventes mensuelles
    moy = appro["moy_ventes"].sum()
    couv_mois = (appro["stock_dispo"].sum() / moy) if moy else 0
    # rupture : vendable, dispo<=0, demande>0
    def taux_rupture(sub):
        # base = tous les SKU de la qualif (colonne Qualif), rupture = stock dispo <= 0
        base = sub
        if len(base) == 0:
            return 0.0, 0
        rup = base[base["stock_dispo"] <= 0]
        return round(len(rup) / len(base) * 100, 1), len(rup)
    rup_global, rup_n = taux_rupture(appro)
    rup_tb = taux_rupture(appro[appro["qualif"].isin(["TopBest", "Best"])])[0]
    valo_nonquali = appro[appro["qualif"].isin(NONQUALI)]["valo"].sum()
    return {
        "valo": valo, "valo_dispo": valo_dispo, "couv_mois": couv_mois,
        "rup_global": rup_global, "rup_n": rup_n, "rup_topbest": rup_tb,
        "valo_nonquali": valo_nonquali,
        "nb_refs": int(appro["sku"].nunique()),
    }


def valo_par_qualif(appro):
    g = appro.groupby("qualif")["valo_dispo"].sum()
    g = g.reindex(QUALIF_ORDER).fillna(0)
    tot = g.sum()
    return pd.DataFrame({"qualif": g.index, "valo": g.values,
                         "pct": (g.values / tot * 100) if tot else g.values})


def couverture_par_qualif(appro):
    rows = []
    for q in QUALIF_ORDER:
        sub = appro[appro["qualif"] == q]
        moy = sub["moy_ventes"].sum()
        mois = (sub["stock_dispo"].sum() / moy) if moy else 0
        rows.append({"qualif": q, "couv_sem": round(mois * 4.33, 1)})
    return pd.DataFrame(rows)


def rupture_par_qualif(appro):
    rows = []
    for q in QUALIF_ORDER:
        base = appro[appro["qualif"] == q]
        n = len(base)
        rup = len(base[base["stock_dispo"] <= 0])
        rows.append({"qualif": q, "taux": round(rup / n * 100, 1) if n else 0.0, "nb": rup})
    return pd.DataFrame(rows)


def stock_risk_table(appro, n=25):
    sub = appro[appro["vendable"]].copy()
    sub["alerte"] = "sain"
    sub.loc[sub["couv_sem"] > 17, "alerte"] = "surstock"
    sub.loc[(sub["stock_dispo"] <= 0) & (sub["moy_ventes"] > 0), "alerte"] = "rupture"
    sub["prio"] = sub["qualif"].map({"TopBest": 0, "Best": 1, "Repeat+": 2}).fillna(5)
    sub = sub.sort_values(["alerte", "prio"], key=lambda c: c if c.name != "alerte"
                          else c.map({"rupture": 0, "surstock": 1, "sain": 2}))
    return sub[["sku", "designation", "gamme", "qualif", "stock_dispo",
                "stock_phys", "couv_sem", "alerte"]].head(n)


def kpi_ventes(ca):
    return {"ca": ca["ca"].sum(), "qte": ca["qte"].sum(),
            "panier": (ca["ca"].sum() / ca["qte"].sum()) if ca["qte"].sum() else 0,
            "nb_lignes": len(ca)}


def ca_mensuel(ca):
    g = ca.groupby("mois")["ca"].sum().reset_index()
    return g.sort_values("mois")


def ca_par_gamme(ca, n=8):
    g = ca.groupby("gamme")["ca"].sum().sort_values(ascending=False).head(n).reset_index()
    return g


def top_flop(ca, n=8):
    g = ca.groupby("sku").agg(qte=("qte", "sum"), ca=("ca", "sum"),
                              gamme=("gamme", "first")).reset_index()
    g = g.sort_values("ca", ascending=False)
    return pd.concat([g.head(n), g.tail(5)])


def kpi_qualite(claims, ca):
    defec = claims["defec"].sum()
    vendus = ca["qte"].sum()
    cout = claims["cout"].sum()
    nb = len(claims)
    return {"taux": round(defec / vendus * 100, 2) if vendus else 0.0,
            "defec": int(defec), "cout": cout,
            "cout_moyen": (cout / nb) if nb else 0, "nb": nb}


def claim_par_usine(claims, ca):
    """Taux de claim par usine = qté défectueuse / qté vendue (clés usine rapprochées)."""
    defec = claims.groupby("usine_key")["defec"].sum()
    vendus = ca.dropna(subset=["usine_key"]).groupby("usine_key")["qte"].sum()
    rows = []
    for u in defec.index:
        if not u:
            continue
        v = vendus.get(u, 0)
        taux = round(defec[u] / v * 100, 2) if v else None
        obj = OBJ["claim_usine"].get(u, OBJ["claim_global"])
        rows.append({"usine": u, "defec": int(defec[u]), "vendus": int(v),
                     "taux": taux, "objectif": obj})
    df = pd.DataFrame(rows)
    return df.sort_values("defec", ascending=False)


def claim_mensuel(claims):
    g = claims.groupby("mois").agg(defec=("defec", "sum"), nb=("cout", "size"),
                                   cout=("cout", "sum")).reset_index()
    return g.sort_values("mois")


def coq_par(claims, col, n=8):
    g = claims.groupby(col)["cout"].sum()
    if col == "qualif":
        order = [q for q in QUALIF_ORDER + ["Non classé"] if q in g.index]
        g = g.reindex(order).fillna(0)
    else:
        g = g.sort_values(ascending=False).head(n)
    return g.reset_index().rename(columns={col: "cat", "cout": "cout"})


def top_sku_claim(claims, n=10):
    g = claims.groupby("sku").agg(defec=("defec", "sum"), cout=("cout", "sum"),
                                  gamme=("gamme", "first"),
                                  usine=("usine_key", "first")).reset_index()
    return g.sort_values("cout", ascending=False).head(n)
