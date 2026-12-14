"""Scriptlerin paylaştığı yollar ve sabitler."""
import re
import sys
from pathlib import Path

# Windows konsolu cp1254; Turkce karakterler bozulmasin.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

KOK = Path(__file__).resolve().parents[1]
RAW = KOK / "data" / "raw"
PROCESSED = KOK / "data" / "processed"
REPORT = KOK / "report"
FIG = REPORT / "fig"
LOG = KOK / "data" / "indirme_log.csv"

# Ham dosya adlari (01_indir.py bu adlarla kaydeder)
F_IBB_DOLULUK = RAW / "ibb_baraj_gunluk_doluluk.xlsx"
F_IBB_GENEL = RAW / "ibb_genel_doluluk.csv"
F_IBB_YAGIS = RAW / "ibb_yagis_tuketim.xlsx"
F_ALLDAMS = RAW / "AllDams.rda"
F_OPENMETEO = RAW / "openmeteo_gunluk_yagis.csv"

# Kapasiteler (milyon m3). Kaynak: kullanicinin onceki calismasi; Omerli = toplam - digerleri.
KAPASITE_TOPLAM = 868.68
KAPASITE = {
    "Darlik": 107.5,
    "Elmali": 9.6,
    "Terkos": 162.241,
    "Alibey": 34.143,
    "Buyukcekmece": 148.943,
    "Sazlidere": 88.73,
    "Istrancalar": 6.231,
    "Kazandere": 17.424,
    "Pabucdere": 58.5,
}
KAPASITE["Omerli"] = round(KAPASITE_TOPLAM - sum(KAPASITE.values()), 3)

# ISKI 15 Nisan Istanbul geneli doluluk (%), kullanicinin verdigi degerler
ISKI_15_NISAN = {
    2014: 32.95, 2015: 97.32, 2016: 86.69, 2017: 87.38, 2018: 91.21,
    2019: 92.93, 2020: 70.07, 2021: 80.48, 2022: 87.91,
}

BUYUK_DORT = ["Omerli", "Darlik", "Terkos", "Buyukcekmece"]

# Rapor ve mesajlarda gosterilecek adlar (kod icinde ASCII anahtarlar kullanilir)
GORUNEN = {
    "Omerli": "Ömerli", "Darlik": "Darlık", "Elmali": "Elmalı", "Terkos": "Terkos",
    "Alibey": "Alibey", "Buyukcekmece": "Büyükçekmece", "Sazlidere": "Sazlıdere",
    "Istrancalar": "Istrancalar", "Kazandere": "Kazandere", "Pabucdere": "Pabuçdere",
}


def gorunen_adlar(metin: str) -> str:
    """Metindeki ASCII baraj anahtarlarini Turkce adlariyla degistirir."""
    return re.sub(r"\b(" + "|".join(GORUNEN) + r")\b", lambda m: GORUNEN[m.group(1)], metin)


def ascii_ad(s: str) -> str:
    """Türkçe baraj adlarını ASCII anahtara çevirir: 'Ömerli' -> 'Ömerli'."""
    tablo = str.maketrans("ÇĞİÖŞÜçğıöşüÂâÎî", "CGIOSUcgiosuAaIi")
    s = str(s).strip().translate(tablo)
    return "".join(ch for ch in s if ch.isalnum())


def baraj_anahtar(s: str) -> str | None:
    """Sütun adını bilinen baraj anahtarina eşleştirir, eşleşmezse None."""
    a = ascii_ad(s).lower()
    for k in list(KAPASITE):
        if a.startswith(k.lower()[:5]):
            return k
    if a.startswith("ist") and "ranca" in a:  # 'Istrancalar' ve 'İstırancalar'
        return "Istrancalar"
    return None


# ---------------------------------------------------------------- okuyucular
# Ham dosyalari sadece okur; normallestirme bellekte yapilir.
import json  # noqa: E402

import pandas as pd  # noqa: E402


def _tarih_coz(seri: pd.Series) -> pd.Series:
    """Karışık tip tarih sütunu: datetime nesneleri + 'g.a.yyyy' metinleri."""
    def tek(v):
        if isinstance(v, str):
            return pd.to_datetime(v.strip(), format="%d.%m.%Y")
        return pd.Timestamp(v)
    return seri.map(tek).astype("datetime64[ns]")


def _baraj_sutunlari(df: pd.DataFrame) -> dict:
    ad = {}
    for c in df.columns:
        k = baraj_anahtar(c)
        if k is None and ascii_ad(c).lower().startswith("bcekmece"):
            k = "Buyukcekmece"
        if k:
            ad[c] = k
    return ad


def oku_ibb_doluluk() -> pd.DataFrame:
    d = pd.read_excel(F_IBB_DOLULUK)
    metin = d["Tarih"].map(lambda v: isinstance(v, str))
    metin_aralik = (d.loc[metin, "Tarih"].iloc[0], d.loc[metin, "Tarih"].iloc[-1]) if metin.any() else None
    d["Tarih"] = _tarih_coz(d["Tarih"])
    d = d.rename(columns=_baraj_sutunlari(d)).set_index("Tarih")[sorted(KAPASITE)]
    d.attrs["metin_tarih_sayisi"] = int(metin.sum())
    d.attrs["metin_tarih_aralik"] = metin_aralik
    return d


def oku_alldams() -> pd.DataFrame:
    import pyreadr
    a = pyreadr.read_r(F_ALLDAMS)["AllDams"]
    a["Tarih"] = pd.to_datetime(a["Date"])
    return a.set_index("Tarih")[sorted(KAPASITE)]


def oku_ibb_genel() -> pd.DataFrame:
    g = pd.read_csv(F_IBB_GENEL, parse_dates=["DATE"])
    return g.rename(columns={"DATE": "Tarih", "GENERAL_DAM_OCCUPANCY_RATE": "genel_yuzde",
                             "GENERAL_DAM_RESERVED_WATER": "rezerv_milyon_m3"}).set_index("Tarih")


def oku_yagis() -> tuple[pd.DataFrame, pd.Series, list]:
    """(baraj yağışları, tüketim m3/gün, ham sütun adları) döndürür."""
    y = pd.read_excel(F_IBB_YAGIS)
    ham = list(y.columns)
    tuk_sutun = [c for c in y.columns if "ketim" in str(c)]
    assert len(tuk_sutun) == 1, tuk_sutun
    y["Tarih"] = _tarih_coz(y["Tarih"])
    y = y.set_index("Tarih")
    tuketim = y[tuk_sutun[0]].rename("tuketim_m3_gun")
    yag = y.rename(columns=_baraj_sutunlari(y.reset_index()))[sorted(KAPASITE)]
    return yag, tuketim, ham


def oku_openmeteo() -> pd.DataFrame:
    return pd.read_csv(F_OPENMETEO, parse_dates=["tarih"]).set_index("tarih")


def istanbul_geneli(dol: pd.DataFrame) -> pd.Series:
    """Kapasite ağırlıklı İstanbul geneli doluluk oranı (0-1)."""
    w = pd.Series(KAPASITE)
    return (dol[w.index] * w).sum(axis=1, min_count=len(w)) / KAPASITE_TOPLAM


def json_yaz(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def json_oku(path):
    return json.loads(path.read_text(encoding="utf-8"))
