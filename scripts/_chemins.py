"""Emplacements des données. Les extractions SAP brutes ne sont pas versionnées (trop lourdes) :
le script les cherche dans le dépôt, puis dans le dossier parent, ou dans la variable ORANJIA_SAP."""
import os
from pathlib import Path

DEPOT = Path(__file__).resolve().parents[1]
_candidats = [Path(os.environ["ORANJIA_SAP"])] if "ORANJIA_SAP" in os.environ else []
_candidats += [DEPOT / "Oranjia_2026_data_SAP", DEPOT.parent / "Oranjia_2026_data_SAP"]
BRUT = next((c for c in _candidats if (c / "extractions_csv").exists()), _candidats[-1])

SRC = BRUT / "extractions_csv"
LEX = BRUT / "Oranjia_2026_lexique_SAP.xlsx"
PROPRES = DEPOT / "donnees_propres"   # sortie du nettoyage (non versionnée)
APP = DEPOT / "data"                  # tables prêtes pour l'application (versionnées)
