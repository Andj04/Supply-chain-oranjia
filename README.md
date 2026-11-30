# Oranjia · Tableau de bord supply chain 2026

Outil de visualisation interactif (Streamlit) construit sur les extractions SAP 2026 d'Oranjia, entreprise fictive
de jus d'orange : usine de Béni Mellal, plateforme de Casablanca, livraisons aux magasins de grande distribution,
aux distributeurs et aux grossistes.

Chaque indicateur peut être lu **par segment** (canal, enseigne, région, client, produit, saveur, format,
transporteur, véhicule, fournisseur, ligne de production, mois…), et pas seulement en moyenne : total, part,
moyenne, médiane, percentiles P10 / P25 / P75 / P90, écart-type, ratio pondéré, distribution, évolution mensuelle,
croisement de deux axes.

## Pages

| Page | Contenu |
|---|---|
| Vue d'ensemble | Indicateurs clés, CA mensuel par canal, OTIF et coût de transport par type de client |
| Ventes | Cascade tarif → remises → CA net, concentration du CA, analyse par client et produit |
| Service client | OTIF, ponctualité, complétude, ruptures par produit, fraîcheur (DLC restante), retours |
| Transport | Coût par palette / km / tonne / unité, remplissage, coût de transport par client, attente au déchargement |
| Paiements clients | Délais et retards de paiement, balance âgée de l'encours |
| Achats et import | Délais fournisseurs, ponctualité, frais d'import, jalons d'importation |
| Production | Rebut, cadence, temps productif, arrêts de ligne |
| Stocks | Évolution journalière, couverture, fraîcheur des lots, pertes et écarts |
| Explorateur libre | N'importe quel indicateur de n'importe quelle table, avec n'importe quel découpage |

## Lancer en local

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Déployer sur Streamlit Community Cloud

1. share.streamlit.io → **Create app** → choisir ce dépôt, branche `main`.
2. Fichier principal : `app.py`.
3. Déployer. Les données de l'application (`data/*.parquet`, environ 12 Mo) sont versionnées : aucun secret ni base externe n'est nécessaire.

## Chaîne de données

```
Extractions SAP (CSV, non versionnées)
  └─ scripts/01_profilage.py       contrôle qualité : clés, vides, formats, codes
  └─ scripts/02_nettoyage.py       typage, référentiels reconstitués (clients, articles, fournisseurs,
  │                                transporteurs), signalements → donnees_propres/ (non versionné)
  └─ scripts/03_preparation_app.py tables par thème, au grain le plus fin, avec leurs segments → data/
```

Pour régénérer `data/` : placer le dossier `Oranjia_2026_data_SAP/` (CSV + lexique) à la racine du dépôt ou
dans le dossier parent (ou indiquer son chemin dans la variable `ORANJIA_SAP`), puis :

```bash
cd scripts
python 02_nettoyage.py
python 03_preparation_app.py
```

## Définitions principales

- **CA net** : hors TVA, après remises contractuelles, promotionnelles et distributeurs et après contribution plateforme ;
  avoirs sur retour et rémunération des distributeurs en négatif.
- **OTIF** : commande reçue au plus tard à la date souhaitée par le client et livrée en totalité.
- **Taux de service** : unités livrées / unités commandées.
- **Coût de transport par livraison** : coût du camion réparti entre ses livraisons au prorata des palettes.
- **Couverture de stock** : stock du jour / sorties moyennes des 30 derniers jours.
- **Ratio pondéré ou moyenne ?** Le ratio pondéré (coût total ÷ palettes totales) reflète le poids réel de chaque
  transport ; la moyenne des ratios donne le même poids à un petit envoi qu'à un camion complet.

Données entièrement fictives et simulées. Les enseignes réelles citées le sont pour le réalisme du cas ;
volumes, conditions et montants sont inventés.
