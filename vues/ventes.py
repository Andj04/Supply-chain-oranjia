import numpy as np
import plotly.graph_objects as go
import streamlit as st

from lib import format as F
from lib import ui
from lib.analyse import analyse_segmentee
from lib.catalogue import CLIENT, PRODUIT, TABLES
from lib.donnees import charger
from lib.style import CAT, INK2

T = TABLES["ventes"]
ui.entete("💰 Ventes", "Postes de factures, d'avoirs sur retour et de rémunération des distributeurs.")
debut, fin = ui.periode()
v = ui.filtrer_periode(charger("ventes"), debut, fin)
v = ui.filtres(v, {**CLIENT, **PRODUIT, "Type de document": "TYPE_DOC"}, "ventes")
if ui.vide(v):
    st.stop()
fac = v[v.TYPE_DOC == "Facture"]

ui.tuiles([
    ("CA net", v.CA_NET.sum(), "mad"),
    ("Unités vendues", fac.QTE.sum(), "u"),
    ("Prix net moyen / unité", fac.CA_NET.sum() / fac.QTE.sum(), "dec", "CA net des factures / unités facturées (MAD)"),
    ("Remises / CA brut", (fac.CA_BRUT - fac.CA_NET).sum() / fac.CA_BRUT.sum(), "pct"),
    ("Factures", fac.FACTURE.nunique(), "n"),
])

g1, g2 = st.columns(2)
with g1:
    st.markdown("**Du tarif au CA net : cascade des remises**")
    etapes = [("CA brut (tarif)", fac.CA_BRUT.sum()), ("Remise contractuelle", -fac.REMISE_CONTRAT.sum()),
              ("Remise promotionnelle", -fac.REMISE_PROMO.sum()), ("Remise distributeurs", -fac.REMISE_DISTRI.sum()),
              ("Contribution plateforme", -fac.CONTRIB_PLATEFORME.sum()),
              ("Avoirs retours", v[v.TYPE_DOC == "Avoir retour"].CA_NET.sum()),
              ("Rémunération distributeurs", v[v.TYPE_DOC == "Rémunération distributeur"].CA_NET.sum())]
    etapes = [e for e in etapes if abs(e[1]) > 0]
    fig = go.Figure(go.Waterfall(
        x=[e[0] for e in etapes] + ["CA net"], y=[e[1] for e in etapes] + [0],
        measure=["absolute"] + ["relative"] * (len(etapes) - 1) + ["total"],
        text=[F.compact(e[1]) for e in etapes] + [F.compact(v.CA_NET.sum())], textposition="outside", cliponaxis=False,
        increasing=dict(marker_color=CAT[0]), decreasing=dict(marker_color=CAT[7]), totals=dict(marker_color=CAT[0]),
        connector=dict(line=dict(color=INK2, width=1, dash="dot")),
        hovertemplate="%{x} : %{y:,.0f} MAD<extra></extra>"))
    fig.update_layout(height=400, yaxis=dict(tickformat=",.3~s", range=[0, fac.CA_BRUT.sum() * 1.12]), showlegend=False,
                      margin=dict(t=30))
    st.plotly_chart(fig, width="stretch")
with g2:
    st.markdown("**Concentration du CA par client donneur d'ordre**")
    ca = v.groupby("DONNEUR_ORDRE", observed=True).CA_NET.sum().sort_values(ascending=False)
    ca = ca[ca > 0]
    cum = ca.cumsum() / ca.sum()
    x = np.arange(1, len(ca) + 1) / len(ca)
    n80 = int((cum < 0.8).sum() + 1)
    fig = go.Figure(go.Scatter(x=x, y=cum.values, mode="lines", line=dict(color=CAT[0], width=2),
                               hovertemplate="%{x:.0%} des clients<br>%{y:.1%} du CA<extra></extra>"))
    fig.add_hline(y=0.8, line=dict(color=INK2, width=1, dash="dot"))
    fig.update_layout(height=380, xaxis=dict(tickformat=".0%", title="Part des clients (du plus gros au plus petit)"),
                      yaxis=dict(tickformat=".0%", title="Part cumulée du CA", range=[0, 1.02]), margin=dict(t=30))
    st.plotly_chart(fig, width="stretch")
    st.caption(f"{n80} donneurs d'ordre sur {len(ca)} ({n80 / len(ca):.0%}) font 80 % du CA. "
               "Les 6 centrales GMS comptent chacune pour un seul donneur d'ordre.")

st.divider()
st.subheader("Analyse segmentée")
analyse_segmentee(v, T["mesures"], T["dims"], "ventes", grain=T["grain"])
