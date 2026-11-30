"""
Prépare les tables de l'application à partir des données nettoyées (02_nettoyage.py).

Chaque table est au grain le plus fin utile (poste, commande, livraison, transport, ordre...)
et embarque ses colonnes de segmentation (canal, enseigne, région, produit, transporteur...),
pour que l'application puisse calculer des distributions et pas seulement des moyennes.

Sortie : data/*.parquet (versionné, lu par Streamlit)
"""
import numpy as np
import pandas as pd

from _chemins import APP, PROPRES

P = PROPRES / "parquet"
APP.mkdir(exist_ok=True)
FIN = pd.Timestamp("2026-12-31")


def lire(t):
    return pd.read_parquet(P / f"{t}.parquet")


def mois(s):
    return s.dt.to_period("M").dt.to_timestamp()


def ecrire(nom, df):
    df = df.copy()
    for c in df.columns:
        if df[c].dtype == object or str(df[c].dtype) == "string":
            df[c] = df[c].astype("category")
    df.to_parquet(APP / f"{nom}.parquet", index=False)
    print(f"{nom:22} {len(df):>8} lignes  {df.shape[1]:>3} colonnes")


codes = lire("dim_codes")


def lib(champ):
    c = codes[codes.CHAMP == champ]
    return dict(zip(c.CODE.astype(str), c.LIBELLE))


cli = lire("dim_client")
art = lire("dim_article")

SHTYP = {"Z001": "Tournée magasins GMS", "Z002": "Plateformes d'enseigne", "Z003": "Spot distributeurs / grossistes",
         "Z004": "Groupage", "Z005": "Navette usine → plateforme", "Z006": "Approvisionnement usine"}
ROUTE = {"ZCAS01": "Casablanca-Rabat", "ZMAR01": "Marrakech", "ZFES01": "Fès-Meknès", "ZTNG01": "Tanger-Tétouan",
         "ZAGA01": "Agadir", "ZORI01": "Oriental", "ZBML01": "Béni Mellal", "ZLAA01": "Laâyoune",
         "ZSKH01": "Plateformes Skhirat", "ZNAV01": "Navette", "ZAPP01": "Approvisionnement"}
CATV = {"P05": "Porteur 5 pal.", "P08": "Porteur 8 pal.", "P14": "Porteur 14 pal.", "P20": "Porteur 20 pal.",
        "S33": "Semi 33 pal.", "PC40": "Porte-conteneur 40'", "GRP": "Groupage"}
MAG = lib("LGORT")

# Segments client (appliqués au client livré / réceptionnaire)
SEG_CLI = cli[["KUNNR", "NOM", "VILLE", "TYPE_CLIENT", "ENSEIGNE", "REGION", "CANAL_LIB"]].rename(columns={
    "NOM": "CLIENT", "CANAL_LIB": "CANAL"})
SEG_ART = art[art.TYPE_ARTICLE == "Produit fini"][["MATNR", "DESIGNATION", "SAVEUR", "FORMAT", "EMBALLAGE"]].rename(
    columns={"DESIGNATION": "PRODUIT"})


def seg_client(df, col):
    return df.merge(SEG_CLI.rename(columns={"KUNNR": col}), on=col, how="left")


def seg_article(df):
    return df.merge(SEG_ART, on="MATNR", how="left")


# ============================================================================ VENTES
vbrk, vbrp, likp, lips = lire("VBRK"), lire("VBRP"), lire("LIKP"), lire("LIPS")
vbak, vbap, vbpa, prcd = lire("VBAK"), lire("VBAP"), lire("VBPA"), lire("PRCD_ELEMENTS")
we = vbpa[vbpa.PARVW == "WE"].set_index("VBELN").KUNNR

# client livré : livraison (F2), commande de retour (G2), distributeur lui-même (ZRDI)
vbrk["KUNWE"] = np.select(
    [vbrk.FKART == "F2", vbrk.FKART == "G2"],
    [vbrk.XBLNR.map(likp.set_index("VBELN").KUNNR), vbrk.XBLNR.map(we)], default=vbrk.KUNAG)

v = vbrp.merge(vbrk[["VBELN", "FKART", "FKDAT", "VTWEG", "KUNAG", "KUNWE", "KNUMV"]], on="VBELN")
cond = prcd[prcd.KSCHL.isin(["ZPR0", "ZK07", "ZPRO", "ZDIS"])].pivot_table(
    index=["KNUMV", "KPOSN"], columns="KSCHL", values="KWERT", aggfunc="sum").reset_index()
v = v.merge(cond, left_on=["KNUMV", "POSNR"], right_on=["KNUMV", "KPOSN"], how="left")
# contribution plateforme (en-tête) répartie au prorata du montant net du poste
zcpl = prcd[prcd.KSCHL == "ZCPL"].groupby("KNUMV").KWERT.sum()
part = v.NETWR / v.groupby("VBELN").NETWR.transform("sum")
v["CONTRIB_PLATEFORME"] = v.KNUMV.map(zcpl).fillna(0) * part
signe = np.where(v.FKART == "F2", 1, -1)
ventes = pd.DataFrame({
    "FACTURE": v.VBELN, "DATE": v.FKDAT, "MOIS": mois(v.FKDAT),
    "TYPE_DOC": v.FKART.map({"F2": "Facture", "G2": "Avoir retour", "ZRDI": "Rémunération distributeur"}),
    "CANAL_DOC": v.VTWEG.map(lib("VTWEG")), "KUNNR": v.KUNWE, "DONNEUR_ORDRE": v.KUNAG, "MATNR": v.MATNR,
    "QTE": np.where(v.VRKME == "ST", v.FKIMG * signe, 0),
    "CA_NET": v.NETWR * signe,
    "CA_BRUT": v.get("ZPR0", 0).fillna(0) * signe,
    "REMISE_CONTRAT": -v.get("ZK07", 0).fillna(0) * signe,
    "REMISE_PROMO": -v.get("ZPRO", 0).fillna(0) * signe,
    "REMISE_DISTRI": -v.get("ZDIS", 0).fillna(0) * signe,
    "CONTRIB_PLATEFORME": -v.CONTRIB_PLATEFORME * signe,
})
# la contribution plateforme est déduite en pied de facture : le CA net la retranche (= VBRK.NETWR)
ventes["CA_NET"] = ventes.CA_NET - ventes.CONTRIB_PLATEFORME
ventes["PRIX_NET_U"] = np.where(ventes.QTE != 0, ventes.CA_NET / ventes.QTE, np.nan)
ventes["TAUX_REMISE"] = np.where(ventes.CA_BRUT != 0, (ventes.REMISE_CONTRAT + ventes.REMISE_PROMO + ventes.REMISE_DISTRI
                                                       + ventes.CONTRIB_PLATEFORME) / ventes.CA_BRUT, np.nan)
ventes["PROMO"] = np.where(ventes.REMISE_PROMO != 0, "Oui", "Non")
ventes = seg_article(seg_client(ventes, "KUNNR"))
ventes["CANAL"] = ventes.CANAL.fillna(ventes.CANAL_DOC)
ventes["PRODUIT"] = ventes.PRODUIT.fillna("Rémunération distributeur")
art_pf = art.set_index("MATNR")
ventes["VOLUME_L"] = ventes.QTE * ventes.MATNR.map(art_pf.VOLUME_L).fillna(0)
ventes = ventes[ventes.DATE <= FIN]
ecrire("ventes", ventes.drop(columns=["CANAL_DOC"]))

# ============================================================================ COMMANDES & SERVICE
cmd = vbak[vbak.AUART.isin(["ZOR", "ZPLT"])]
liv_poste = lips.groupby(["VGBEL", "VGPOS"]).LFIMG.sum()
pst = vbap[vbap.VBELN.isin(cmd.VBELN)].copy()
pst["QTE_LIV"] = pd.Series(list(zip(pst.VBELN, pst.POSNR))).map(liv_poste).fillna(0).values
lk = likp[likp.LFART == "LF"]
liv_cmd = lips[lips.VBELN.isin(lk.VBELN)][["VBELN", "VGBEL"]].drop_duplicates().merge(
    lk[["VBELN", "WADAT_IST", "PODAT"]], on="VBELN")
agg_liv = liv_cmd.groupby("VGBEL").agg(NB_LIVRAISONS=("VBELN", "nunique"), DATE_EXPEDITION=("WADAT_IST", "max"),
                                       DATE_RECEPTION=("PODAT", "max"))
c = cmd[["VBELN", "AUART", "AUDAT", "VDATU", "VTWEG", "NETWR", "KUNNR"]].rename(columns={"KUNNR": "DONNEUR_ORDRE"})
c["KUNNR"] = c.VBELN.map(we)
g = pst.groupby("VBELN").agg(NB_POSTES=("POSNR", "size"), QTE_CMD=("KWMENG", "sum"), QTE_LIV=("QTE_LIV", "sum"))
g["POSTES_COMPLETS"] = (pst.QTE_LIV >= pst.KWMENG).groupby(pst.VBELN).sum()
c = c.merge(g, left_on="VBELN", right_index=True).merge(agg_liv, left_on="VBELN", right_index=True, how="left")
c["TAUX_SERVICE"] = c.QTE_LIV / c.QTE_CMD
c["TAUX_POSTES_COMPLETS"] = c.POSTES_COMPLETS / c.NB_POSTES
c["DELAI_J"] = (c.DATE_RECEPTION - c.AUDAT).dt.days
c["RETARD_J"] = (c.DATE_RECEPTION - c.VDATU).dt.days
c["COMPLETE"] = c.QTE_LIV >= c.QTE_CMD
c["A_L_HEURE"] = c.RETARD_J <= 0
c["OTIF"] = c.COMPLETE & c.A_L_HEURE
for k in ["COMPLETE", "A_L_HEURE", "OTIF"]:
    c[k] = c[k].astype(float)
c["STATUT_DELAI"] = pd.cut(c.RETARD_J, [-99, -1, 0, 1, 3, 99], labels=["En avance", "À la date", "+1 jour", "+2-3 jours", "+4 jours et plus"])
c["TYPE_CMD"] = c.AUART.map({"ZOR": "Commande standard", "ZPLT": "Commande plateforme"})
c = seg_client(c.rename(columns={"VBELN": "COMMANDE", "AUDAT": "DATE"}), "KUNNR")
c["MOIS"] = mois(c.DATE)
c["NIVEAU_CMD"] = pd.qcut(c.NETWR, 4, labels=["Q1 petites", "Q2", "Q3", "Q4 grosses"])
ecrire("commandes", c.drop(columns=["AUART", "VTWEG"]))

pc = pst[["VBELN", "POSNR", "MATNR", "KWMENG", "QTE_LIV", "NETWR"]].rename(
    columns={"VBELN": "COMMANDE", "KWMENG": "QTE_CMD"})
pc = pc.merge(c[["COMMANDE", "DATE", "MOIS", "KUNNR", "CLIENT", "TYPE_CLIENT", "ENSEIGNE", "REGION", "CANAL"]], on="COMMANDE")
pc["TAUX_SERVICE"] = pc.QTE_LIV / pc.QTE_CMD
pc["QTE_MANQUANTE"] = pc.QTE_CMD - pc.QTE_LIV
pc["RUPTURE"] = (pc.QTE_LIV < pc.QTE_CMD).astype(float)
ecrire("postes_commande", seg_article(pc))

# ============================================================================ TRANSPORT
vttk, vttp, vtts, vfkk, vfkp = lire("VTTK"), lire("VTTP"), lire("VTTS"), lire("VFKK"), lire("VFKP")
cout = vfkp.groupby("REBEL").NETWR.sum()
comp = prcd[prcd.KNUMV.isin(vfkp.KNUMV)].pivot_table(index="KNUMV", columns="KSCHL", values="KWERT", aggfunc="sum")
comp = comp.reindex(columns=["ZFIX", "ZKMS", "ZSPT", "ZDRP", "ZGRP"]).fillna(0)
comp.index = comp.index.map(vfkp.set_index("KNUMV").REBEL)
km_fact = prcd[prcd.KSCHL == "ZKMS"].set_index("KNUMV").KAWRT
km_fact.index = km_fact.index.map(vfkp.set_index("KNUMV").REBEL)
unites = lips[lips.VRKME == "ST"].groupby("VBELN").LFIMG.sum()
vttp["UNITES"] = vttp.VBELN.map(unites).fillna(0)
t = vttk.copy()
t["NB_LIVRAISONS"] = t.TKNUM.map(vttp.groupby("TKNUM").VBELN.nunique())
t["UNITES"] = t.TKNUM.map(vttp.groupby("TKNUM").UNITES.sum())
t["NB_ARRETS"] = t.TKNUM.map(vtts[vtts.KUNNZ.notna()].groupby("TKNUM").size()).fillna(0)
t["ATTENTE_H"] = t.TKNUM.map(vtts.groupby("TKNUM").ZZATTENTE_H.sum())
t["COUT"] = t.TKNUM.map(cout)
t = t.merge(comp.rename(columns={"ZFIX": "C_FORFAIT_TOURNEE", "ZKMS": "C_KILOMETRES", "ZSPT": "C_FORFAIT_SPOT",
                                 "ZDRP": "C_ARRETS_SUPP", "ZGRP": "C_GROUPAGE"}), left_on="TKNUM", right_index=True, how="left")
t["KM_FACTURES"] = t.TKNUM.map(km_fact)
transports = pd.DataFrame({
    "TRANSPORT": t.TKNUM, "DATE": t.DATBG, "MOIS": mois(t.DATBG),
    "TYPE_TRANSPORT": t.SHTYP.map(SHTYP), "TRANSPORTEUR": "T" + t.TDLNR.str[-6:],
    "VEHICULE": t.ZZCATV.map(CATV), "DESTINATION": t.ROUTE.map(ROUTE),
    "DISTANCE_KM": t.DISTZ, "KM_FACTURES": t.KM_FACTURES, "PALETTES": t.ZZPAL, "POIDS_KG": t.BTGEW, "UNITES": t.UNITES,
    "NB_LIVRAISONS": t.NB_LIVRAISONS, "NB_ARRETS": t.NB_ARRETS, "ATTENTE_H": t.ATTENTE_H,
    "DUREE_J": t.DUREE_J, "TAUX_REMPL_PAL": t.TAUX_REMPL_PAL, "TAUX_REMPL_POIDS": t.TAUX_REMPL_POIDS,
    "SURCHARGE": t.FLAG_SURCHARGE_POIDS.astype(float),
    "COUT": t.COUT, "C_FORFAIT_TOURNEE": t.C_FORFAIT_TOURNEE, "C_KILOMETRES": t.C_KILOMETRES,
    "C_FORFAIT_SPOT": t.C_FORFAIT_SPOT, "C_ARRETS_SUPP": t.C_ARRETS_SUPP, "C_GROUPAGE": t.C_GROUPAGE,
    "PAYE_PAR": np.where(t.FLAG_SANS_FRAIS, "Fournisseur (DAP)", "Oranjia"),
})
transports["COUT_PALETTE"] = transports.COUT / transports.PALETTES
transports["COUT_KM"] = transports.COUT / transports.DISTANCE_KM
transports["COUT_TONNE"] = transports.COUT / transports.POIDS_KG * 1000
transports["COUT_UNITE"] = transports.COUT / transports.UNITES.replace(0, np.nan)
ecrire("transports", transports)

# Livraisons clients avec coût de transport réparti au prorata des palettes
lk = likp[likp.LFART == "LF"].copy()
tp = vttp[["TKNUM", "VBELN"]].merge(lk[["VBELN", "ZZPAL"]], on="VBELN")
tp["PART"] = tp.ZZPAL / tp.groupby("TKNUM").ZZPAL.transform("sum")
tp["COUT_ALLOUE"] = tp.PART * tp.TKNUM.map(cout).fillna(0)
tp = tp.merge(transports[["TRANSPORT", "TYPE_TRANSPORT", "TRANSPORTEUR", "VEHICULE"]], left_on="TKNUM", right_on="TRANSPORT")
fac = vbrk[vbrk.FKART == "F2"].set_index("XBLNR").NETWR
af = lire("AFKO").set_index("CHARG").VFDAT
lp = lips[lips.VBELN.isin(lk.VBELN)].copy()
lp["DLC_J"] = (lp.CHARG.map(af) - lp.VBELN.map(lk.set_index("VBELN").PODAT)).dt.days
lp["w"] = lp.LFIMG.where(lp.DLC_J.notna())
dlc = (lp.DLC_J * lp.w).groupby(lp.VBELN).sum() / lp.groupby("VBELN").w.sum()
liv = pd.DataFrame({
    "LIVRAISON": lk.VBELN, "DATE": lk.WADAT_IST, "MOIS": mois(lk.WADAT_IST), "DATE_PREVUE": lk.LFDAT,
    "DATE_RECEPTION": lk.PODAT, "KUNNR": lk.KUNNR, "RETARD_J": lk.RETARD_J, "TRANSIT_J": lk.TRANSIT_J,
    "PREPARATION_J": (lk.WADAT_IST - lk.ERDAT).dt.days,
    "POIDS_KG": lk.BTGEW, "PALETTES": lk.ZZPAL, "COLIS": lk.ANZPK, "UNITES": lk.VBELN.map(unites),
    "DLC_RESTANTE_J": lk.VBELN.map(dlc), "DLC_MIN_J": lk.VBELN.map(lp.groupby("VBELN").DLC_J.min()),
    "CA_FACTURE": lk.VBELN.map(fac),
})
liv = liv.merge(tp[["VBELN", "COUT_ALLOUE", "TYPE_TRANSPORT", "TRANSPORTEUR", "VEHICULE"]].rename(
    columns={"VBELN": "LIVRAISON", "COUT_ALLOUE": "COUT_TRANSPORT"}), on="LIVRAISON", how="left")
liv["COUT_UNITE"] = liv.COUT_TRANSPORT / liv.UNITES
liv["COUT_PCT_CA"] = liv.COUT_TRANSPORT / liv.CA_FACTURE
liv["A_L_HEURE"] = (liv.RETARD_J <= 0).astype(float)
ecrire("livraisons", seg_client(liv, "KUNNR"))

# Arrêts chez les clients (heure d'arrivée, attente)
ar = vtts[vtts.KUNNZ.notna()].merge(transports[["TRANSPORT", "DATE", "MOIS", "TYPE_TRANSPORT", "TRANSPORTEUR", "VEHICULE",
                                                "DESTINATION"]], left_on="TKNUM", right_on="TRANSPORT")
arrets = pd.DataFrame({"TRANSPORT": ar.TKNUM, "DATE": ar.DATE, "MOIS": ar.MOIS, "TYPE_TRANSPORT": ar.TYPE_TRANSPORT,
                       "TRANSPORTEUR": ar.TRANSPORTEUR, "VEHICULE": ar.VEHICULE, "DESTINATION": ar.DESTINATION,
                       "RANG_ARRET": ar.TSRFO.astype(int), "KUNNR": ar.KUNNZ, "HEURE_ARRIVEE": ar.ZZHEURE_ARR,
                       "ATTENTE_H": ar.ZZATTENTE_H})
arrets["TRANCHE_HORAIRE"] = pd.cut(arrets.HEURE_ARRIVEE, [0, 8, 10, 12, 14, 24],
                                   labels=["Avant 8 h", "8-10 h", "10-12 h", "12-14 h", "Après 14 h"])
ecrire("arrets", seg_client(arrets, "KUNNR"))

# ============================================================================ ACHATS & IMPORT
ekko, ekpo, eket, mseg = lire("EKKO"), lire("EKPO"), lire("EKET"), lire("MSEG")
fou = lire("dim_fournisseur").set_index("LIFNR")
NOM_FOU = {k: f"{r.LIEU} ({r.ORIGINE})" if r.TYPE_FOURNISSEUR.startswith("Fournisseur")
           else f"{r.OBJET} · {k[-6:]}" for k, r in fou.iterrows()}
NOM_ART = art.set_index("MATNR").DESIGNATION
rec = mseg[mseg.EBELN.notna()].copy()
rec["Q"] = np.where(rec.BWART == "122", -rec.MENGE, rec.MENGE)
r101 = rec[rec.BWART == "101"].groupby(["EBELN", "EBELP"]).BUDAT_MKPF.agg(["min", "max"])
rq = rec.groupby(["EBELN", "EBELP"]).Q.sum()
qm = lire("QMEL")
nc = qm[qm.QMART == "F2"].groupby("EBELN").size()
mode_el = likp[likp.LFART == "EL"].groupby("VGBEL").ZZMODE.first()
a = ekpo.merge(ekko[["EBELN", "LIFNR", "BEDAT", "INCO1", "WAERS"]], on="EBELN", suffixes=("", "_K")).merge(
    eket[["EBELN", "EBELP", "EINDT"]], on=["EBELN", "EBELP"])
idx = pd.MultiIndex.from_frame(a[["EBELN", "EBELP"]])
achats = pd.DataFrame({
    "COMMANDE": a.EBELN, "POSTE": a.EBELP, "DATE": a.BEDAT, "MOIS": mois(a.BEDAT),
    "FOURNISSEUR": a.LIFNR.map(NOM_FOU), "ORIGINE": a.LIFNR.map(fou.ORIGINE), "INCOTERM": a.INCO1,
    "DEVISE": a.WAERS_K, "MODE": a.EBELN.map(mode_el), "COMPOSANT": a.MATNR.map(NOM_ART),
    "QTE_CMD": a.MENGE, "UNITE": a.MEINS, "MONTANT_MAD": a.MONTANT_MAD, "PRIX_U_MAD": a.MONTANT_MAD / a.MENGE,
    "DATE_PROMISE": a.EINDT, "DATE_RECEPTION": r101["max"].reindex(idx).values,
    "QTE_RECUE": rq.reindex(idx).values, "NB_NON_CONFORMITES": a.EBELN.map(nc).fillna(0),
})
achats["DELAI_J"] = (achats.DATE_RECEPTION - achats.DATE).dt.days
achats["RETARD_J"] = (achats.DATE_RECEPTION - achats.DATE_PROMISE).dt.days
achats["A_L_HEURE"] = (achats.RETARD_J <= 0).astype(float).where(achats.RETARD_J.notna())
achats["TAUX_RECU"] = achats.QTE_RECUE / achats.QTE_CMD
achats["STATUT"] = np.where(achats.DATE_RECEPTION.isna(), "Non reçue au 31/12", "Reçue")
ecrire("achats", achats)

# Livraisons entrantes : délai porte-à-porte et frais d'import
rseg = lire("RSEG")
jal = lire("ZIMP_JALONS")
el = likp[likp.LFART == "EL"].copy()
frais = rseg.pivot_table(index="VBELN_IM", columns="KSCHL", values="WRBTR", aggfunc="sum").fillna(0)
frais.columns = [lib("KSCHL").get(k, k).replace("Import : ", "").upper().replace(" ", "_") for k in frais.columns]
pe = ekpo.set_index(["EBELN", "EBELP"])
lpe = lips[lips.VBELN.isin(el.VBELN)].copy()
lpe["EBELP"] = lpe.VGPOS.str.zfill(5)
k = pd.MultiIndex.from_arrays([lpe.VGBEL, lpe.EBELP])
lpe["VAL"] = lpe.LFIMG * (pe.MONTANT_MAD / pe.MENGE).reindex(k).values
dep = jal[jal.JALON == "01"].set_index("VBELN")
arr = jal[jal.LIBELLE == "arrivée à l'usine"].set_index("VBELN")
cout_usine = vttp[["TKNUM", "VBELN"]].assign(C=lambda d: d.TKNUM.map(cout)).groupby("VBELN").C.sum()
imp = pd.DataFrame({
    "LIVRAISON": el.VBELN, "COMMANDE": el.VGBEL, "FOURNISSEUR": el.LIFNR.map(NOM_FOU),
    "ORIGINE": el.LIFNR.map(fou.ORIGINE), "MODE": el.ZZMODE, "CONTENEURS": el.ZZCONT, "POIDS_KG": el.BTGEW,
    "DATE_DEPART": el.VBELN.map(dep.DATE_REELLE), "DATE_ARRIVEE": el.VBELN.map(arr.DATE_REELLE),
    "ARRIVEE_PREVUE": el.VBELN.map(arr.DATE_PREVUE), "VALEUR_MAD": el.VBELN.map(lpe.groupby("VBELN").VAL.sum()),
    "TRANSPORT_USINE": el.VBELN.map(cout_usine).fillna(0),
})
imp["COMPOSANTS"] = imp.LIVRAISON.map(lpe.groupby("VBELN").ARKTX.agg(lambda s: " | ".join(sorted(set(s)))))
imp = imp.merge(frais, left_on="LIVRAISON", right_index=True, how="left")
fcols = list(frais.columns)
imp[fcols] = imp[fcols].fillna(0)
imp["FRAIS_IMPORT"] = imp[fcols].sum(axis=1)
imp["COUT_LOGISTIQUE"] = imp.FRAIS_IMPORT + imp.TRANSPORT_USINE
imp["TAUX_FRAIS"] = imp.COUT_LOGISTIQUE / imp.VALEUR_MAD
imp["DELAI_PORTE_A_PORTE_J"] = (imp.DATE_ARRIVEE - imp.DATE_DEPART).dt.days
imp["RETARD_J"] = (imp.DATE_ARRIVEE - imp.ARRIVEE_PREVUE).dt.days
imp["SURESTARIES"] = (imp.get("SURESTARIES", 0) > 0).astype(float)
imp["DATE"] = imp.DATE_DEPART
imp["MOIS"] = mois(imp.DATE)
ecrire("imports", imp)

j = jal.merge(el[["VBELN", "LIFNR", "ZZMODE"]], on="VBELN")
jalons = pd.DataFrame({"LIVRAISON": j.VBELN, "JALON": j.JALON + " " + j.LIBELLE, "FOURNISSEUR": j.LIFNR.map(NOM_FOU),
                       "MODE": j.ZZMODE, "DATE": j.DATE_PREVUE, "MOIS": mois(j.DATE_PREVUE),
                       "DATE_REELLE": j.DATE_REELLE, "RETARD_J": j.RETARD_J})
jalons = jalons.sort_values(["LIVRAISON", "JALON"])
jalons["DUREE_ETAPE_J"] = jalons.groupby("LIVRAISON").DATE_REELLE.diff().dt.days
ecrire("jalons", jalons)

# ============================================================================ PRODUCTION
afko, afru = lire("AFKO"), lire("AFRU")
m2 = qm[qm.QMART == "M2"]
pr = afko.merge(afru.drop(columns=["ARBPL"]), on="AUFNR")
prod = pd.DataFrame({
    "ORDRE": pr.AUFNR, "DATE": pr.GSTRI, "MOIS": mois(pr.GSTRI), "LIGNE": pr.ARBPL, "MATNR": pr.MATNR,
    "QTE_PLANIFIEE": pr.GAMNG, "QTE_PRODUITE": pr.IGMNG, "QTE_BONNE": pr.LMNGA, "QTE_REBUT": pr.XMNGA,
    "TAUX_REBUT": pr.TAUX_REBUT, "ATTEINTE_PLAN": pr.IGMNG / pr.GAMNG,
    "H_PRODUCTION": pr.ISM01, "H_CHANGEMENT": pr.ISM02, "H_ARRET_COMPOSANT": pr.ISM03, "H_TOTAL": pr.HEURES_TOTALES,
    "CADENCE_U_H": pr.LMNGA / pr.ISM01.replace(0, np.nan),
    "TAUX_PRODUCTIF": pr.ISM01 / pr.HEURES_TOTALES.replace(0, np.nan),
    "HEURES_SUP": np.where(pr.ZZHEURES_SUP, "Oui", "Non"),
    "RETARD_FIN_J": (pr.GLTRI - pr.GLTRP).dt.days,
    "NB_ARRETS": pr.AUFNR.map(m2.groupby("AUFNR").size()).fillna(0),
    "H_ARRETS_AVIS": pr.AUFNR.map(m2.groupby("AUFNR").AUZTV.sum()).fillna(0),
})
prod["TAILLE_LOT"] = pd.qcut(prod.QTE_PLANIFIEE, 4, labels=["Q1 petits lots", "Q2", "Q3", "Q4 grands lots"])
prod = seg_article(prod)
ecrire("production", prod)

ap = pd.DataFrame({"AVIS": m2.QMNUM, "DATE": m2.ERDAT, "MOIS": mois(m2.ERDAT), "LIGNE": m2.ARBPL,
                   "MOTIF": m2.QMTXT, "DUREE_H": m2.AUZTV, "ORDRE": m2.AUFNR})
ap = ap.merge(prod[["ORDRE", "PRODUIT", "SAVEUR", "FORMAT"]], on="ORDRE", how="left")
ecrire("arrets_ligne", ap)

# ============================================================================ STOCKS
mc = lire("MCHB_20260101")
mv = mseg[["BUDAT_MKPF", "MATNR", "LGORT", "UMLGO", "CHARG", "BWART", "QTE_SIGNEE"]].rename(
    columns={"BUDAT_MKPF": "DATE", "QTE_SIGNEE": "Q"})
dest = mv[mv.BWART == "311"].assign(LGORT=lambda d: d.UMLGO, Q=lambda d: -d.Q)
init = mc.assign(DATE=pd.Timestamp("2026-01-01"), Q=mc.CLABS, BWART="INIT")[["DATE", "MATNR", "LGORT", "CHARG", "BWART", "Q"]]
flux = pd.concat([init, mv.drop(columns="UMLGO"), dest.drop(columns="UMLGO")], ignore_index=True)
SORTIE = {"601": "Ventes", "641": "Navette", "261": "Consommation"}
flux["SORTIE"] = np.where(flux.BWART.isin(list(SORTIE)), -flux.Q, 0)
flux["ENTREE"] = np.where(flux.BWART.isin(["101", "651"]), flux.Q, 0)
jours = pd.date_range("2026-01-01", FIN)
d = flux.groupby(["MATNR", "LGORT", "DATE"])[["Q", "SORTIE", "ENTREE"]].sum()
out = []
for (mat, lg), x in d.groupby(level=[0, 1]):
    x = x.droplevel([0, 1]).reindex(jours, fill_value=0)
    s = pd.DataFrame({"DATE": jours, "MATNR": mat, "LGORT": lg, "STOCK": x.Q.cumsum().round(3).clip(lower=0).values,
                      "SORTIES": x.SORTIE.values, "ENTREES": x.ENTREE.values})
    s["SORTIES_MOY_30J"] = s.SORTIES.rolling(30, min_periods=1).mean()
    out.append(s)
stk = pd.concat(out)
stk["COUVERTURE_J"] = (stk.STOCK / stk.SORTIES_MOY_30J.replace(0, np.nan)).clip(upper=365)
stk["MAGASIN"] = stk.LGORT.map(MAG)
pa = art.set_index("MATNR")
stk["TYPE_ARTICLE"] = stk.MATNR.map(pa.TYPE_ARTICLE)
stk["ARTICLE"] = stk.MATNR.map(pa.DESIGNATION)
stk["SAVEUR"] = stk.MATNR.map(pa.SAVEUR)
stk["FORMAT"] = stk.MATNR.map(pa.FORMAT)
stk["UNITE"] = stk.MATNR.map(pa.UNITE)
stk["VALEUR_MAD"] = stk.STOCK * stk.MATNR.map(pa.PRIX_ACHAT_MAD_MEDIAN.fillna(pa.PRIX_NET_MEDIAN))
stk["MOIS"] = mois(stk.DATE)
stk = stk[~((stk.LGORT == "1290") & (stk.STOCK == 0) & (stk.SORTIES == 0) & (stk.ENTREES == 0))]
ecrire("stocks", stk.drop(columns=["LGORT"]))

# Lots de produits finis en stock au 31/12 et fraîcheur
lot = flux.groupby(["MATNR", "LGORT", "CHARG"]).Q.sum().round(3).reset_index()
lot = lot[(lot.Q > 0) & lot.CHARG.str.startswith("PF")]
lot["DLC"] = lot.CHARG.map(af)
lot["DLC_RESTANTE_J"] = (lot.DLC - FIN).dt.days
lot["MAGASIN"] = lot.LGORT.map(MAG)
lot = seg_article(lot.rename(columns={"Q": "STOCK"}))
lot["TRANCHE_DLC"] = pd.cut(lot.DLC_RESTANTE_J, [-999, 0, 60, 120, 180, 999],
                            labels=["Périmé", "< 60 j", "60-120 j", "120-180 j", "> 180 j"])
ecrire("lots_fin_annee", lot.drop(columns=["LGORT"]))

# Pertes et écarts de stock
pt = mseg[mseg.BWART.isin(["551", "701", "702", "122"])]
pertes = pd.DataFrame({"DATE": pt.BUDAT_MKPF, "MOIS": mois(pt.BUDAT_MKPF), "MATNR": pt.MATNR,
                       "MOUVEMENT": pt.BWART.map(lib("BWART")), "MOTIF": pt.GRUND.map(lib("GRUND")).fillna("—"),
                       "MAGASIN": pt.LGORT.map(MAG), "QTE": pt.QTE_SIGNEE})
pertes["ARTICLE"] = pertes.MATNR.map(pa.DESIGNATION)
pertes["TYPE_ARTICLE"] = pertes.MATNR.map(pa.TYPE_ARTICLE)
pertes["VALEUR_MAD"] = pertes.QTE * pertes.MATNR.map(pa.PRIX_ACHAT_MAD_MEDIAN.fillna(pa.PRIX_NET_MEDIAN))
ecrire("pertes_stock", pertes)

# ============================================================================ RETOURS
re = vbak[vbak.AUART == "RE"]
rp = vbap[vbap.VBELN.isin(re.VBELN)].merge(re[["VBELN", "AUDAT", "AUGRU", "VGBEL"]], on="VBELN")
retours = pd.DataFrame({"RETOUR": rp.VBELN, "DATE": rp.AUDAT, "MOIS": mois(rp.AUDAT),
                        "MOTIF": rp.AUGRU.map(lib("AUGRU")), "DECISION": rp.ZZDECISION, "KUNNR": rp.VBELN.map(we),
                        "MATNR": rp.MATNR, "QTE": rp.KWMENG, "MONTANT": rp.NETWR,
                        "JOURS_APRES_LIVRAISON": (rp.AUDAT - rp.VGBEL.map(likp.set_index("VBELN").PODAT)).dt.days})
ecrire("retours", seg_article(seg_client(retours, "KUNNR")))

# ============================================================================ PAIEMENTS CLIENTS
bsad, bsid = lire("BSAD"), lire("BSID")
b = pd.concat([bsad.assign(STATUT="Payée"), bsid.assign(STATUT="Ouverte au 31/12")], ignore_index=True)
b = b[b.BUDAT <= FIN]
pay = pd.DataFrame({"PIECE": b.BELNR, "FACTURE": b.XBLNR, "KUNNR": b.KUNNR, "DATE": b.BUDAT, "MOIS": mois(b.BUDAT),
                    "ECHEANCE": b.ECHEANCE, "DATE_PAIEMENT": b.AUGDT, "MONTANT_TTC": b.DMBTR,
                    "CONDITION": b.ZBD1T.astype(int).astype(str) + " jours", "STATUT": b.STATUT})
pay["DELAI_PAIEMENT_J"] = (pay.DATE_PAIEMENT - pay.DATE).dt.days
pay["RETARD_J"] = np.where(pay.STATUT == "Payée", (pay.DATE_PAIEMENT - pay.ECHEANCE).dt.days,
                           (FIN - pay.ECHEANCE).dt.days)
pay["PAYE_EN_RETARD"] = (pay.RETARD_J > 0).astype(float).where(pay.STATUT == "Payée")
pay["TRANCHE_RETARD"] = np.select(
    [pay.RETARD_J <= 0, pay.RETARD_J <= 15, pay.RETARD_J <= 30, pay.RETARD_J <= 60],
    ["Dans les délais", "1-15 j", "16-30 j", "31-60 j"], "> 60 j")
pay = seg_client(pay, "KUNNR")
ecrire("paiements", pay)

ecrire("dim_client", cli)
ecrire("dim_article", art)
print("\nTerminé :", APP)
