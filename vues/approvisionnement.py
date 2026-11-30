import plotly.graph_objects as go
import streamlit as st

from lib import ui
from lib.analyse import analyse_segmentee
from lib.catalogue import TABLES
from lib.donnees import charger
from lib.style import CAT

ui.entete("🚢 Achats et import", "Commandes aux fournisseurs de composants, délais, importations et leurs frais.")
debut, fin = ui.periode()
F = {"Fournisseur": "FOURNISSEUR", "Origine": "ORIGINE", "Mode d'acheminement": "MODE"}
a = ui.filtres(ui.filtrer_periode(charger("achats"), debut, fin), {**F, "Composant": "COMPOSANT"}, "achat")
if ui.vide(a):
    st.stop()
sel = {col: st.session_state.get(f"f_achat_{col}") for col in F.values()}


def meme_filtre(df):
    for col, vals in sel.items():
        if vals and col in df.columns:
            df = df[df[col].astype(str).isin(vals)]
    return df


im = meme_filtre(ui.filtrer_periode(charger("imports"), debut, fin))
jl = meme_filtre(ui.filtrer_periode(charger("jalons"), debut, fin))
recu = a[a.STATUT == "Reçue"]

ui.tuiles([
    ("Achats", a.MONTANT_MAD.sum(), "mad"),
    ("Reçues à l'heure", recu.A_L_HEURE.mean(), "pct"),
    ("Délai médian d'achat", recu.DELAI_J.median(), "j", "De la commande fournisseur à la réception"),
    ("Frais logistiques / valeur", im.COUT_LOGISTIQUE.sum() / im.VALEUR_MAD.sum(), "pct", "(Frais d'import + camion jusqu'à l'usine) / valeur de la marchandise"),
    ("Non-conformités", a.NB_NON_CONFORMITES.sum(), "n"),
])

o1, o2, o3 = st.tabs(["Commandes d'achat", "Livraisons entrantes et frais", "Jalons d'importation"])
with o1:
    T = TABLES["achats"]
    analyse_segmentee(a, T["mesures"], T["dims"], "ach", grain=T["grain"], mesure_defaut=1)
with o2:
    st.markdown("**Frais d'import par nature et par fournisseur**")
    nat = [c for c in ["FRET_MARITIME", "ASSURANCE", "FRAIS_PORTUAIRES", "TRANSITAIRE", "DROITS_DE_DOUANE", "SURESTARIES",
                       "TRANSPORT_USINE"] if c in im.columns]
    g = im.groupby("FOURNISSEUR", observed=True)[nat].sum()
    g = g[g.sum(axis=1) > 0]
    g = g.loc[g.sum(axis=1).sort_values().index]
    fig = go.Figure()
    for i, col in enumerate(nat):
        fig.add_bar(y=g.index.astype(str), x=g[col], name=col.replace("_", " ").capitalize(), orientation="h",
                    marker=dict(color=CAT[i], line=dict(width=2, color="#fff")),
                    hovertemplate=f"{col.replace('_', ' ').capitalize()} : %{{x:,.3~s}} MAD<extra>%{{y}}</extra>")
    fig.update_layout(barmode="stack", height=320, xaxis_tickformat=",.3~s", xaxis_title="MAD")
    st.plotly_chart(fig, width="stretch")
    T = TABLES["imports"]
    analyse_segmentee(im, T["mesures"], T["dims"], "imp", grain=T["grain"])
with o3:
    T = TABLES["jalons"]
    analyse_segmentee(jl, T["mesures"], T["dims"], "jal", grain=T["grain"])
