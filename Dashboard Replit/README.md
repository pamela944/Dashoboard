# Dashboard KPI Produit Hartô

Dashboard interactif Stock · Ventes · Qualité, branché sur 3 fichiers Excel.

## Mettre en place sur Replit

1. Sur replit.com : **Create Repl → Import** (ou glisser ce dossier dans un Repl Python).
2. Replit installe les dépendances de `requirements.txt` automatiquement.
3. Clique sur **Run** → le dashboard s'ouvre dans l'onglet Webview.

## Lancer en local

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Mettre à jour les données (chaque semaine / mois)

Déposer les **3 derniers exports** dans le dossier `data/`. Le nom du fichier doit contenir :

| Fichier source            | Mot-clé dans le nom | Onglet lu          |
|---------------------------|---------------------|--------------------|
| Fichier d'appro           | `appro`             | `Appro`            |
| Nouveau fichier CA Hartô  | `CA`                | `FICHIER CA`       |
| Master fichier ADV        | `ADV`               | `CLAIMS PRODUITS`  |

Puis recharger la page (le cache se met à jour automatiquement à chaque
changement de fichier). On peut aussi charger les fichiers directement depuis
la barre latérale (**📁 Fichiers source**).

## KPI calculés

- **Stock** (depuis Appro, stock *dispo* hors réservé) : valo dispo par cycle de
  vie, couverture par cycle de vie, taux de rupture par cycle de vie (+ nb réfs),
  valo non-quali, table couverture & risque par SKU.
- **Ventes** (depuis Fichier CA) : CA HT mensuel, CA par gamme, top/flop produits.
- **Qualité** (Master ADV + CA) : taux de claim global et par usine vs objectifs,
  coût de non-qualité par cycle de vie et par gamme, évolution mensuelle.

Objectifs paramétrables dans `data.py` (dictionnaire `OBJ`).

## Limites connues

- Les claims référencent parfois des SKU anciens absents de l'Appro courant :
  ces lignes sont classées **Non classé** pour le COQ par cycle de vie.
- Le **taux de claim par usine** rapproche les clés usine (Appro) et fournisseur
  (claims) ; le dénominateur (qté vendue par usine) dépend de la couverture
  SKU→usine de l'Appro.
