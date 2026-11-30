import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import ui
from lib.analyse import analyse_segmentee
from lib.catalogue import TABLES
from lib.donnees import charger
from lib.style import SEQ, axe_mois_fr, couleurs

ui.entete("📦 Stocks", "Stock reconstitué jour par jour à partir du stock au 1er janvier et de tous les mouvements.")
debut, fin = ui.periode()
s = ui.filtres(ui.filtrer_periode(charger("stocks"), debut, fin),
               {"Type d'article": "TYPE_ARTICLE", "Magasin": "MAGASIN", "Saveur": "SAVEUR", "Format": "FORMAT"}, "stk")
if ui.vide(s):
    st.stop()
jour = s.DATE.max()
dernier = s[s.DATE == jour]
pf = dernier[dernier.TYPE_ARTICLE == "Produit fini"]
cp = dernier[dernier.TYPE_ARTICLE == "Composant"]

ui.tuiles([
    (f"Produits finis au {jour:%d/%m}", pf.STOCK.sum(), "u"),
    ("Couverture PF médiane", pf.COUVERTURE_J.median(), "j", "Stock / sorties moyennes 30 j, médiane des articles × magasins"),
    (f"Valeur composants au {jour:%d/%m}", cp.VALEUR_MAD.sum(), "mad"),
    ("Couverture composants médiane", cp.COUVERTURE_J.median(), "j"),
])

st.markdown("**Évolution du stock**")
c1, c2 = st.columns([1, 3])
niveau = c1.radio("Regrouper par", ["Article", "Saveur", "Format", "Magasin"], index=2, key="stk_niv")
lisser = c1.toggle("Lisser (moyenne 7 jours)", value=True, key="stk_lisse")
col = {"Article": "ARTICLE", "Saveur": "SAVEUR", "Format": "FORMAT", "Magasin": "MAGASIN"}[niveau]
typ = c1.radio("Articles", ["Produit fini", "Composant"], key="stk_typ", horizontal=True)
x = s[s.TYPE_ARTICLE == typ]
if col in ("SAVEUR", "FORMAT") and typ == "Composant":
    c2.info("Saveur et format ne concernent que les produits finis.")
elif not x.empty:
    g = x.groupby(["DATE", col], observed=True).STOCK.sum().reset_index()
    top = g.groupby(col, observed=True).STOCK.mean().sort_values(ascending=False)
    garde = list(top.index[:7].astype(str))
    g[col] = g[col].astype(str).where(g[col].astype(str).isin(garde), "Autres")
    g = g.groupby(["DATE", col]).STOCK.sum().reset_index()
    if lisser:
        g["STOCK"] = g.groupby(col).STOCK.transform(lambda x: x.rolling(7, min_periods=1).mean())
    ordre = garde + (["Autres"] if "Autres" in set(g[col]) else [])
    cmap = couleurs(ordre)
    fig = go.Figure()
    for k in ordre:
        y = g[g[col] == k]
        fig.add_scatter(x=y.DATE, y=y.STOCK, name=k, mode="lines", line=dict(width=2, color=cmap[k]),
                        hovertemplate=f"<b>{k}</b> : %{{y:,.3~s}}<extra></extra>")
    axe_mois_fr(fig, g.DATE, quotidien=True)
    fig.update_layout(height=400, hovermode="x unified", yaxis_tickformat=",.3~s",
                      yaxis_title="unités" if typ == "Produit fini" else "unités ou kg")
    c2.plotly_chart(fig, width="stretch")
    if typ == "Composant" and col == "ARTICLE":
        c2.caption("Les composants mélangent pièces et kilogrammes : comparez les tendances, pas les niveaux.")

o1, o2, o3 = st.tabs(["Niveaux et couverture", "Fraîcheur des lots au 31/12", "Pertes et écarts"])
with o1:
    T = TABLES["stocks"]
    analyse_segmentee(s, T["mesures"], T["dims"], "stk", grain=T["grain"], mesure_defaut=1)
with o2:
    lot = charger("lots_fin_annee")
    if st.session_state.get("f_stk_MAGASIN"):
        lot = lot[lot.MAGASIN.astype(str).isin(st.session_state["f_stk_MAGASIN"])]
    t = lot.groupby(["PRODUIT", "TRANCHE_DLC"], observed=False).STOCK.sum().unstack().fillna(0)
    t = t[[c for c in t.columns if t[c].sum() > 0]]
    fig = go.Figure()
    seq = {"Périmé": "#7a1f20", "< 60 j": "#ec4647", "60-120 j": SEQ[2], "120-180 j": SEQ[4], "> 180 j": SEQ[6]}
    for k in t.columns:
        fig.add_bar(y=t.index, x=t[k], name=str(k), orientation="h", marker=dict(color=seq[str(k)], line=dict(width=2, color="#fff")),
                    hovertemplate=f"DLC restante {k} : %{{x:,.0f}} unités<extra>%{{y}}</extra>")
    fig.update_layout(barmode="stack", height=420, xaxis_title="unités en stock au 31/12/2026")
    st.plotly_chart(fig, width="stretch")
    st.caption("Lots de produits finis encore en stock au 31/12, par durée restante avant la date limite de consommation. "
               "Lots du stock initial sans DLC connue exclus.")
with o3:
    T = TABLES["pertes_stock"]
    pe = ui.filtrer_periode(charger("pertes_stock"), debut, fin)
    analyse_segmentee(pe, T["mesures"], T["dims"], "pert", grain=T["grain"], mesure_defaut=1)
