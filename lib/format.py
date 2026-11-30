"""Mise en forme des nombres à la française."""
import math

ESP = " "  # espace fine insécable


def _sep(x: float, dec: int) -> str:
    s = f"{x:,.{dec}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ESP)


def nombre(x, dec=0):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    return _sep(x, dec)


def compact(x, unite=""):
    """1 234 567 -> 1,23 M"""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    a = abs(x)
    for seuil, suf in ((1e9, " Md"), (1e6, " M"), (1e3, " k")):
        if a >= seuil:
            return f"{_sep(x / seuil, 2 if a / seuil < 10 else 1)}{suf}{(' ' + unite) if unite else ''}"
    return f"{_sep(x, 0 if a >= 100 else 2)}{(' ' + unite) if unite else ''}"


def valeur(x, fmt: str) -> str:
    """Formate selon le type d'indicateur : mad, pct, j, h, km, n, u, dec, kg."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    if fmt == "mad":
        return compact(x, "MAD") if abs(x) >= 1e4 else f"{_sep(x, 2)} MAD"
    if fmt == "pct":
        return f"{_sep(100 * x, 1)}{ESP}%"
    if fmt == "j":
        return f"{_sep(x, 1)} j"
    if fmt == "h":
        return f"{_sep(x, 2)} h"
    if fmt == "km":
        return f"{_sep(x, 0)} km"
    if fmt == "kg":
        return compact(x, "kg")
    if fmt in ("n", "u"):
        return compact(x) if abs(x) >= 1e5 else _sep(x, 0 if float(x).is_integer() else 1)
    return _sep(x, 2)


def d3(fmt: str) -> str:
    """Format d3 pour les axes et infobulles plotly."""
    return {"pct": ".1%", "mad": ",.2s", "n": ",.3~s", "u": ",.3~s", "kg": ",.3~s"}.get(fmt, ",.2f")
