import plotly.graph_objects as go
import streamlit as st

from lib import ui
from lib.analyse import analyse_segmentee
from lib.catalogue import TABLES
from lib.donnees import charger
from lib.style import DIV

ui.entete("🧾 Paiements clients", "Factures payées en 2026 et factures encore ouvertes au 31/12/2026 (montants TTC).")
debut, fin = ui.periode()
p = ui.filtres(ui.filtrer_periode(charger("paiements"), debut, fin),
               {"Type de client": "TYPE_CLIENT", "Enseigne": "ENSEIGNE", "Région": "REGION",
                "Condition de paiement": "CONDITION"}, "pay")
if ui.vide(p):
    st.stop()
pp = p[p.STATUT == "Payée"]
ouv = p[p.STATUT != "Payée"]

ui.tuiles([
    ("Facturé TTC", p.MONTANT_TTC.sum(), "mad"),
    ("Encours au 31/12", ouv.MONTANT_TTC.sum(), "mad"),
    ("Dont échu", ouv[ouv.RETARD_J > 0].MONTANT_TTC.sum(), "mad"),
    ("Délai de paiement médian", pp.DELAI_PAIEMENT_J.median(), "j"),
    ("Payées en retard", pp.PAYE_EN_RETARD.mean(), "pct"),
])

st.markdown("**Balance âgée de l'encours au 31/12 (factures ouvertes)**")
ordre = ["Dans les délais", "1-15 j", "16-30 j", "31-60 j", "> 60 j"]
cols = ["#a8a8a8", DIV[4], DIV[5], DIV[6], "#7a1f20"]
b = ouv.groupby(["TYPE_CLIENT", "TRANCHE_RETARD"], observed=True).MONTANT_TTC.sum().unstack().reindex(columns=ordre).fillna(0)
fig = go.Figure()
for i, k in enumerate(ordre):
    fig.add_bar(y=b.index.astype(str), x=b[k], name="Non échu" if k == "Dans les délais" else f"Échu {k}", orientation="h",
                marker=dict(color=cols[i], line=dict(width=2, color="#fff")),
                hovertemplate=f"{k} : %{{x:,.3~s}} MAD<extra>%{{y}}</extra>")
fig.update_layout(barmode="stack", height=260, xaxis_tickformat=",.3~s", xaxis_title="MAD TTC")
st.plotly_chart(fig, width="stretch")

st.divider()
st.subheader("Analyse segmentée")
T = TABLES["paiements"]
analyse_segmentee(p, T["mesures"], T["dims"], "paie", grain=T["grain"], mesure_defaut=1)
