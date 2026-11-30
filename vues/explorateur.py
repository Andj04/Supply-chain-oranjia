import pandas as pd
import streamlit as st

from lib import ui
from lib.analyse import analyse_segmentee
from lib.catalogue import TABLES, Mesure
from lib.donnees import charger

ui.entete("🔎 Explorateur libre", "Choisissez une table, puis n'importe quel indicateur et n'importe quel axe de découpage.")
debut, fin = ui.periode()
noms = {v["titre"]: k for k, v in TABLES.items()}
table = noms[st.selectbox("Table", list(noms), key="exp_table")]
T = TABLES[table]
df = ui.filtrer_periode(charger(table), debut, fin)

# Indicateurs du catalogue + toute autre colonne numérique ; axes du catalogue + toute colonne texte peu variée
connues = {m.col for m in T["mesures"]}
autres = [Mesure(c.replace("_", " ").capitalize(), c, "dec", "mesure") for c in df.select_dtypes("number").columns
          if c not in connues and not c.startswith("_")]
dims = dict(T["dims"])
for c in df.columns:
    if c not in dims.values() and (isinstance(df[c].dtype, pd.CategoricalDtype) or df[c].dtype == object) and 1 < df[c].nunique() <= 200:
        dims[c.replace("_", " ").capitalize()] = c

df = ui.filtres(df, {k: v for k, v in dims.items() if v != "MOIS" and df[v].nunique() <= 60}, f"exp_{table}")
if ui.vide(df):
    st.stop()
st.caption(f"{ui.F.nombre(len(df))} lignes · 1 ligne = 1 {T['grain']}")
analyse_segmentee(df, T["mesures"] + autres, dims, f"exp_{table}", grain=T["grain"])
with st.expander("Voir les données (500 premières lignes)"):
    st.dataframe(df.drop(columns=[c for c in df.columns if c.startswith("_")]).head(500), width="stretch")
