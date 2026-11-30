"""Filtres de la barre latérale, tuiles d'indicateurs, en-têtes."""
import pandas as pd
import streamlit as st

from lib import format as F

MOIS_2026 = list(pd.date_range("2026-01-01", "2026-12-01", freq="MS"))
NOMS_MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
LIB_MOIS = [f"{NOMS_MOIS[d.month - 1]} {d.year}" for d in MOIS_2026]


def _persist(cle):
    st.session_state[f"_{cle}"] = st.session_state[cle]


def periode() -> tuple[pd.Timestamp, pd.Timestamp]:
    """Sélecteur de période commun à toutes les pages (mémorisé entre les pages).
    Les options sont des libellés texte : le curseur du navigateur ne gère pas les dates."""
    defaut = st.session_state.get("_periode", (LIB_MOIS[0], LIB_MOIS[-1]))
    val = st.sidebar.select_slider("Période", options=LIB_MOIS, value=defaut, key="periode",
                                   on_change=_persist, args=("periode",))
    debut, fin = val if isinstance(val, (tuple, list)) and len(val) == 2 else (val, val)
    return MOIS_2026[LIB_MOIS.index(debut)], MOIS_2026[LIB_MOIS.index(fin)] + pd.offsets.MonthEnd(0)


def filtrer_periode(df: pd.DataFrame, debut, fin, col="DATE") -> pd.DataFrame:
    return df[(df[col] >= debut) & (df[col] <= fin)]


def filtres(df: pd.DataFrame, dims: dict[str, str], cle: str) -> pd.DataFrame:
    """Filtres multi-sélection dans la barre latérale (vide = tout)."""
    st.sidebar.markdown("**Filtres**")
    for lib, col in dims.items():
        if col not in df.columns:
            continue
        vals = sorted(df[col].dropna().astype(str).unique())
        if len(vals) < 2:
            continue
        k = f"f_{cle}_{col}"
        defaut = [v for v in st.session_state.get(f"_{k}", []) if v in vals]
        choix = st.sidebar.multiselect(lib, vals, default=defaut, key=k, placeholder="Tous",
                                       on_change=_persist, args=(k,))
        if choix:
            df = df[df[col].astype(str).isin(choix)]
    return df


def entete(titre: str, sous_titre: str = ""):
    st.title(titre)
    if sous_titre:
        st.caption(sous_titre)


def tuiles(items: list[tuple]):
    """items : (libellé, valeur, format, aide facultative)."""
    cols = st.columns(len(items))
    for c, it in zip(cols, items):
        lib, val, fmt = it[:3]
        aide = it[3] if len(it) > 3 else None
        if fmt == "mad":  # l'unité passe dans le libellé pour que le chiffre tienne dans la tuile
            lib, txt = f"{lib} (MAD)", F.compact(val)
        else:
            txt = F.valeur(val, fmt)
        with c.container(border=True):
            st.metric(lib, txt, help=aide)


def vide(df) -> bool:
    if df.empty:
        st.warning("Aucune donnée ne correspond aux filtres choisis.")
        return True
    return False
