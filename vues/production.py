import plotly.graph_objects as go
import streamlit as st

from lib import ui
from lib.analyse import analyse_segmentee
from lib.catalogue import TABLES
from lib.donnees import charger
from lib.style import CAT

ui.entete("🏭 Production", "Ordres de fabrication des lignes brique et PET : rebut, cadence, temps perdus, arrêts.")
debut, fin = ui.periode()
p = ui.filtres(ui.filtrer_periode(charger("production"), debut, fin),
               {"Ligne": "LIGNE", "Saveur": "SAVEUR", "Format": "FORMAT"}, "prod")
if ui.vide(p):
    st.stop()
al = ui.filtrer_periode(charger("arrets_ligne"), debut, fin)
for col in ("LIGNE", "SAVEUR", "FORMAT"):
    if st.session_state.get(f"f_prod_{col}"):
        al = al[al[col].astype(str).isin(st.session_state[f"f_prod_{col}"])]

ui.tuiles([
    ("Unités bonnes", p.QTE_BONNE.sum(), "u"),
    ("Taux de rebut", p.QTE_REBUT.sum() / p.QTE_PRODUITE.sum(), "pct"),
    ("Cadence (u bonnes / h)", p.QTE_BONNE.sum() / p.H_PRODUCTION.sum(), "n"),
    ("Temps productif", p.H_PRODUCTION.sum() / p.H_TOTAL.sum(), "pct", "Heures de production / (production + changements + arrêts composants)"),
    ("Ordres avec heures sup.", (p.HEURES_SUP == "Oui").mean(), "pct"),
])

st.markdown("**Où passent les heures de ligne**")
h = p.groupby("LIGNE", observed=True)[["H_PRODUCTION", "H_CHANGEMENT", "H_ARRET_COMPOSANT"]].sum()
fig = go.Figure()
for i, (col, lib) in enumerate([("H_PRODUCTION", "Production"), ("H_CHANGEMENT", "Changement de série"),
                                ("H_ARRET_COMPOSANT", "Arrêt faute de composant")]):
    fig.add_bar(y=h.index.astype(str), x=h[col], name=lib, orientation="h", marker=dict(color=CAT[i], line=dict(width=2, color="#fff")),
                hovertemplate=f"{lib} : %{{x:,.0f}} h<extra>%{{y}}</extra>")
fig.update_layout(barmode="stack", height=200, xaxis_title="heures")
st.plotly_chart(fig, width="stretch")

o1, o2 = st.tabs(["Ordres de fabrication", "Arrêts de ligne"])
with o1:
    T = TABLES["production"]
    analyse_segmentee(p, T["mesures"], T["dims"], "of", grain=T["grain"], dim_defaut=1)
with o2:
    T = TABLES["arrets_ligne"]
    analyse_segmentee(al, T["mesures"], T["dims"], "al", grain=T["grain"])
