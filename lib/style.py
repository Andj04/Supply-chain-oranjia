"""Palette validée (catégorielle, séquentielle, statuts) et gabarit plotly commun."""
import plotly.graph_objects as go
import plotly.io as pio

# Ordre fixe des teintes catégorielles (jamais recyclé : au-delà de 8 -> « Autres »)
CAT = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
AUTRES = "#a8a8a8"
SEQ = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
DIV = ["#1757ac", "#519ced", "#b6d5f8", "#efefef", "#f7b5b5", "#ec4647", "#b32d2e"]
INK, INK2, GRID, AXE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"

pio.templates["oranjia"] = go.layout.Template(layout=dict(
    font=dict(family='system-ui, -apple-system, "Segoe UI", sans-serif', size=13, color=INK),
    paper_bgcolor="#ffffff", plot_bgcolor="#ffffff", colorway=CAT, separators=", ",
    margin=dict(l=10, r=20, t=40, b=10),
    xaxis=dict(gridcolor=GRID, linecolor=AXE, zerolinecolor=AXE, tickfont=dict(color=INK2), title_font=dict(color=INK2)),
    yaxis=dict(gridcolor=GRID, linecolor=AXE, zerolinecolor=AXE, tickfont=dict(color=INK2), title_font=dict(color=INK2)),
    legend=dict(font=dict(color=INK2), traceorder="normal", orientation="h", yanchor="bottom", y=1.02, x=0),
    hoverlabel=dict(bgcolor="#ffffff", bordercolor=AXE, font=dict(color=INK)),
    hovermode="closest", bargap=0.25,
))
pio.templates.default = "oranjia"


def couleurs(valeurs, ordre_complet=None):
    """Associe une couleur fixe à chaque entité. « Autres » est toujours gris.
    Si la dimension complète a au plus 8 valeurs, la couleur suit la valeur (stable quand on filtre)."""
    ref = [v for v in (ordre_complet or valeurs) if v != "Autres"]
    if len(ref) > len(CAT):
        ref = [v for v in valeurs if v != "Autres"]
    m = {v: CAT[i] for i, v in enumerate(ref[:len(CAT)])}
    m["Autres"] = AUTRES
    return m


NOMS_MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]


def mois_fr(dates):
    """Libellés de mois en français (plotly ne connaît que l'anglais)."""
    return [f"{NOMS_MOIS[d.month - 1]} {d.year}" for d in dates]


def axe_mois_fr(fig, dates, quotidien=False):
    """Graduations mensuelles en français sur un axe de dates."""
    import pandas as pd
    d = pd.to_datetime(pd.Series(dates)).dropna()
    if d.empty:
        return fig
    ticks = pd.date_range(d.min().to_period("M").to_timestamp(), d.max(), freq="MS")
    fig.update_xaxes(tickvals=ticks, ticktext=mois_fr(ticks), hoverformat="%d/%m/%Y" if quotidien else "%m/%Y")
    return fig
