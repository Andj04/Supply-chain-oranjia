"""Profilage des extractions SAP Oranjia : clés, vides, formats, codes."""
import pandas as pd, re, sys
from pathlib import Path
from _chemins import SRC
KEYS = {"VBAK":["VBELN"],"VBAP":["VBELN","POSNR"],"VBPA":["VBELN","POSNR","PARVW"],"LIKP":["VBELN"],
 "LIPS":["VBELN","POSNR"],"VTTK":["TKNUM"],"VTTP":["TKNUM","TPNUM"],"VTTS":["TKNUM","TSNUM"],"VFKK":["FKNUM"],
 "VFKP":["FKNUM","FKPOS"],"VBRK":["VBELN"],"VBRP":["VBELN","POSNR"],"PRCD_ELEMENTS":["KNUMV","KPOSN","STUNR"],
 "BSAD":["BELNR"],"BSID":["BELNR"],"EKKO":["EBELN"],"EKPO":["EBELN","EBELP"],"EKET":["EBELN","EBELP","ETENR"],
 "ZIMP_JALONS":["VBELN","JALON"],"RBKP":["BELNR"],"RSEG":["BELNR","BUZEI"],"QMEL":["QMNUM"],"AFKO":["AUFNR"],
 "AFRU":["AUFNR","RUECK"],"MSEG":["MBLNR","ZEILE"],"MCHB_20260101":["MATNR","WERKS","LGORT","CHARG"]}
DATE = re.compile(r"^\d{2}\.\d{2}\.\d{4}$"); NUM = re.compile(r"^-?\d+(,\d+)?$")
for f in sorted(SRC.glob("*.csv")):
    t = f.stem
    df = pd.read_csv(f, sep=";", dtype=str, keep_default_na=False, encoding="utf-8-sig")
    print(f"\n===== {t}  {df.shape}")
    k = KEYS[t]; d = df.duplicated(k, keep=False).sum(); full = df.duplicated(keep=False).sum()
    print(f"  doublons clé {k}: {d} lignes | doublons complets: {full}")
    for c in df.columns:
        s = df[c]; ne = s[s.str.strip()!=""]; empty = len(s)-len(ne)
        info = f"vides={empty}" if empty else ""
        ws = (s != s.str.strip()).sum()
        if ws: info += f" espaces={ws}"
        if len(ne)==0: print(f"  {c:12} TOUT VIDE"); continue
        if ne.str.match(DATE).mean()>0.5:
            bad = ne[~ne.str.match(DATE)]; dt = pd.to_datetime(ne[ne.str.match(DATE)], format="%d.%m.%Y", errors="coerce")
            info += f" DATE {dt.min().date()}→{dt.max().date()} nonparse={len(bad)+dt.isna().sum()} {list(bad.unique()[:5])}"
        elif ne.str.match(NUM).mean()>0.5 and not (ne.str.match(r"^0\d").mean()>0.5):
            bad = ne[~ne.str.match(NUM)]; v = pd.to_numeric(ne[ne.str.match(NUM)].str.replace(",","."))
            info += f" NUM min={v.min():g} max={v.max():g} moy={v.mean():.4g} neg={(v<0).sum()} zero={(v==0).sum()} nonnum={len(bad)} {list(bad.unique()[:5])}"
        else:
            u = ne.unique(); lens = ne.str.len().value_counts()
            info += f" TXT uniques={len(u)} longueurs={dict(lens.head(4))}"
            if len(u)<=25: info += f" valeurs={dict(ne.value_counts())}"
        print(f"  {c:12} {info}")
