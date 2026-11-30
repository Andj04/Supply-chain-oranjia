import plotly.graph_objects as go
import streamlit as st

from lib import ui
from lib.analyse import analyse_segmentee
from lib.catalogue import CLIENT, TABLES
from lib.donnees import charger
from lib.style import CAT

ui.entete("🚚 Transport", "Coûts, remplissage des véhicules, coût par client et attente au déchargement.")
debut, fin = ui.periode()
FT = {"Type de transport": "TYPE_TRANSPORT", "Transporteur": "TRANSPORTEUR", "Véhicule": "VEHICULE"}
t = ui.filtres(ui.filtrer_periode(charger("transports"), debut, fin), {**FT, "Destination": "DESTINATION"}, "transport")
if ui.vide(t):
    st.stop()
sel = {col: st.session_state.get(f"f_transport_{col}") for col in FT.values()}


def meme_filtre(df):
    for col, vals in sel.items():
        if vals and col in df.columns:
            df = df[df[col].astype(str).isin(vals)]
    return df


lv = meme_filtre(ui.filtrer_periode(charger("livraisons"), debut, fin))
ar = meme_filtre(ui.filtrer_periode(charger("arrets"), debut, fin))
pay = t[t.COUT.notna()]

ui.tuiles([
    ("Coût transport", pay.COUT.sum(), "mad"),
    ("Transports", len(t), "n"),
    ("Coût / palette (pondéré)", pay.COUT.sum() / pay.PALETTES.sum(), "dec", "MAD par palette transportée"),
    ("Remplissage palettes", t.PALETTES[t.TAUX_REMPL_PAL.notna()].sum() / t._CAP_PAL.sum(), "pct", "Hors groupage et conteneurs"),
    ("Transport aval / CA", lv.COUT_TRANSPORT.sum() / lv.CA_FACTURE.sum(), "pct", "Livraisons clients uniquement"),
])

o1, o2, o3 = st.tabs(["Transports", "Coût par client", "Arrêts et attente"])
with o1:
    st.markdown("**Composition du coût par type de transport**")
    comp = {"Forfait tournée": "C_FORFAIT_TOURNEE", "Kilomètres": "C_KILOMETRES", "Arrêts supplémentaires": "C_ARRETS_SUPP",
            "Forfait spot": "C_FORFAIT_SPOT", "Groupage": "C_GROUPAGE"}
    g = pay.groupby("TYPE_TRANSPORT", observed=True)[list(comp.values())].sum()
    g = g.loc[g.sum(axis=1).sort_values().index]
    fig = go.Figure()
    for i, (lib, col) in enumerate(comp.items()):
        if g[col].sum() > 0:
            fig.add_bar(y=g.index.astype(str), x=g[col], name=lib, orientation="h",
                        marker=dict(color=CAT[i], line=dict(width=2, color="#fff")),
                        hovertemplate=f"{lib} : %{{x:,.3~s}} MAD<extra>%{{y}}</extra>")
    fig.update_layout(barmode="stack", height=320, xaxis_tickformat=",.3~s", xaxis_title="MAD")
    st.plotly_chart(fig, width="stretch")
    T = TABLES["transports"]
    analyse_segmentee(t, T["mesures"], T["dims"], "tr", grain=T["grain"], mesure_defaut=1)

with o2:
    st.caption("Le coût de chaque camion est réparti entre ses livraisons au prorata des palettes. "
               "On voit ainsi combien coûte la livraison de chaque segment de clients.")
    T = TABLES["livraisons"]
    analyse_segmentee(lv, T["mesures"], T["dims"], "trcli", grain=T["grain"], mesure_defaut=2, dim_defaut=1)

with o3:
    ui.tuiles([("Attente médiane", ar.ATTENTE_H.median(), "h"), ("Attente P90", ar.ATTENTE_H.quantile(0.9), "h"),
               ("Attente cumulée", ar.ATTENTE_H.sum(), "h"), ("Arrêts", len(ar), "n")])
    T = TABLES["arrets"]
    analyse_segmentee(ar, T["mesures"], T["dims"], "arr", grain=T["grain"], dim_defaut=2)
