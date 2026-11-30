from pathlib import Path

import pandas as pd
import streamlit as st

from lib.catalogue import CALCULEES

DATA = Path(__file__).resolve().parents[1] / "data"


@st.cache_data(show_spinner="Chargement des données…")
def charger(nom: str) -> pd.DataFrame:
    df = pd.read_parquet(DATA / f"{nom}.parquet")
    for col, f in CALCULEES.get(nom, {}).items():
        df[col] = f(df)
    return df
