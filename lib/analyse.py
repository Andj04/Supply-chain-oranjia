"""
Composant central : analyse d'un indicateur par segment.

Pour chaque segment on calcule le total (si additif), la part, la moyenne, la médiane,
les percentiles P10 / P25 / P75 / P90, l'écart-type, le min et le max, et le ratio pondéré
pour les ratios. On l'affiche en comparaison, en distribution (boîtes à moustaches
P10-P90), en évolution mensuelle, en croisement de deux axes, et en tableau.
"""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import format as F
from lib.catalogue import Mesure
from lib.style import CAT, SEQ, axe_mois_fr, couleurs, mois_fr

STATS = {
    "somme": ["Total", "Part du total", "Moyenne", "Médiane", "P10", "P90", "Nombre"],
    "mesure": ["Médiane", "Moyenne", "P10", "P25", "P75", "P90", "Écart-type", "Nombre"],
    "ratio": ["Ratio pondéré", "Médiane", "Moyenne", "P10", "P90", "Nombre"],
    "taux": ["Taux", "Nombre"],
}
MAX_BARRES = 30
MAX_SERIES = 7  # + « Autres »


def _valeur_ligne(df: pd.DataFrame, m: Mesure) -> pd.Series:
    return df[m.col]


def statistiques(df: pd.DataFrame, m: Mesure, dims: list[str]) -> pd.DataFrame:
    """Tableau de statistiques par segment (une ligne par combinaison de dims)."""
    x = df[m.col]
    keep = x.notna()
    if m.kind == "ratio":
        keep &= df[m.num].notna() & df[m.den].notna()
    d = df.loc[keep, dims + [m.col] + ([m.num, m.den] if m.kind == "ratio" else [])]
    if d.empty:
        return pd.DataFrame(columns=dims)
    g = d.groupby(dims, observed=True, dropna=False)
    q = g[m.col].quantile([0.1, 0.25, 0.5, 0.75, 0.9]).unstack()
    q.columns = ["P10", "P25", "Médiane", "P75", "P90"]
    out = pd.concat([
        g[m.col].size().rename("Nombre"),
        g[m.col].sum().rename("Total"),
        g[m.col].mean().rename("Moyenne"),
        q,
        g[m.col].std().rename("Écart-type"),
        g[m.col].min().rename("Min"),
        g[m.col].max().rename("Max"),
    ], axis=1)
    if m.kind == "somme":
        tot = out.Total.sum()
        out["Part du total"] = out.Total / tot if tot else np.nan
    if m.kind == "ratio":
        out["Ratio pondéré"] = g[m.num].sum() / g[m.den].sum()
    if m.kind == "taux":
        out["Taux"] = out.Moyenne
    return out.reset_index()


def global_stat(df: pd.DataFrame, m: Mesure, stat: str):
    s = statistiques(df.assign(_tout="Tout"), m, ["_tout"])
    return s[stat].iat[0] if len(s) and stat in s else np.nan


def _regrouper(df: pd.DataFrame, dim: str, m: Mesure, n: int = MAX_SERIES) -> tuple[pd.DataFrame, list]:
    """Garde les n segments les plus fournis, le reste devient « Autres »."""
    poids = df.groupby(dim, observed=True)[m.col].count().sort_values(ascending=False)
    top = list(poids.index[:n])
    if len(poids) <= n + 1:
        return df, list(poids.index)
    d = df.copy()
    d[dim] = d[dim].astype(object).where(d[dim].isin(top), "Autres")
    return d, top + ["Autres"]


def _fmt_axe(m: Mesure, stat: str) -> str:
    if stat in ("Part du total",) or m.fmt == "pct":
        return ".1%" if stat != "Nombre" else ",d"
    if stat in ("Total", "Nombre") or m.fmt in ("mad", "u", "n", "kg"):
        return ",.3~s"
    return ",.1~f" if m.fmt in ("j", "h", "km") else ",.2f"


def _fmt_val(m: Mesure, stat: str, v) -> str:
    if stat == "Nombre":
        return F.nombre(v)
    if stat == "Part du total":
        return F.valeur(v, "pct")
    return F.valeur(v, m.fmt)


def analyse_segmentee(df: pd.DataFrame, mesures: list[Mesure], dims: dict[str, str], cle: str,
                      mesure_defaut: int = 0, dim_defaut: int = 0, grain: str = "ligne"):
    """Affiche le module complet. `dims` : {libellé: colonne}."""
    dims = {k: v for k, v in dims.items() if v in df.columns and v != "MOIS"} | (
        {"Mois": "MOIS"} if "MOIS" in df.columns and "MOIS" in dims.values() else {})
    c1, c2, c3, c4 = st.columns([3, 2.2, 2.2, 2])
    labels = [m.label for m in mesures]
    m = mesures[labels.index(c1.selectbox("Indicateur", labels, index=mesure_defaut, key=f"{cle}_m"))]
    dl = list(dims)
    d1 = c2.selectbox("Segmenter par", dl, index=min(dim_defaut, len(dl) - 1), key=f"{cle}_d1")
    d2 = c3.selectbox("Puis par (facultatif)", ["—"] + [x for x in dl if x != d1], key=f"{cle}_d2")
    stats_dispo = STATS[m.kind]
    stat = c4.selectbox("Statistique affichée", stats_dispo, key=f"{cle}_s_{m.kind}")
    col1 = dims[d1]
    col2 = dims.get(d2)
    if m.aide:
        st.caption(f"ℹ️ {m.aide}")

    d = df[df[col1].notna()]
    if d.empty:
        st.info("Aucune donnée pour cette sélection.")
        return
    tab_cmp, tab_dist, tab_evo, tab_tab = st.tabs(
        ["📊 Comparaison", "📦 Distribution", "📈 Évolution mensuelle", "🔢 Tableau"])

    # ---------------------------------------------------------------- comparaison
    with tab_cmp:
        if col2 is None:
            s = statistiques(d, m, [col1])
            s = s[s[stat].notna()]
            if col1 == "MOIS":
                s = s.sort_values(col1)
            else:
                s = s.sort_values(stat, ascending=True)
            tronque = len(s) > MAX_BARRES
            if tronque and col1 != "MOIS":
                s = s.tail(MAX_BARRES)
            ref = global_stat(d, m, stat) if stat not in ("Total", "Part du total", "Nombre") else None
            st.plotly_chart(_barres(s, col1, stat, m, ref), width="stretch", key=f"{cle}_bar")
            msg = f"{stat} de « {m.label} » par {d1.lower()} — 1 observation = 1 {grain}."
            if ref is not None:
                msg += f" Ligne pointillée : valeur sur l'ensemble ({_fmt_val(m, stat, ref)})."
            if tronque and col1 != "MOIS":
                msg += f" Seuls les {MAX_BARRES} segments les plus élevés sont affichés (voir l'onglet Tableau)."
            st.caption(msg)
        else:
            s = statistiques(d, m, [col1, col2])
            st.plotly_chart(_carte(s, col1, col2, stat, m), width="stretch", key=f"{cle}_heat")
            st.caption(f"{stat} de « {m.label} » par {d1.lower()} et {d2.lower()}. Case vide : aucune donnée.")

    # ---------------------------------------------------------------- distribution
    with tab_dist:
        if m.kind == "taux":
            st.info("Indicateur oui/non : sa distribution se résume au taux (onglet Comparaison).")
        else:
            s = statistiques(d, m, [col1]).sort_values("Médiane")
            if col1 != "MOIS":
                s = s.sort_values("Nombre").tail(MAX_BARRES).sort_values("Médiane")
            else:
                s = s.sort_values(col1)
            st.plotly_chart(_boites(s, col1, m), width="stretch", key=f"{cle}_box")
            st.caption("Boîte : P25 à P75 (la moitié centrale des observations). Trait : médiane. "
                       "Moustaches : P10 à P90. Losange : moyenne. Une moyenne loin de la médiane signale "
                       "une distribution asymétrique (quelques valeurs extrêmes).")
            choix = st.multiselect("Comparer la forme de la distribution (3 segments max.)",
                                   list(s[col1].astype(str)), max_selections=3, key=f"{cle}_hist",
                                   default=list(s.sort_values("Nombre")[col1].astype(str).tail(2)))
            if choix:
                st.plotly_chart(_histo(d, col1, choix, m), width="stretch", key=f"{cle}_histo")

    # ---------------------------------------------------------------- évolution
    with tab_evo:
        if "MOIS" not in d.columns or col1 == "MOIS":
            st.info("Choisissez un axe de segmentation autre que le mois.")
        else:
            dd, ordre = _regrouper(d, col1, m)
            s = statistiques(dd, m, ["MOIS", col1])
            cmap = couleurs(ordre, list(df[col1].dropna().unique()) if df[col1].nunique() <= 8 else None)
            fig = go.Figure()
            for seg in ordre:
                x = s[s[col1].astype(str) == str(seg)].sort_values("MOIS")
                fig.add_scatter(x=x.MOIS, y=x[stat], name=str(seg), mode="lines+markers",
                                line=dict(width=2, color=cmap.get(seg)), marker=dict(size=8, line=dict(width=2, color="#fff")),
                                hovertemplate=f"<b>{seg}</b><br>{stat} : %{{y:{_fmt_axe(m, stat)}}}<extra></extra>")
            axe_mois_fr(fig, s.MOIS)
            fig.update_layout(height=430, hovermode="x unified", yaxis_tickformat=_fmt_axe(m, stat),
                              yaxis_title=f"{stat} — {m.label}")
            st.plotly_chart(fig, width="stretch", key=f"{cle}_evo")
            st.caption(f"{stat} mensuel(le) par {d1.lower()}. Au-delà de {MAX_SERIES} segments, les moins fournis sont regroupés dans « Autres » (gris).")

    # ---------------------------------------------------------------- tableau
    with tab_tab:
        cols = [col1] + ([col2] if col2 else [])
        s = statistiques(d, m, cols)
        ordre_stats = [c for c in ["Nombre", "Total", "Part du total", "Ratio pondéré", "Taux", "Moyenne", "Médiane",
                                   "P10", "P25", "P75", "P90", "Écart-type", "Min", "Max"] if c in s.columns]
        if m.kind == "taux":
            ordre_stats = ["Nombre", "Taux"]
        if m.kind != "somme":
            ordre_stats = [c for c in ordre_stats if c not in ("Total",)]
        s = s[cols + ordre_stats].sort_values(cols[0] if cols[0] == "MOIS" else stat, ascending=cols[0] == "MOIS")
        aff = s.copy()
        for c in ordre_stats:
            aff[c] = [_fmt_val(m, c, v) for v in s[c]]
        if col1 == "MOIS":
            aff[col1] = s[col1].dt.strftime("%Y-%m")
        aff = aff.rename(columns={col1: d1, **({col2: d2} if col2 else {})})
        st.dataframe(aff, hide_index=True, width="stretch", height=min(600, 38 + 35 * len(aff)))
        st.download_button("Télécharger (CSV)", s.rename(columns={col1: d1, **({col2: d2} if col2 else {})})
                           .to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                           file_name=f"{cle}_{m.col}_{col1}.csv", mime="text/csv", key=f"{cle}_dl")


# ------------------------------------------------------------------------ graphiques
def _barres(s, col, stat, m, ref=None):
    y = mois_fr(s[col]) if col == "MOIS" else s[col].astype(str)
    txt = [_fmt_val(m, stat, v) for v in s[stat]]
    fig = go.Figure(go.Bar(
        x=s[stat], y=y, orientation="h", marker=dict(color=CAT[0], cornerradius=4),
        text=txt, textposition="outside", cliponaxis=False, textfont=dict(color="#191919"),
        customdata=np.stack([s["Nombre"], s.get("Médiane", s[stat]), s.get("P10", s[stat]), s.get("P90", s[stat])], axis=-1),
        hovertemplate="<b>%{y}</b><br>" + stat + " : %{text}<br>Observations : %{customdata[0]:,d}"
                      + ("" if m.kind == "taux" else "<br>Médiane : %{customdata[1]:" + _fmt_axe(m, "Médiane") + "}"
                         + "<br>P10 – P90 : %{customdata[2]:" + _fmt_axe(m, "P10") + "} – %{customdata[3]:" + _fmt_axe(m, "P90") + "}")
                      + "<extra></extra>"))
    if ref is not None and not pd.isna(ref):
        fig.add_vline(x=ref, line=dict(color="#666666", width=1.5, dash="dot"))
    fig.update_layout(height=max(260, 30 * len(s) + 80), xaxis_tickformat=_fmt_axe(m, stat),
                      yaxis=dict(type="category", automargin=True), xaxis=dict(automargin=True),
                      margin=dict(r=90))
    return fig


def _carte(s, c1, c2, stat, m):
    p = s.pivot(index=c1, columns=c2, values=stat)
    if c1 == "MOIS":
        p.index = p.index.strftime("%Y-%m")
    if c2 == "MOIS":
        p.columns = p.columns.strftime("%Y-%m")
    p = p.iloc[:40, :25]
    txt = [[_fmt_val(m, stat, v) if not pd.isna(v) else "" for v in r] for r in p.values]
    fig = go.Figure(go.Heatmap(
        z=p.values, x=[str(c) for c in p.columns], y=[str(i) for i in p.index], text=txt, texttemplate="%{text}",
        colorscale=[[i / (len(SEQ) - 1), c] for i, c in enumerate(SEQ)], xgap=2, ygap=2,
        colorbar=dict(tickformat=_fmt_axe(m, stat), outlinewidth=0),
        hovertemplate="%{y} · %{x}<br>" + stat + " : %{text}<extra></extra>"))
    fig.update_layout(height=max(320, 32 * len(p) + 120), xaxis=dict(side="top", automargin=True, gridcolor="rgba(0,0,0,0)"),
                      yaxis=dict(autorange="reversed", automargin=True, gridcolor="rgba(0,0,0,0)"))
    return fig


def _boites(s, col, m):
    y = mois_fr(s[col]) if col == "MOIS" else s[col].astype(str)
    fig = go.Figure(go.Box(
        y=list(y), q1=s.P25, median=s["Médiane"], q3=s.P75, lowerfence=s.P10, upperfence=s.P90, mean=s.Moyenne,
        orientation="h", marker_color=CAT[0], fillcolor="rgba(37,125,224,0.25)", line=dict(width=1.5, color=CAT[0]),
        boxmean=True, name="", hoverinfo="x+y"))
    fig.update_layout(height=max(280, 32 * len(s) + 80), showlegend=False, xaxis_tickformat=_fmt_axe(m, "Médiane"),
                      yaxis=dict(type="category", automargin=True), xaxis_title=m.label)
    return fig


def _histo(d, col, choix, m):
    x = d[d[col].astype(str).isin(choix)]
    lo, hi = x[m.col].quantile([0.01, 0.99])
    x = x[(x[m.col] >= lo) & (x[m.col] <= hi)]
    fig = go.Figure()
    for i, seg in enumerate(choix):
        v = x.loc[x[col].astype(str) == seg, m.col]
        fig.add_histogram(x=v, name=f"{seg} (n = {F.nombre(len(v))})", histnorm="percent", opacity=0.6,
                          marker=dict(color=CAT[i], line=dict(width=1, color="#fff")), nbinsx=40,
                          hovertemplate=f"<b>{seg}</b><br>%{{x}}<br>%{{y:.1f}} % des observations<extra></extra>")
    fig.update_layout(barmode="overlay", height=360, yaxis_title="% des observations du segment",
                      xaxis_title=m.label, xaxis_tickformat=_fmt_axe(m, "Médiane"))
    return fig
