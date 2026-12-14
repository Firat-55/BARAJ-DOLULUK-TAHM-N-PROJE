"""01 - Kaynakları indir, dosya adı / boyut / sha256 / indirme tarihini logla.

Kurallar:
- İBB URL'leri koda gömülü değil; her çalışmada CKAN package_show ile çözülür.
- data/raw içinde dosya zaten varsa üzerine yazılmaz (ham veri değişmez).
- Başarısız indirme için alternatif yol denenmez; ne yapılacağı ekrana yazılır.
"""
import csv
import hashlib
import json
import sys
from datetime import datetime

import requests

from ortak import (F_ALLDAMS, F_IBB_DOLULUK, F_IBB_GENEL, F_IBB_YAGIS,
                   F_OPENMETEO, LOG, RAW)

CKAN = "https://data.ibb.gov.tr/api/3/action/package_show"
HEADERS = {"User-Agent": "baraj-doluluk-ders-projesi/0.1"}

IBB_KAYNAKLAR = [
    # (dosya, CKAN dataset adi, aciklama)
    (F_IBB_DOLULUK, "istanbul-barajlari-gunluk-doluluk-oranlari", "İBB baraj bazlı günlük doluluk"),
    (F_IBB_GENEL, "istanbul-dam-occupany-rates-data", "İBB İstanbul geneli doluluk"),
    (F_IBB_YAGIS, "istanbul-barajlarina-dusen-gunluk-toplam-yagis-miktari", "İBB yağış + tüketim"),
]
ALLDAMS_URL = "https://raw.githubusercontent.com/fatihki/SSReliabilityClaytonMWD/main/data/AllDams.rda"

# Open-Meteo noktalari. Omerli ve Terkos koordinatlari YAKLASIKTIR (golun genel konumu).
OM_NOKTALAR = {
    "istanbul_merkez": (41.01, 28.98),
    "omerli_yaklasik": (41.07, 29.35),
    "terkos_yaklasik": (41.33, 28.55),
}
OM_ARALIK = ("2000-01-01", "2024-12-31")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()


META = RAW / "meta"


def ckan_url(dataset):
    """Dataset'in tek kaynağının URL'sini döndürür; meta veriyi (ve varsa datastore
    alan etiketlerini) data/raw/meta altına bir kez kaydeder."""
    r = requests.get(CKAN, params={"id": dataset}, headers=HEADERS, timeout=60)
    r.raise_for_status()
    paket = r.json()["result"]
    res = paket["resources"]
    if len(res) != 1:
        raise RuntimeError(f"{dataset}: {len(res)} kaynak var, beklenen 1")
    META.mkdir(parents=True, exist_ok=True)
    mf = META / f"{dataset}.json"
    if not mf.exists():
        alanlar = None
        if res[0].get("datastore_active"):
            ds = requests.get(CKAN.replace("package_show", "datastore_search"),
                              params={"resource_id": res[0]["id"], "limit": 0},
                              headers=HEADERS, timeout=60)
            if ds.ok:
                alanlar = ds.json()["result"]["fields"]
        mf.write_text(json.dumps({"package": paket, "datastore_fields": alanlar},
                                 ensure_ascii=False, indent=2), encoding="utf-8")
    return res[0]["url"], res[0].get("last_modified") or res[0].get("created")


def indir(url, hedef, params=None):
    r = requests.get(url, params=params, headers=HEADERS, timeout=180)
    r.raise_for_status()
    hedef.write_bytes(r.content)


def openmeteo_indir(hedef):
    satirlar = None
    for ad, (lat, lon) in OM_NOKTALAR.items():
        r = requests.get(
            "https://archive-api.open-meteo.com/v1/archive",
            params={"latitude": lat, "longitude": lon, "start_date": OM_ARALIK[0],
                    "end_date": OM_ARALIK[1], "daily": "precipitation_sum",
                    "timezone": "Europe/Istanbul"},
            headers=HEADERS, timeout=180)
        r.raise_for_status()
        d = r.json()["daily"]
        if satirlar is None:
            satirlar = {"tarih": d["time"]}
        satirlar[f"{ad}_mm"] = d["precipitation_sum"]
    with open(hedef, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(satirlar.keys())
        w.writerows(zip(*satirlar.values()))
    return "https://archive-api.open-meteo.com/v1/archive (precipitation_sum)"


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    log_yeni = not LOG.exists()
    hatalar = []

    isler = []
    for dosya, dataset, acik in IBB_KAYNAKLAR:
        isler.append((dosya, acik, ("ckan", dataset)))
    isler.append((F_ALLDAMS, "AllDams (fatihki/SSReliabilityClaytonMWD)", ("url", ALLDAMS_URL)))
    isler.append((F_OPENMETEO, "Open-Meteo arşiv günlük yağış", ("openmeteo", None)))

    with open(LOG, "a", newline="", encoding="utf-8") as lf:
        w = csv.writer(lf)
        if log_yeni:
            w.writerow(["indirme_zamani", "dosya", "boyut_bayt", "sha256", "durum",
                        "kaynak_son_guncelleme", "url", "aciklama"])
        for dosya, acik, (tur, arg) in isler:
            zaman = datetime.now().isoformat(timespec="seconds")
            url, son_guncel = arg, ""
            try:
                if tur == "ckan":
                    url, son_guncel = ckan_url(arg)
                if dosya.exists():
                    durum = "mevcut_dokunulmadi"
                elif tur == "openmeteo":
                    url = openmeteo_indir(dosya)
                    durum = "indirildi"
                else:
                    indir(url, dosya)
                    durum = "indirildi"
                boyut, ozet = dosya.stat().st_size, sha256(dosya)
            except Exception as e:  # indirme hatasi: logla, alternatif deneme
                durum, boyut, ozet = f"HATA: {e}", "", ""
                hatalar.append((dosya.name, url, acik, str(e)))
            w.writerow([zaman, dosya.name, boyut, ozet, durum, son_guncel, url, acik])
            print(f"{durum:22s} {dosya.name:32s} {boyut} bayt")

    if hatalar:
        print("\nİndirilemeyen dosyalar. Tarayıcıdan indirip aşağıdaki ada kaydet:")
        for ad, url, acik, e in hatalar:
            print(f"  - {acik}\n    URL : {url}\n    Hedef: {RAW / ad}\n    Hata: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
