"""
Catalogue des indicateurs et des axes de segmentation, par table.

Types d'indicateurs :
- somme   : additif (CA, quantités, coûts). Statistique par défaut : total ; on peut voir la moyenne,
            la médiane et les percentiles par ligne (par facture, par transport...).
- mesure  : grandeur par ligne (délai, coût unitaire...). Par défaut : médiane.
- ratio   : quotient de deux sommes (taux de service = livré / commandé). Par défaut : ratio pondéré.
- taux    : indicateur 0/1 (à l'heure, OTIF...). Par défaut : taux = proportion de 1.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Mesure:
    label: str
    col: str
    fmt: str = "dec"          # mad, pct, j, h, km, kg, n, u, dec
    kind: str = "mesure"      # somme, mesure, ratio, taux
    num: str | None = None    # pour un ratio
    den: str | None = None
    aide: str = ""


M = Mesure

# Axes de segmentation communs
CLIENT = {"Canal": "CANAL", "Type de client": "TYPE_CLIENT", "Enseigne": "ENSEIGNE", "Région": "REGION",
          "Ville": "VILLE", "Client": "CLIENT"}
PRODUIT = {"Produit": "PRODUIT", "Saveur": "SAVEUR", "Format": "FORMAT", "Emballage": "EMBALLAGE"}
TEMPS = {"Mois": "MOIS"}

TABLES = {
    "ventes": dict(
        titre="Ventes (postes de facture)",
        grain="poste de facture",
        mesures=[
            M("Chiffre d'affaires net", "CA_NET", "mad", "somme", aide="Hors TVA, après remises et contribution plateforme. Avoirs en négatif."),
            M("Chiffre d'affaires brut (tarif)", "CA_BRUT", "mad", "somme"),
            M("Unités vendues", "QTE", "u", "somme"),
            M("Volume (litres)", "VOLUME_L", "n", "somme"),
            M("Prix net unitaire", "PRIX_NET_U", "dec", "ratio", num="CA_NET", den="QTE", aide="MAD par unité. Ratio pondéré = CA net / unités."),
            M("Taux de remise global", "TAUX_REMISE", "pct", "ratio", num="_REMISES", den="CA_BRUT",
              aide="(remise contractuelle + promo + remise distributeur + contribution plateforme) / CA brut"),
            M("Remise promotionnelle", "REMISE_PROMO", "mad", "somme"),
            M("Contribution plateforme", "CONTRIB_PLATEFORME", "mad", "somme"),
        ],
        dims={**CLIENT, **PRODUIT, "Promotion": "PROMO", "Type de document": "TYPE_DOC", **TEMPS},
    ),
    "commandes": dict(
        titre="Commandes clients",
        grain="commande",
        mesures=[
            M("OTIF (à l'heure et complète)", "OTIF", "pct", "taux", aide="Commande reçue au plus tard à la date souhaitée ET livrée en totalité."),
            M("Livrée à l'heure", "A_L_HEURE", "pct", "taux", aide="Date de réception ≤ date de livraison souhaitée par le client."),
            M("Livrée complète", "COMPLETE", "pct", "taux"),
            M("Taux de service (quantités)", "TAUX_SERVICE", "pct", "ratio", num="QTE_LIV", den="QTE_CMD", aide="Unités livrées / unités commandées."),
            M("Délai commande → réception", "DELAI_J", "j"),
            M("Écart à la date souhaitée", "RETARD_J", "j", aide="Négatif = en avance, positif = en retard."),
            M("Montant de la commande", "NETWR", "mad", "somme"),
            M("Unités commandées", "QTE_CMD", "u", "somme"),
            M("Nombre de postes", "NB_POSTES", "n"),
        ],
        dims={**CLIENT, "Type de commande": "TYPE_CMD", "Taille de commande": "NIVEAU_CMD", "Statut délai": "STATUT_DELAI", **TEMPS},
    ),
    "postes_commande": dict(
        titre="Postes de commande (ruptures)",
        grain="poste de commande",
        mesures=[
            M("Taux de service (quantités)", "TAUX_SERVICE", "pct", "ratio", num="QTE_LIV", den="QTE_CMD"),
            M("Postes en rupture", "RUPTURE", "pct", "taux", aide="Part des postes livrés partiellement ou pas du tout."),
            M("Unités manquantes", "QTE_MANQUANTE", "u", "somme"),
            M("Unités commandées", "QTE_CMD", "u", "somme"),
        ],
        dims={**PRODUIT, **CLIENT, **TEMPS},
    ),
    "livraisons": dict(
        titre="Livraisons clients",
        grain="livraison",
        mesures=[
            M("Coût de transport alloué", "COUT_TRANSPORT", "mad", "somme", aide="Coût du camion réparti entre ses livraisons au prorata des palettes."),
            M("Coût de transport par unité", "COUT_UNITE", "dec", "ratio", num="COUT_TRANSPORT", den="UNITES"),
            M("Coût de transport en % du CA", "COUT_PCT_CA", "pct", "ratio", num="COUT_TRANSPORT", den="CA_FACTURE"),
            M("DLC restante à la réception", "DLC_RESTANTE_J", "j", aide="Jours restants avant la date limite de consommation, moyenne pondérée par les unités."),
            M("Livrée à l'heure", "A_L_HEURE", "pct", "taux"),
            M("Écart à la date prévue", "RETARD_J", "j"),
            M("Transit (expédition → réception)", "TRANSIT_J", "j"),
            M("Palettes", "PALETTES", "dec", "somme"),
            M("Unités livrées", "UNITES", "u", "somme"),
        ],
        dims={**CLIENT, "Type de transport": "TYPE_TRANSPORT", "Transporteur": "TRANSPORTEUR", "Véhicule": "VEHICULE", **TEMPS},
    ),
    "retours": dict(
        titre="Retours clients",
        grain="poste de retour",
        mesures=[
            M("Unités retournées", "QTE", "u", "somme"),
            M("Montant retourné", "MONTANT", "mad", "somme"),
            M("Jours entre livraison et retour", "JOURS_APRES_LIVRAISON", "j"),
        ],
        dims={"Motif": "MOTIF", "Décision": "DECISION", **CLIENT, **PRODUIT, **TEMPS},
    ),
    "transports": dict(
        titre="Transports",
        grain="transport (camion ou envoi)",
        mesures=[
            M("Coût du transport", "COUT", "mad", "somme"),
            M("Coût par palette", "COUT_PALETTE", "dec", "ratio", num="COUT", den="PALETTES"),
            M("Coût par km", "COUT_KM", "dec", "ratio", num="COUT", den="DISTANCE_KM"),
            M("Coût par tonne", "COUT_TONNE", "dec", "ratio", num="COUT", den="_TONNES"),
            M("Coût par unité transportée", "COUT_UNITE", "dec", "ratio", num="COUT", den="UNITES"),
            M("Remplissage (palettes)", "TAUX_REMPL_PAL", "pct", "ratio", num="PALETTES", den="_CAP_PAL",
              aide="Palettes chargées / capacité du véhicule. Non applicable au groupage et aux conteneurs."),
            M("Remplissage (poids)", "TAUX_REMPL_POIDS", "pct"),
            M("En surcharge de poids", "SURCHARGE", "pct", "taux"),
            M("Distance", "DISTANCE_KM", "km"),
            M("Arrêts par tournée", "NB_ARRETS", "n"),
            M("Attente cumulée chez les clients", "ATTENTE_H", "h"),
            M("Palettes", "PALETTES", "dec", "somme"),
        ],
        dims={"Type de transport": "TYPE_TRANSPORT", "Transporteur": "TRANSPORTEUR", "Véhicule": "VEHICULE",
              "Destination": "DESTINATION", "Payé par": "PAYE_PAR", **TEMPS},
    ),
    "arrets": dict(
        titre="Arrêts chez les clients",
        grain="arrêt",
        mesures=[
            M("Attente avant déchargement", "ATTENTE_H", "h"),
            M("Heure d'arrivée", "HEURE_ARRIVEE", "h"),
        ],
        dims={**CLIENT, "Type de transport": "TYPE_TRANSPORT", "Transporteur": "TRANSPORTEUR", "Rang de l'arrêt": "RANG_ARRET",
              "Tranche horaire": "TRANCHE_HORAIRE", **TEMPS},
    ),
    "achats": dict(
        titre="Commandes d'achat",
        grain="poste de commande d'achat",
        mesures=[
            M("Montant (MAD)", "MONTANT_MAD", "mad", "somme"),
            M("Délai commande → réception", "DELAI_J", "j"),
            M("Écart à la date promise", "RETARD_J", "j"),
            M("Reçue à l'heure", "A_L_HEURE", "pct", "taux"),
            M("Taux de quantité reçue", "TAUX_RECU", "pct", "ratio", num="QTE_RECUE", den="QTE_CMD"),
            M("Non-conformités", "NB_NON_CONFORMITES", "n", "somme"),
        ],
        dims={"Fournisseur": "FOURNISSEUR", "Composant": "COMPOSANT", "Origine": "ORIGINE", "Incoterm": "INCOTERM",
              "Mode d'acheminement": "MODE", "Devise": "DEVISE", "Statut": "STATUT", **TEMPS},
    ),
    "imports": dict(
        titre="Livraisons entrantes",
        grain="livraison entrante",
        mesures=[
            M("Délai porte-à-porte", "DELAI_PORTE_A_PORTE_J", "j", aide="Du départ fournisseur à l'arrivée à l'usine."),
            M("Retard à l'arrivée usine", "RETARD_J", "j"),
            M("Coût logistique / valeur marchandise", "TAUX_FRAIS", "pct", "ratio", num="COUT_LOGISTIQUE", den="VALEUR_MAD",
              aide="(frais d'import + camion jusqu'à l'usine) / valeur de la marchandise."),
            M("Coût logistique total", "COUT_LOGISTIQUE", "mad", "somme"),
            M("Frais d'import", "FRAIS_IMPORT", "mad", "somme"),
            M("Valeur de la marchandise", "VALEUR_MAD", "mad", "somme"),
            M("Surestaries", "SURESTARIES", "pct", "taux"),
        ],
        dims={"Fournisseur": "FOURNISSEUR", "Mode d'acheminement": "MODE", "Origine": "ORIGINE", **TEMPS},
    ),
    "jalons": dict(
        titre="Jalons d'importation",
        grain="jalon",
        mesures=[M("Retard au jalon", "RETARD_J", "j"), M("Durée de l'étape", "DUREE_ETAPE_J", "j")],
        dims={"Jalon": "JALON", "Fournisseur": "FOURNISSEUR", "Mode d'acheminement": "MODE", **TEMPS},
    ),
    "production": dict(
        titre="Ordres de fabrication",
        grain="ordre de fabrication",
        mesures=[
            M("Taux de rebut", "TAUX_REBUT", "pct", "ratio", num="QTE_REBUT", den="QTE_PRODUITE"),
            M("Cadence (unités bonnes / heure)", "CADENCE_U_H", "n", "ratio", num="QTE_BONNE", den="H_PRODUCTION"),
            M("Atteinte du plan", "ATTEINTE_PLAN", "pct", "ratio", num="QTE_PRODUITE", den="QTE_PLANIFIEE"),
            M("Part du temps productif", "TAUX_PRODUCTIF", "pct", "ratio", num="H_PRODUCTION", den="H_TOTAL"),
            M("Heures de changement de série", "H_CHANGEMENT", "h"),
            M("Arrêts par ordre", "NB_ARRETS", "n"),
            M("Unités bonnes", "QTE_BONNE", "u", "somme"),
            M("Unités rebutées", "QTE_REBUT", "u", "somme"),
        ],
        dims={"Ligne": "LIGNE", **PRODUIT, "Heures sup.": "HEURES_SUP", "Taille de lot": "TAILLE_LOT", **TEMPS},
    ),
    "arrets_ligne": dict(
        titre="Arrêts de ligne",
        grain="arrêt",
        mesures=[M("Durée de l'arrêt", "DUREE_H", "h"), M("Heures d'arrêt (total)", "DUREE_H", "h", "somme")],
        dims={"Motif": "MOTIF", "Ligne": "LIGNE", "Saveur": "SAVEUR", "Format": "FORMAT", **TEMPS},
    ),
    "stocks": dict(
        titre="Stocks journaliers",
        grain="article × magasin × jour",
        mesures=[
            M("Stock (unités)", "STOCK", "n", aide="Niveau quotidien : la distribution décrit les niveaux observés sur la période."),
            M("Couverture (jours)", "COUVERTURE_J", "j", aide="Stock / sorties moyennes des 30 derniers jours."),
            M("Valeur du stock", "VALEUR_MAD", "mad"),
            M("Sorties journalières", "SORTIES", "n"),
        ],
        dims={"Article": "ARTICLE", "Magasin": "MAGASIN", "Type d'article": "TYPE_ARTICLE", "Saveur": "SAVEUR",
              "Format": "FORMAT", **TEMPS},
    ),
    "pertes_stock": dict(
        titre="Pertes et écarts de stock",
        grain="mouvement",
        mesures=[M("Quantité (signée)", "QTE", "n", "somme"), M("Valeur (signée)", "VALEUR_MAD", "mad", "somme")],
        dims={"Mouvement": "MOUVEMENT", "Motif": "MOTIF", "Article": "ARTICLE", "Magasin": "MAGASIN",
              "Type d'article": "TYPE_ARTICLE", **TEMPS},
    ),
    "paiements": dict(
        titre="Paiements clients",
        grain="facture",
        mesures=[
            M("Montant TTC", "MONTANT_TTC", "mad", "somme"),
            M("Délai de paiement", "DELAI_PAIEMENT_J", "j", aide="De la facture à l'encaissement (factures payées)."),
            M("Retard par rapport à l'échéance", "RETARD_J", "j", aide="Factures payées : paiement − échéance. Ouvertes : 31/12 − échéance."),
            M("Payée en retard", "PAYE_EN_RETARD", "pct", "taux"),
        ],
        dims={"Type de client": "TYPE_CLIENT", "Enseigne": "ENSEIGNE", "Région": "REGION", "Client": "CLIENT",
              "Condition de paiement": "CONDITION", "Statut": "STATUT", "Tranche de retard": "TRANCHE_RETARD", **TEMPS},
    ),
}

# Colonnes calculées à la volée pour certains ratios
CALCULEES = {
    "ventes": {"_REMISES": lambda d: d.REMISE_CONTRAT + d.REMISE_PROMO + d.REMISE_DISTRI + d.CONTRIB_PLATEFORME},
    "transports": {"_TONNES": lambda d: d.POIDS_KG / 1000,
                   "_CAP_PAL": lambda d: (d.PALETTES / d.TAUX_REMPL_PAL).where(d.TAUX_REMPL_PAL.notna())},
}
