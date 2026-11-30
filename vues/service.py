import plotly.graph_objects as go
import streamlit as st

from lib import ui
from lib.analyse import analyse_segmentee
from lib.catalogue import CLIENT, TABLES
from lib.donnees import charger
from lib.style import CAT, DIV

ui.entete("✅ Service client", "Respect des dates, complétude des livraisons, ruptures, fraîcheur et retours.")
debut, fin = ui.periode()
FILTRES = {k: v for k, v in CLIENT.items() if k != "Client"}
c = ui.filtres(ui.filtrer_periode(charger("commandes"), debut, fin), FILTRES, "service")
if ui.vide(c):
    st.stop()
sel = {col: st.session_state.get(f"f_service_{col}") for col in FILTRES.values()}


def meme_filtre(df):
    for col, vals in sel.items():
        if vals and col in df.columns:
            df = df[df[col].astype(str).isin(vals)]
    return df


pc = meme_filtre(ui.filtrer_periode(charger("postes_commande"), debut, fin))
lv = meme_filtre(ui.filtrer_periode(charger("livraisons"), debut, fin))
rt = meme_filtre(ui.filtrer_periode(charger("retours"), debut, fin))

ui.tuiles([
    ("OTIF", c.OTIF.mean(), "pct", "À l'heure ET complète"),
    ("À l'heure", c.A_L_HEURE.mean(), "pct"),
    ("Complètes", c.COMPLETE.mean(), "pct"),
    ("Taux de service (unités)", c.QTE_LIV.sum() / c.QTE_CMD.sum(), "pct"),
    ("Délai médian de livraison", c.DELAI_J.median(), "j", "De la commande à la réception par le client"),
])

o1, o2, o3, o4 = st.tabs(["Commandes (OTIF, délais)", "Ruptures par produit", "Livraisons et fraîcheur", "Retours"])

with o1:
    st.markdown("**Répartition des commandes selon l'écart à la date souhaitée**")
    r = c.STATUT_DELAI.value_counts(normalize=True).reindex(c.STATUT_DELAI.cat.categories).fillna(0)
    cols = [DIV[1], "#a8a8a8", DIV[4], DIV[5], DIV[6]]
    fig = go.Figure()
    for i, (k, val) in enumerate(r.items()):
        fig.add_bar(x=[val], y=["Commandes"], name=str(k), orientation="h", marker=dict(color=cols[i], line=dict(width=2, color="#fff")),
                    text=f"{val:.1%}".replace(".", ",") if val > 0.03 else "", textposition="inside", insidetextanchor="middle",
                    textfont=dict(color="#ffffff" if i in (0, 3, 4) else "#191919"),
                    hovertemplate=f"{k} : {val:.1%}<extra></extra>".replace(".", ","))
    fig.update_layout(barmode="stack", height=150, xaxis=dict(tickformat=".0%", range=[0, 1]), yaxis_visible=False,
                      margin=dict(t=40, b=10))
    st.plotly_chart(fig, width="stretch")
    T = TABLES["commandes"]
    analyse_segmentee(c, T["mesures"], T["dims"], "cmd", grain=T["grain"], dim_defaut=1)

with o2:
    ui.tuiles([("Postes en rupture", pc.RUPTURE.mean(), "pct"), ("Unités manquantes", pc.QTE_MANQUANTE.sum(), "u"),
               ("Taux de service (unités)", pc.QTE_LIV.sum() / pc.QTE_CMD.sum(), "pct")])
    T = TABLES["postes_commande"]
    analyse_segmentee(pc, T["mesures"], T["dims"], "rupt", grain=T["grain"])

with o3:
    ui.tuiles([("DLC restante médiane à réception", lv.DLC_RESTANTE_J.median(), "j"),
               ("DLC restante P10", lv.DLC_RESTANTE_J.quantile(0.1), "j", "10 % des livraisons arrivent avec moins que cela"),
               ("Transit médian", lv.TRANSIT_J.median(), "j"),
               ("Livrées à l'heure", lv.A_L_HEURE.mean(), "pct")])
    T = TABLES["livraisons"]
    analyse_segmentee(lv, T["mesures"], T["dims"], "livf", grain=T["grain"], mesure_defaut=3)

with o4:
    if rt.empty:
        st.info("Aucun retour sur la sélection.")
    else:
        fac = meme_filtre(ui.filtrer_periode(charger("ventes"), debut, fin))
        ui.tuiles([("Retours", rt.RETOUR.nunique(), "n"), ("Unités retournées", rt.QTE.sum(), "u"),
                   ("Montant retourné", rt.MONTANT.sum(), "mad"),
                   ("Taux de retour (unités)", rt.QTE.sum() / fac[fac.TYPE_DOC == "Facture"].QTE.sum(), "pct")])
        T = TABLES["retours"]
        analyse_segmentee(rt, T["mesures"], T["dims"], "ret", grain=T["grain"])
