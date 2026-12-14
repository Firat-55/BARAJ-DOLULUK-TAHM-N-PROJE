"""Referans (alt sınır) modellerini kurar ve MAE/RMSE hatalarını hesaplar."""
import numpy as np
import pandas as pd

from ortak import PROCESSED, REPORT, json_yaz


def hata_metrikleri(gercek_degisim: pd.Series, tahmin_degisim: pd.Series) -> dict:
    """0-1 ölçeğindeki değişim farklarını puan (0-100) cinsinden MAE ve RMSE olarak döndürür."""
    hata_puan = (tahmin_degisim - gercek_degisim) * 100.0
    mae = float(np.abs(hata_puan).mean())
    rmse = float(np.sqrt(np.mean(hata_puan ** 2)))
    return {"mae_puan": round(mae, 4), "rmse_puan": round(rmse, 4)}


def main() -> None:
    df = (
        pd.read_csv(PROCESSED / "ozellikler.csv", parse_dates=["tarih"])
        .set_index("tarih")
        .sort_index()
    )

    tahminler = pd.DataFrame(index=df.index)
    tahminler["kume"] = df["kume"]
    tahminler["doluluk_mevcut"] = df["doluluk_mevcut"]
    tahminler["hedef_doluluk_30g"] = df["hedef_doluluk_30g"]
    tahminler["hedef_degisim_30g"] = df["hedef_degisim_30g"]

    # 1. Persistence modeli: "30 gün sonra doluluk değişmez" (Delta = 0)
    tahminler["persistence_degisim"] = 0.0
    tahminler["persistence_doluluk"] = df["doluluk_mevcut"]

    # 2. Mevsimsel ortalama modeli: Yalnızca eğitim kümesindeki (2011-2020) aylık ortalama Delta
    egitim_maskesi = df["kume"] == "egitim"
    aylik_ortalamalar = (
        df.loc[egitim_maskesi]
        .groupby(df.loc[egitim_maskesi].index.month)["hedef_degisim_30g"]
        .mean()
    )

    tahminler["mevsimsel_degisim"] = df.index.month.map(aylik_ortalamalar).astype(float)
    tahminler["mevsimsel_doluluk"] = (
        tahminler["doluluk_mevcut"] + tahminler["mevsimsel_degisim"]
    )

    # Kümelere göre hata metriklerini hesapla
    sonuclar = {
        "egitim_aylik_ort_degisim_puan": {
            int(ay): round(float(val * 100.0), 4) for ay, val in aylik_ortalamalar.items()
        },
        "metrikler": {},
    }

    for kume_adi in ["egitim", "dogrulama", "test"]:
        alt = tahminler[tahminler["kume"] == kume_adi]
        sonuclar["metrikler"][kume_adi] = {
            "gun_sayisi": int(len(alt)),
            "persistence": hata_metrikleri(alt["hedef_degisim_30g"], alt["persistence_degisim"]),
            "mevsimsel_ortalama": hata_metrikleri(alt["hedef_degisim_30g"], alt["mevsimsel_degisim"]),
        }

    # Tüm veri genelinde Persistence MAE (plan bölüm 4.3'teki ~7.41 puan kontrolü)
    sonuclar["metrikler"]["tum_veri_persistence"] = hata_metrikleri(
        tahminler["hedef_degisim_30g"], tahminler["persistence_degisim"]
    )

    tahminler.round(6).to_csv(
        PROCESSED / "baseline_tahminler.csv", date_format="%Y-%m-%d", index_label="tarih"
    )
    json_yaz(REPORT / "baseline_sonuclar.json", sonuclar)

    print("=== REFERANS MODELLER SONUÇLARI (MAE / RMSE - Puan) ===")
    for kume_adi in ["egitim", "dogrulama", "test"]:
        m = sonuclar["metrikler"][kume_adi]
        p = m["persistence"]
        mv = m["mevsimsel_ortalama"]
        print(
            f"{kume_adi.upper():10s} ({m['gun_sayisi']} gün) | "
            f"Persistence MAE: {p['mae_puan']:.2f} (RMSE: {p['rmse_puan']:.2f}) | "
            f"Mevsimsel MAE: {mv['mae_puan']:.2f} (RMSE: {mv['rmse_puan']:.2f})"
        )
    print(
        f"\nTüm veri geneli Persistence MAE: "
        f"{sonuclar['metrikler']['tum_veri_persistence']['mae_puan']:.2f} puan"
    )


if __name__ == "__main__":
    main()