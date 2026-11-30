"""
Nettoyage des extractions SAP Oranjia 2026.

Entrée  : Oranjia_2026_data_SAP/extractions_csv/*.csv + lexique
Sortie  : donnees_propres/
    - parquet/<TABLE>.parquet      tables SAP typées (identifiants en texte, nombres, dates)
    - parquet/dim_*.parquet        référentiels reconstitués (clients, articles, fournisseurs, transporteurs, codes)
    - oranjia_2026.sqlite          mêmes tables, dates au format AAAA-MM-JJ
    - journal_nettoyage.csv        chaque correction / signalement, avec le nombre de lignes concernées

Principe : on ne supprime aucune ligne. Les cas particuliers sont signalés par des colonnes FLAG_*.
"""
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from _chemins import SRC, LEX, PROPRES as OUT
(OUT / "parquet").mkdir(parents=True, exist_ok=True)

journal = []


def log(table, action, n, detail=""):
    journal.append({"table": table, "action": action, "lignes": int(n), "detail": detail})


# --------------------------------------------------------------------------- typage
champs = pd.read_excel(LEX, sheet_name="champs")
lib_champ = dict(zip(champs.table + "." + champs.champ, champs.signification))

# Colonnes numériques (le reste est du texte : identifiants, codes, libellés)
NUM = {
    "AFKO": ["GAMNG", "IGMNG"],
    "AFRU": ["LMNGA", "XMNGA", "ISM01", "ISM02", "ISM03"],
    "BSAD": ["ZBD1T", "DMBTR"], "BSID": ["ZBD1T", "DMBTR"],
    "EKET": ["MENGE"], "EKKO": ["WKURS"], "EKPO": ["MENGE", "NETPR", "PEINH"],
    "LIKP": ["BTGEW", "NTGEW", "ANZPK", "ZZPAL", "ZZCONT"],
    "LIPS": ["LFIMG", "NTGEW", "BRGEW", "ZZCOLIS", "ZZPALEQ"],
    "MCHB_20260101": ["CLABS"], "MSEG": ["MENGE"],
    "PRCD_ELEMENTS": ["KBETR", "KPEIN", "KAWRT", "KWERT"],
    "QMEL": ["AUZTV", "RKMNG"], "RBKP": ["RMWWR"], "RSEG": ["WRBTR"],
    "VBAK": ["NETWR"], "VBAP": ["KWMENG", "NETPR", "NETWR", "NTGEW", "BRGEW"],
    "VBRK": ["NETWR", "MWSBK"], "VBRP": ["FKIMG", "NETWR"],
    "VFKK": ["NETWR"], "VFKP": ["NETWR"],
    "VTTK": ["DISTZ", "ZZPAL", "BTGEW"], "VTTS": ["ZZHEURE_ARR", "ZZATTENTE_H"],
}
BOOL = {"AFRU": ["ZZHEURES_SUP"]}
DATES = {"AFKO": ["GSTRP", "GLTRP", "GSTRI", "GLTRI", "VFDAT"], "AFRU": ["BUDAT"],
         "BSAD": ["BLDAT", "BUDAT", "ZFBDT", "AUGDT"], "BSID": ["BLDAT", "BUDAT", "ZFBDT"],
         "EKET": ["EINDT"], "EKKO": ["BEDAT"], "LIKP": ["ERDAT", "KODAT", "LFDAT", "WADAT_IST", "PODAT"],
         "MSEG": ["BUDAT_MKPF"], "QMEL": ["ERDAT"], "RBKP": ["BLDAT", "BUDAT"], "VBAK": ["ERDAT", "AUDAT", "VDATU"],
         "VBRK": ["FKDAT"], "VFKK": ["BUDAT"], "VTTK": ["DTDIS", "DATBG", "DATEN"],
         "ZIMP_JALONS": ["DATE_PREVUE", "DATE_REELLE"]}


def to_num(s: pd.Series) -> pd.Series:
    # Décimale virgule en général ; VTTS et QMEL utilisent le point -> on accepte les deux
    return pd.to_numeric(s.str.strip().str.replace(",", ".", regex=False).replace("", np.nan))


T = {}
for f in sorted(SRC.glob("*.csv")):
    t = f.stem
    df = pd.read_csv(f, sep=";", dtype=str, keep_default_na=False, encoding="utf-8-sig")
    df = df.apply(lambda s: s.str.strip())
    for c in NUM.get(t, []):
        if df[c].str.contains(r"\.", regex=True).any() and not df[c].str.contains(",").any():
            log(t, "décimale point harmonisée", (df[c] != "").sum(), c)
        df[c] = to_num(df[c])
    for c in BOOL.get(t, []):
        df[c] = df[c].map({"True": True, "False": False})
    for c in DATES.get(t, []):
        df[c] = pd.to_datetime(df[c].replace("", None), format="%d.%m.%Y")
    # texte vide -> NA
    for c in df.columns:
        if df[c].dtype == object:
            df[c] = df[c].replace("", pd.NA)
    T[t] = df
    log(t, "chargement et typage", len(df))

# --------------------------------------------------------------------------- corrections / signalements
# 1. Stocks : quelques consommations à 3 décimales créent des résidus de -0,005 sur des lots soldés.
ms = T["MSEG"]
ms["MENGE"] = ms["MENGE"].round(3)
ms["QTE_SIGNEE"] = np.where(ms.SHKZG == "S", ms.MENGE, -ms.MENGE)

# 2. Livraisons entrantes en transit au 31.12.2026 (aucun poste, pas de date de création)
likp = T["LIKP"]
lips = T["LIPS"]
likp["FLAG_SANS_POSTE"] = ~likp.VBELN.isin(lips.VBELN)
likp["FLAG_EN_TRANSIT_FIN_2026"] = (likp.LFART == "EL") & (likp.PODAT > "2026-12-31")
log("LIKP", "signalé : livraison entrante sans poste (arrivage 2027)", likp.FLAG_SANS_POSTE.sum())
log("LIKP", "signalé : livraison entrante réceptionnée en 2027", likp.FLAG_EN_TRANSIT_FIN_2026.sum())

# Indicateurs de délai livraisons clients
lf = likp.LFART == "LF"
likp["RETARD_J"] = (likp.PODAT - likp.LFDAT).dt.days.where(lf)
likp["TRANSIT_J"] = (likp.PODAT - likp.WADAT_IST).dt.days.where(likp.LFART != "EL")
likp["FLAG_RETARD"] = likp.RETARD_J > 0
likp["FLAG_AVANCE"] = likp.RETARD_J < 0

# 3. Postes de navette à quantité nulle (casse totale pendant la navette)
z = lips.LFIMG == 0
lips["FLAG_QTE_NULLE"] = z
log("LIPS", "signalé : poste de navette à quantité 0", z.sum())

# 4. Transport : capacité des véhicules, transports sans frais (incoterm DAP)
CAP = {"P05": (5, 4500), "P08": (8, 7000), "P14": (14, 12000), "P20": (20, 16500), "S33": (33, 26000), "PC40": (np.nan, np.nan), "GRP": (np.nan, np.nan)}
vttk = T["VTTK"]
vttk["CAP_PAL"] = vttk.ZZCATV.map(lambda x: CAP[x][0])
vttk["CAP_KG"] = vttk.ZZCATV.map(lambda x: CAP[x][1])
vttk["TAUX_REMPL_PAL"] = vttk.ZZPAL / vttk.CAP_PAL
vttk["TAUX_REMPL_POIDS"] = vttk.BTGEW / vttk.CAP_KG
vttk["FLAG_SURCHARGE_POIDS"] = vttk.TAUX_REMPL_POIDS > 1
vttk["FLAG_SANS_FRAIS"] = ~vttk.TKNUM.isin(T["VFKP"].REBEL)
log("VTTK", "signalé : poids brut > charge utile du véhicule", vttk.FLAG_SURCHARGE_POIDS.sum(),
    "navettes S33 ~+3 %, approvisionnements S33 +27 %")
log("VTTK", "signalé : transport sans document de frais", vttk.FLAG_SANS_FRAIS.sum(),
    "approvisionnements Z006 en incoterm DAP : transport payé par le fournisseur")
vttk["DUREE_J"] = (vttk.DATEN - vttk.DATBG).dt.days

# 5. Comptabilité clients : retard de paiement
bsad, bsid = T["BSAD"], T["BSID"]
for b in (bsad, bsid):
    b["ECHEANCE"] = b.ZFBDT + pd.to_timedelta(b.ZBD1T, unit="D")
bsad["DELAI_PAIEMENT_J"] = (bsad.AUGDT - bsad.BUDAT).dt.days
bsad["RETARD_PAIEMENT_J"] = (bsad.AUGDT - bsad.ECHEANCE).dt.days
bsid["RETARD_AU_31_12_J"] = (pd.Timestamp("2026-12-31") - bsid.ECHEANCE).dt.days
bsid["FLAG_ECHU_31_12"] = bsid.RETARD_AU_31_12_J > 0

# 6. Achats : montants en MAD, retard des jalons d'import
ekpo = T["EKPO"].merge(T["EKKO"][["EBELN", "WKURS"]], on="EBELN", how="left")
T["EKPO"]["MONTANT_DEVISE"] = ekpo.MENGE * ekpo.NETPR / ekpo.PEINH
T["EKPO"]["MONTANT_MAD"] = T["EKPO"].MONTANT_DEVISE * ekpo.WKURS
jal = T["ZIMP_JALONS"]
jal["RETARD_J"] = (jal.DATE_REELLE - jal.DATE_PREVUE).dt.days

# 7. Production : taux de rebut, rendement
afru = T["AFRU"]
afru["TAUX_REBUT"] = afru.XMNGA / (afru.LMNGA + afru.XMNGA)
afru["HEURES_TOTALES"] = afru[["ISM01", "ISM02", "ISM03"]].sum(axis=1)

# 8. Contrôles de cohérence (aucune anomalie attendue, mais tracés)
vbak, vbap = T["VBAK"], T["VBAP"]
d = (vbak.set_index("VBELN").NETWR - vbap.groupby("VBELN").NETWR.sum()).abs()
log("VBAK", "contrôle : montant en-tête = somme des postes (écarts > 1 MAD)", (d > 1).sum())
vbrk = T["VBRK"]
f2 = vbrk[vbrk.FKART == "F2"].merge(pd.concat([bsad, bsid])[["XBLNR", "DMBTR"]], left_on="VBELN", right_on="XBLNR")
log("VBRK", "contrôle : TTC facture = poste client (écarts > 1 MAD)", ((f2.NETWR + f2.MWSBK - f2.DMBTR).abs() > 1).sum())
log("VBAK", "info : références de commande client (BSTNK) répétées", vbak.BSTNK.dropna().duplicated(keep=False).sum(),
    "collisions entre clients et dates différents, pas des doublons")
for t, k in {"VBAK": ["VBELN"], "VBAP": ["VBELN", "POSNR"], "LIKP": ["VBELN"], "LIPS": ["VBELN", "POSNR"],
             "VBRK": ["VBELN"], "MSEG": ["MBLNR", "ZEILE"], "VTTK": ["TKNUM"]}.items():
    log(t, f"contrôle : doublons sur la clé {'+'.join(k)}", T[t].duplicated(k).sum())

# --------------------------------------------------------------------------- référentiels reconstitués
codes = pd.read_excel(LEX, sheet_name="codes")
codes.columns = ["CHAMP", "CODE", "LIBELLE"]
codes["CODE"] = codes.CODE.astype(str)
T["dim_codes"] = codes


def lib(champ):
    c = codes[codes.CHAMP == champ]
    return dict(zip(c.CODE, c.LIBELLE))


# ---- Clients
vbpa = T["VBPA"]
cli = vbpa.drop_duplicates("KUNNR")[["KUNNR", "NAME1", "ORT01", "PSTLZ", "LAND1"]].rename(
    columns={"NAME1": "NOM", "ORT01": "VILLE", "PSTLZ": "CODE_POSTAL", "LAND1": "PAYS"})
roles = vbpa.groupby("KUNNR").PARVW.agg(lambda x: "".join(sorted(set(x))))
cli["ROLES"] = cli.KUNNR.map(roles)
ord_ = vbak[vbak.AUART != "RE"]
we = vbpa[vbpa.PARVW == "WE"][["VBELN", "KUNNR"]].merge(ord_[["VBELN", "KUNNR", "VTWEG", "VKBUR"]], on="VBELN", suffixes=("", "_AG"))
mode = lambda s: s.mode().iat[0]
agg = we.groupby("KUNNR").agg(DONNEUR_ORDRE=("KUNNR_AG", mode), CANAL=("VTWEG", mode), BUREAU_VENTE=("VKBUR", mode))
ag_canal = ord_.groupby("KUNNR").agg(CANAL_AG=("VTWEG", mode), BUREAU_AG=("VKBUR", mode))
cli = cli.merge(agg, left_on="KUNNR", right_index=True, how="left").merge(ag_canal, left_on="KUNNR", right_index=True, how="left")
cli["CANAL"] = cli.CANAL.fillna(cli.CANAL_AG)
cli["BUREAU_VENTE"] = cli.BUREAU_VENTE.fillna(cli.BUREAU_AG)
cli = cli.drop(columns=["CANAL_AG", "BUREAU_AG"])
cli["CANAL_LIB"] = cli.CANAL.map(lib("VTWEG"))
cli["REGION"] = cli.BUREAU_VENTE.map(lib("VKBUR"))
cli["DONNEUR_ORDRE"] = cli.DONNEUR_ORDRE.fillna(cli.KUNNR)
cli["ENSEIGNE"] = cli.DONNEUR_ORDRE.map(dict(zip(cli.KUNNR, cli.NOM))).str.replace(", centrale d'achat", "", regex=False)


def typ(r):
    if r.ROLES == "AGRG":
        return "Centrale d'achat GMS"
    if r.ROLES == "WE":
        return "Plateforme d'enseigne" if r.VILLE == "Skhirat" else "Magasin GMS"
    return {"20": "Distributeur", "30": "Grossiste"}.get(r.CANAL, "Autre")


cli["TYPE_CLIENT"] = cli.apply(typ, axis=1)
cli.loc[cli.TYPE_CLIENT.isin(["Distributeur", "Grossiste"]), "ENSEIGNE"] = cli.TYPE_CLIENT
T["dim_client"] = cli.sort_values("KUNNR").reset_index(drop=True)
log("dim_client", "référentiel reconstitué depuis VBPA + VBAK", len(cli))

# ---- Articles
# LIPS contient aussi les composants (livraisons entrantes) : on ne prend que les documents de vente
art_pf = pd.concat([vbap[["MATNR", "ARKTX"]], T["VBRP"][["MATNR", "ARKTX"]]]).drop_duplicates("MATNR")
art_pf = art_pf.rename(columns={"ARKTX": "DESIGNATION"})
art_pf["TYPE_ARTICLE"] = np.where(art_pf.MATNR.str.startswith("1"), "Produit fini", "Prestation")
sp = art_pf.DESIGNATION.str.extract(r"^Oranjia (?P<SAVEUR>.+), (?P<FORMAT>(?:Brique|PET) [\d,]+ (?:L|cl))$")
art_pf = pd.concat([art_pf, sp], axis=1)
art_pf["EMBALLAGE"] = art_pf.FORMAT.str.split().str[0]
art_pf["LIGNE"] = art_pf.EMBALLAGE.map({"Brique": "BRIQUE01", "PET": "PET01"})
art_pf["VOLUME_L"] = art_pf.FORMAT.str.extract(r"([\d,]+) (L|cl)").apply(
    lambda r: np.nan if pd.isna(r[0]) else float(r[0].replace(",", ".")) / (100 if r[1] == "cl" else 1), axis=1)
v = vbap.assign(kg=vbap.NTGEW / vbap.KWMENG, br=vbap.BRGEW / vbap.KWMENG)
art_pf = art_pf.merge(v.groupby("MATNR").agg(KG_NET_UNITE=("kg", "median"), KG_BRUT_UNITE=("br", "median"),
                                             PRIX_NET_MEDIAN=("NETPR", "median")), on="MATNR", how="left")
pr = T["PRCD_ELEMENTS"]
zpr0 = pr[pr.KSCHL == "ZPR0"].merge(T["VBRK"][["KNUMV", "VBELN"]], on="KNUMV").merge(
    T["VBRP"][["VBELN", "POSNR", "MATNR"]], left_on=["VBELN", "KPOSN"], right_on=["VBELN", "POSNR"])
art_pf = art_pf.merge(zpr0.groupby("MATNR").KBETR.agg(PRIX_TARIF_MEDIAN="median"), on="MATNR", how="left")
cmp = T["EKPO"].drop_duplicates("MATNR")[["MATNR", "TXZ01", "MEINS"]].rename(columns={"TXZ01": "DESIGNATION", "MEINS": "UNITE"})
stock_cmp = T["MCHB_20260101"][T["MCHB_20260101"].MATNR.str.startswith("3")][["MATNR", "MEINS"]].drop_duplicates("MATNR")
cmp = pd.concat([cmp, stock_cmp[~stock_cmp.MATNR.isin(cmp.MATNR)].rename(columns={"MEINS": "UNITE"})])
cmp["TYPE_ARTICLE"] = "Composant"
cmp = cmp.merge(T["EKPO"].assign(p=T["EKPO"].MONTANT_MAD / T["EKPO"].MENGE).groupby("MATNR").p.median()
                .rename("PRIX_ACHAT_MAD_MEDIAN"), on="MATNR", how="left")
art_pf["UNITE"] = np.where(art_pf.TYPE_ARTICLE == "Produit fini", "ST", "LE")
T["dim_article"] = pd.concat([art_pf, cmp], ignore_index=True).sort_values("MATNR").reset_index(drop=True)
log("dim_article", "référentiel reconstitué (produits finis, composants, prestation)", len(T["dim_article"]))

# ---- Fournisseurs de composants (3000xx) et prestataires d'import (5000xx)
ekko = T["EKKO"]
f = ekko.groupby("LIFNR").agg(DEVISE=("WAERS", mode), INCOTERM=("INCO1", mode), LIEU=("INCO2", mode), NB_COMMANDES=("EBELN", "size"))
f["COMPOSANTS"] = T["EKPO"].merge(ekko[["EBELN", "LIFNR"]], on="EBELN").groupby("LIFNR").TXZ01.agg(lambda x: " | ".join(sorted(set(x))))
f["MODE_ACHEMINEMENT"] = likp[likp.LFART == "EL"].groupby("LIFNR").ZZMODE.agg(mode)
f["ORIGINE"] = np.where(f.DEVISE == "MAD", "Maroc", "Import")
f["TYPE_FOURNISSEUR"] = "Fournisseur de composants"
nat = lib("KSCHL")
pi = T["RBKP"].merge(T["RSEG"][["BELNR", "KSCHL"]], on="BELNR").groupby("LIFNR").KSCHL.agg(
    lambda x: " | ".join(sorted({nat.get(k, k).replace("Import : ", "") for k in x})))
pi = pi.to_frame("COMPOSANTS")
pi["TYPE_FOURNISSEUR"] = "Prestataire d'import"
pi["NB_COMMANDES"] = T["RBKP"].groupby("LIFNR").size()
T["dim_fournisseur"] = pd.concat([f, pi]).rename(columns={"COMPOSANTS": "OBJET"}).reset_index().rename(columns={"index": "LIFNR"})
log("dim_fournisseur", "référentiel reconstitué depuis EKKO/EKPO/LIKP/RBKP", len(T["dim_fournisseur"]))

# ---- Transporteurs
tr = vttk.groupby("TDLNR").agg(TYPES_TRANSPORT=("SHTYP", lambda x: " | ".join(sorted(set(x)))),
                               CATEGORIES=("ZZCATV", lambda x: " | ".join(sorted(set(x)))),
                               ROUTES=("ROUTE", lambda x: " | ".join(sorted(set(x)))),
                               NB_TRANSPORTS=("TKNUM", "size"))
tr["FACTURE_DES_FRAIS"] = tr.index.isin(T["VFKK"].TDLNR)
tr["ROLE"] = vttk.groupby("TDLNR").SHTYP.agg(mode).map(lib("SHTYP"))
T["dim_transporteur"] = tr.reset_index()
log("dim_transporteur", "référentiel reconstitué depuis VTTK", len(tr))

# --------------------------------------------------------------------------- export
for name, df in T.items():
    df.to_parquet(OUT / "parquet" / f"{name}.parquet", index=False)

db = OUT / "oranjia_2026.sqlite"
db.unlink(missing_ok=True)
with sqlite3.connect(db) as con:
    for name, df in T.items():
        x = df.copy()
        for c in x.columns:
            if pd.api.types.is_datetime64_any_dtype(x[c]):
                x[c] = x[c].dt.strftime("%Y-%m-%d")
            elif pd.api.types.is_bool_dtype(x[c]) or x[c].dtype == object and x[c].map(type).eq(bool).any():
                x[c] = x[c].astype("Int64")
        x.to_sql(name, con, index=False)
    # index sur les clés de jointure les plus utilisées
    for t, cols in {"VBAP": "VBELN", "LIPS": "VBELN", "VBRP": "VBELN", "VTTP": "VBELN", "MSEG": "CHARG",
                    "PRCD_ELEMENTS": "KNUMV", "VBPA": "VBELN", "VTTS": "TKNUM"}.items():
        con.execute(f"CREATE INDEX idx_{t}_{cols} ON {t}({cols})")

pd.DataFrame(journal).to_csv(OUT / "journal_nettoyage.csv", sep=";", index=False, encoding="utf-8-sig")
print(pd.DataFrame(journal).to_string())
print(f"\n{len(T)} tables écrites dans {OUT}")
