"""04 - Doluluğu yağış/tüketimle tarihe göre birleştir, temiz CSV'leri yaz.

Temizleme (sadece data/processed çıktısında, ham dosyaya dokunulmaz):
- İBB yüzde bloğu /100; 1.0000000000000024 gibi artıklar 1'e kırpılır.
- 02'nin bulduğu sorunlu dönemler NaN yapılır: tüm satır hatası, sıfır dönemleri,
  tam dolu olmayan uzun sabit seriler, tek günlük sapmalar.
  Büyük günlük sıçramalara dokunulmaz (gerçek olabilir).
- İstanbul geneli ölçeği düzeltilmiş tam veriden hesaplanır (İSKİ ile tutan yöntem);
  sadece tüm satır hatalı gün NaN.
- Tüketimde 03'ün bulduğu kopya günler NaN.

Çıktı: data/processed/doluluk_temiz.csv, model_veri.csv, birlestirme.json
"""
import numpy as np
import pandas as pd

from ortak import (BUYUK_DORT, KAPASITE, PROCESSED, istanbul_geneli, json_oku,
                   json_yaz, oku_ibb_doluluk, oku_yagis)

NAN_TURLERI = {"tum_satir_hatali", "sifir", "sabit_seri", "tek_gun_sicrama"}


def main():
    sorunlu = pd.read_csv(PROCESSED / "sorunlu_donemler.csv", parse_dates=["baslangic", "bitis"])
    yk = json_oku(PROCESSED / "yagis_kontrol.json")

    # ------------------------------------------------ doluluk
    d = oku_ibb_doluluk()
    yuzde = d.max(axis=1) > 1.5
    d.loc[yuzde] = d.loc[yuzde] / 100
    d = d.clip(upper=1.0)
    olcekli = d.copy()

    nan_sayac = {}
    for _, r in sorunlu[sorunlu["tur"].isin(NAN_TURLERI)].iterrows():
        sutunlar = list(d.columns) if r["baraj"] == "TUMU" else [r["baraj"]]
        d.loc[r["baslangic"]:r["bitis"], sutunlar] = np.nan
        nan_sayac[r["tur"]] = nan_sayac.get(r["tur"], 0) + r["gun"] * len(sutunlar)

    ist = istanbul_geneli(olcekli)
    for g in sorunlu.loc[sorunlu["tur"] == "tum_satir_hatali", "baslangic"]:
        ist.loc[g] = np.nan
    d["istanbul_geneli"] = ist
    d.round(6).to_csv(PROCESSED / "doluluk_temiz.csv", date_format="%Y-%m-%d", index_label="tarih")

    # ------------------------------------------------ yagis / tuketim
    yag, tuk, _ = oku_yagis()
    tuk = tuk.astype(float)
    tuk.loc[pd.to_datetime(yk["tuketim_kopya"])] = np.nan

    # ------------------------------------------------ birlestirme
    bas = max(d.index.min(), yag.index.min())
    bit = min(d.index.max(), yag.index.max())
    m = pd.DataFrame(index=pd.date_range(bas, bit, name="tarih"))
    for b in BUYUK_DORT:
        m[f"doluluk_{b.lower()}"] = d[b]
    # Buyuk dort barajin kapasite agirlikli toplam dolulugu
    w = pd.Series({b: KAPASITE[b] for b in BUYUK_DORT})
    m["doluluk_buyuk_dort"] = (d[BUYUK_DORT] * w).sum(axis=1, min_count=4) / w.sum()
    m["doluluk_istanbul_geneli"] = d["istanbul_geneli"]
    for b in BUYUK_DORT:
        m[f"yagis_{b.lower()}_mm"] = yag[b]
    m["yagis_10_baraj_ort_mm"] = yag.mean(axis=1)
    m["tuketim_m3_gun"] = tuk
    m = m.round(6)
    m.to_csv(PROCESSED / "model_veri.csv", date_format="%Y-%m-%d")

    ozet = {
        "doluluk_aralik": [d.index.min(), d.index.max()],
        "yagis_aralik": [yag.index.min(), yag.index.max()],
        "cakisan_aralik": [bas, bit], "cakisan_gun": len(m),
        "doluluk_nan_hucre": {k: int(v) for k, v in nan_sayac.items()},
        "model_veri_nan": m.isna().sum().astype(int).to_dict(),
        "model_veri_sutunlar": list(m.columns),
        "doluluk_temiz_nan": d.isna().sum().astype(int).to_dict(),
    }
    json_yaz(PROCESSED / "birlestirme.json", ozet)
    print(f"Çakışan aralık: {bas:%d.%m.%Y} - {bit:%d.%m.%Y}, {len(m)} gün")
    print("NaN yapılan doluluk hücreleri:", ozet["doluluk_nan_hucre"])
    print("model_veri.csv NaN:", {k: v for k, v in ozet["model_veri_nan"].items() if v})
    print("doluluk_temiz.csv NaN:", {k: v for k, v in ozet["doluluk_temiz_nan"].items() if v})


if __name__ == "__main__":
    main()
