import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import ui
from lib.donnees import charger
from lib.style import CAT, axe_mois_fr, couleurs

ui.entete("Oranjia · Tableau de bord supply chain 2026",
          "Usine de Béni Mellal → plateforme de Casablanca → magasins, distributeurs et grossistes. "
          "Montants en MAD hors taxes, sauf paiements (TTC).")
debut, fin = ui.periode()
P = lambda t: ui.filtrer_periode(charger(t), debut, fin)

v, c, l, t, p, pay = P("ventes"), P("commandes"), P("livraisons"), P("transports"), P("production"), P("paiements")
fac = v[v.TYPE_DOC == "Facture"]

st.subheader("Indicateurs clés")
ui.tuiles([
    ("CA net", v.CA_NET.sum(), "mad", "Factures − avoirs retours − rémunération distributeurs"),
    ("Unités vendues", fac.QTE.sum(), "u"),
    ("OTIF commandes", c.OTIF.mean(), "pct", "Commandes reçues à la date souhaitée et complètes"),
    ("Taux de service", c.QTE_LIV.sum() / c.QTE_CMD.sum(), "pct", "Unités livrées / unités commandées"),
])
ui.tuiles([
    ("Transport aval / CA", l.COUT_TRANSPORT.sum() / l.CA_FACTURE.sum(), "pct", "Coût de transport des livraisons clients / CA facturé"),
    ("Coût transport total", t.COUT.sum(), "mad", "Tous flux : clients, navettes, approvisionnement"),
    ("Taux de rebut", p.QTE_REBUT.sum() / p.QTE_PRODUITE.sum(), "pct"),
    ("Délai de paiement médian", pay.DELAI_PAIEMENT_J.median(), "j", "De la facture à l'encaissement"),
])

st.subheader("Chiffre d'affaires net mensuel par canal")
m = v.groupby(["MOIS", "CANAL"], observed=True).CA_NET.sum().reset_index()
cmap = couleurs(sorted(m.CANAL.unique()))
fig = go.Figure()
for canal in sorted(m.CANAL.unique()):
    x = m[m.CANAL == canal]
    fig.add_scatter(x=x.MOIS, y=x.CA_NET, name=canal, mode="lines+markers", line=dict(width=2, color=cmap[canal]),
                    marker=dict(size=8, line=dict(width=2, color="#fff")),
                    hovertemplate=f"<b>{canal}</b> : %{{y:,.3~s}} MAD<extra></extra>")
axe_mois_fr(fig, m.MOIS)
fig.update_layout(height=380, hovermode="x unified", yaxis_tickformat=",.3~s", yaxis_title="MAD HT")
st.plotly_chart(fig, width="stretch")

st.subheader("Où regarder")
g1, g2 = st.columns(2)
with g1:
    st.markdown("**OTIF par type de client**")
    s = c.groupby("TYPE_CLIENT", observed=True).OTIF.agg(["mean", "size"]).sort_values("mean")
    f = go.Figure(go.Bar(x=s["mean"], y=s.index.astype(str), orientation="h", marker=dict(color=CAT[0], cornerradius=4),
                         text=[f"{x:.1%}".replace(".", ",") for x in s["mean"]], textposition="outside", cliponaxis=False,
                         customdata=s["size"], hovertemplate="%{y} : %{text}<br>%{customdata:,d} commandes<extra></extra>"))
    f.update_layout(height=260, xaxis_tickformat=".0%", xaxis_range=[0.6, 1], margin=dict(r=60))
    st.plotly_chart(f, width="stretch")
with g2:
    st.markdown("**Coût de transport en % du CA, par type de client**")
    s = l.groupby("TYPE_CLIENT", observed=True)[["COUT_TRANSPORT", "CA_FACTURE"]].sum()
    s = (s.COUT_TRANSPORT / s.CA_FACTURE).sort_values()
    f = go.Figure(go.Bar(x=s.values, y=s.index.astype(str), orientation="h", marker=dict(color=CAT[0], cornerradius=4),
                         text=[f"{x:.1%}".replace(".", ",") for x in s.values], textposition="outside", cliponaxis=False,
                         hovertemplate="%{y} : %{text}<extra></extra>"))
    f.update_layout(height=260, xaxis_tickformat=".0%", margin=dict(r=60))
    st.plotly_chart(f, width="stretch")

with st.expander("Mode d'emploi"):
    st.markdown("""
- **Barre latérale** : la période s'applique à toutes les pages ; chaque page ajoute ses propres filtres (canal, région, produit…). Un filtre vide = tout.
- **Analyse segmentée** (sur chaque page) : choisissez un indicateur et un axe de découpage. Au-delà de la moyenne, vous obtenez :
  - **Comparaison** : la statistique choisie par segment (total, part, médiane, P90, ratio pondéré…) ;
  - **Distribution** : boîtes à moustaches (P10, P25, médiane, P75, P90, moyenne) et histogrammes superposés ;
  - **Évolution mensuelle** par segment ;
  - **Croisement** de deux axes (carte de chaleur) via « Puis par » ;
  - **Tableau** complet téléchargeable en CSV.
- **Ratio pondéré ou moyenne ?** Le ratio pondéré (ex. coût total ÷ palettes totales) donne le poids réel de chaque transport ; la moyenne des ratios donne le même poids à un petit envoi qu'à un camion complet.
- **Explorateur libre** : n'importe quel indicateur de n'importe quelle table, avec n'importe quel découpage.
""")
