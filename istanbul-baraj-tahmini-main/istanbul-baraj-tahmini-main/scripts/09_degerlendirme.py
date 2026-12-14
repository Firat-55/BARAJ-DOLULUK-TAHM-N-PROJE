"""Tüm modellerin karşılaştırma tablosunu ve değerlendirme grafiklerini üretir."""
import matplotlib
matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ortak import FIG, PROCESSED, REPORT, json_oku

# Türkçe karakter desteği için standart yazı tipi
plt.rcParams["font.sans-serif"] = "DejaVu Sans"
plt.rcParams["axes.unicode_minus"] = False

OZELLIK_ETIKETLERI = {
    "mevsim_cos": "Mevsim Döngüsü (Kosinüs - Kış/Yaz)",
    "doluluk_degisim_onceki_30g": "Son 30 Günlük Doluluk Değişimi (İvme)",
    "doluluk_mevcut": "Mevcut Doluluk Oranı (Doygunluk)",
    "yagis_7g_mm": "Son 7 Günlük Yağış Toplamı (mm)",
    "yagis_30g_mm": "Son 30 Günlük Yağış Toplamı (mm)",
    "mevsim_sin": "Mevsim Döngüsü (Sinüs - Bahar/Güz)",
    "yagis_90g_mm": "Son 90 Günlük Yağış Toplamı (mm)",
    "tuketim_30g_ort": "Son 30 Günlük Ort. Su Tüketimi",
}


def karsilastirma_tablosu_olustur(base_json: dict, model_json: dict) -> pd.DataFrame:
    """Tüm modellerin test kümesi metriklerini tek tabloda birleştirir."""
    test_base = base_json["metrikler"]["test"]
    test_mod = model_json["metrikler"]["test"]
    mae_pers = test_base["persistence"]["mae_puan"]

    satirlar = [
        {
            "Model": "Persistence (Hiçbir Şey Değişmez)",
            "Tur": "Referans (Alt Sınır)",
            "MAE_Puan": test_base["persistence"]["mae_puan"],
            "RMSE_Puan": test_base["persistence"]["rmse_puan"],
            "Beceri_Skoru": 0.0,
        },
        {
            "Model": "Mevsimsel Ortalama (2011-2020 Ay Ort.)",
            "Tur": "Referans (Alt Sınır)",
            "MAE_Puan": test_base["mevsimsel_ortalama"]["mae_puan"],
            "RMSE_Puan": test_base["mevsimsel_ortalama"]["rmse_puan"],
            "Beceri_Skoru": round(
                1.0 - test_base["mevsimsel_ortalama"]["mae_puan"] / mae_pers, 4
            ),
        },
        {
            "Model": "Doğrusal Regresyon (Ana Model)",
            "Tur": "Gerçek Tahmin",
            "MAE_Puan": test_mod["linreg_ana"]["mae_puan"],
            "RMSE_Puan": test_mod["linreg_ana"]["rmse_puan"],
            "Beceri_Skoru": test_mod["linreg_ana"]["beceri_skoru"],
        },
        {
            "Model": "Random Forest (Karşılaştırma)",
            "Tur": "Gerçek Tahmin (Doğrusal Olmayan)",
            "MAE_Puan": test_mod["random_forest"]["mae_puan"],
            "RMSE_Puan": test_mod["random_forest"]["rmse_puan"],
            "Beceri_Skoru": test_mod["random_forest"]["beceri_skoru"],
        },
        {
            "Model": "Doğrusal Regresyon (Senaryo: +Gelecek Yağış)",
            "Tur": "Senaryo Analizi",
            "MAE_Puan": test_mod["linreg_senaryo"]["mae_puan"],
            "RMSE_Puan": test_mod["linreg_senaryo"]["rmse_puan"],
            "Beceri_Skoru": test_mod["linreg_senaryo"]["beceri_skoru"],
        },
    ]
    return pd.DataFrame(satirlar)


def grafik_test_tahmin(test_df: pd.DataFrame, cikti_yolu) -> None:
    """1. Grafik: Test döneminin tamamında gerçek vs tahmin edilen doluluk."""
    hedef_tarih = test_df.index + pd.Timedelta(days=30)

    fig, ax = plt.subplots(figsize=(13, 5.5), dpi=150)
    ax.plot(
        hedef_tarih,
        test_df["hedef_doluluk_30g"] * 100,
        label="Gerçek Doluluk (%)",
        color="#111827",
        linewidth=2.2,
    )
    ax.plot(
        hedef_tarih,
        test_df["linreg_ana_doluluk"] * 100,
        label="Ana Doğrusal Regresyon Tahmini (30g Önceden)",
        color="#2563EB",
        linewidth=1.8,
    )
    ax.plot(
        hedef_tarih,
        test_df["linreg_senaryo_doluluk"] * 100,
        label="Senaryo Modeli (+Gelecek 30g Yağış)",
        color="#059669",
        linewidth=1.4,
        linestyle="--",
        alpha=0.85,
    )
    ax.plot(
        hedef_tarih,
        test_df["persistence_doluluk"] * 100,
        label="Persistence (30g Önceki Değer)",
        color="#9CA3AF",
        linewidth=1.2,
        linestyle=":",
    )

    ax.set_title(
        "Test Dönemi (2022–2024): İstanbul Büyük Dört Baraj Doluluk Tahmini (30 Gün Ufuk)",
        fontsize=12,
        fontweight="bold",
        pad=12,
    )
    ax.set_ylabel("Toplam Doluluk Oranı (%)", fontsize=10)
    ax.set_xlabel("Hedef Tarih (Tahmin Günü + 30 Gün)", fontsize=10)
    ax.set_ylim(0, 100)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    plt.xticks(rotation=30)
    ax.legend(loc="upper right", frameon=True, fontsize=9)

    plt.tight_layout()
    plt.savefig(cikti_yolu)
    plt.close(fig)


def grafik_2023_kuraklik(test_df: pd.DataFrame, cikti_yolu) -> None:
    """2. Grafik: 2023 kuraklık dönemine yakınlaştırılmış görünüm."""
    hedef_tarih = test_df.index + pd.Timedelta(days=30)
    maske = (hedef_tarih >= "2023-01-01") & (hedef_tarih <= "2024-02-18")
    alt = test_df.loc[maske]
    alt_tarih = hedef_tarih[maske]

    fig, ax = plt.subplots(figsize=(12, 5.2), dpi=150)
    ax.plot(
        alt_tarih,
        alt["hedef_doluluk_30g"] * 100,
        label="Gerçek Doluluk (%)",
        color="#111827",
        linewidth=2.4,
    )
    ax.plot(
        alt_tarih,
        alt["linreg_ana_doluluk"] * 100,
        label="Ana Doğrusal Regresyon Tahmini",
        color="#DC2626",
        linewidth=2.0,
    )
    ax.plot(
        alt_tarih,
        alt["linreg_senaryo_doluluk"] * 100,
        label="Senaryo Modeli (+Gelecek Yağış)",
        color="#059669",
        linewidth=1.5,
        linestyle="--",
    )
    ax.plot(
        alt_tarih,
        alt["persistence_doluluk"] * 100,
        label="Persistence (Hiçbir Şey Değişmez)",
        color="#6B7280",
        linewidth=1.3,
        linestyle=":",
    )

    ax.set_title(
        "2023 Kuraklık Dönemi Yakınlaştırması: Model Düşüşü ve Toparlanmayı Yakaladı mı?",
        fontsize=12,
        fontweight="bold",
        pad=12,
    )
    ax.set_ylabel("Toplam Doluluk Oranı (%)", fontsize=10)
    ax.set_xlabel("Hedef Tarih (2023 – 2024 Başları)", fontsize=10)
    ax.set_ylim(10, 65)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=1))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m.%Y"))
    plt.xticks(rotation=30)
    ax.legend(loc="upper right", frameon=True, fontsize=9)

    plt.tight_layout()
    plt.savefig(cikti_yolu)
    plt.close(fig)


def grafik_katsayilar(model_json: dict, cikti_yolu) -> None:
    """3. Grafik: Ana doğrusal regresyonun standartlaştırılmış katsayıları."""
    katsayilar = model_json["linreg_ana"]["katsayilar_standart_puan"]
    sirali = sorted(katsayilar.items(), key=lambda x: abs(x[1]))

    etiketler = [OZELLIK_ETIKETLERI.get(k, k) for k, _ in sirali]
    degerler = [v for _, v in sirali]
    renkler = ["#2563EB" if v >= 0 else "#DC2626" for v in degerler]

    fig, ax = plt.subplots(figsize=(11, 5.2), dpi=150)
    cubuklar = ax.barh(etiketler, degerler, color=renkler, height=0.6)
    ax.axvline(0, color="#111827", linewidth=1.0)

    for cubuk, val in zip(cubuklar, degerler):
        hizalama = "left" if val >= 0 else "right"
        kayma = 0.08 if val >= 0 else -0.08
        ax.text(
            val + kayma,
            cubuk.get_y() + cubuk.get_height() / 2,
            f"{val:+.2f} puan",
            va="center",
            ha=hizalama,
            fontsize=9,
            fontweight="bold",
        )

    ax.set_title(
        "Ana Doğrusal Regresyon Katsayıları (1 Standart Sapma Değişimin 30 Günlük Etkisi)",
        fontsize=11.5,
        fontweight="bold",
        pad=12,
    )
    ax.set_xlabel("30 Günlük Doluluk Değişimine Etkisi (Puan)", fontsize=10)
    ax.set_xlim(min(degerler) - 1.1, max(degerler) + 1.1)
    ax.grid(True, axis="x", linestyle="--", alpha=0.35)

    plt.tight_layout()
    plt.savefig(cikti_yolu)
    plt.close(fig)


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    REPORT.mkdir(parents=True, exist_ok=True)

    base_tahmin = pd.read_csv(PROCESSED / "baseline_tahminler.csv", parse_dates=["tarih"]).set_index("tarih")
    mod_tahmin = pd.read_csv(PROCESSED / "model_tahminler.csv", parse_dates=["tarih"]).set_index("tarih")
    base_json = json_oku(REPORT / "baseline_sonuclar.json")
    model_json = json_oku(REPORT / "model_sonuclar.json")

    birlesik = mod_tahmin.join(
        base_tahmin[["persistence_doluluk", "mevsimsel_doluluk"]], how="inner"
    )
    test_df = birlesik[birlesik["kume"] == "test"].copy()

    # 1. Karşılaştırma tablosu
    tablo = karsilastirma_tablosu_olustur(base_json, model_json)
    tablo_csv = REPORT / "karsilastirma_tablosu.csv"
    tablo.to_csv(tablo_csv, index=False)

    # 2. Grafikler
    g1 = FIG / "01_test_tahmin_vs_gercek.png"
    g2 = FIG / "02_2023_kuraklik_yakinlastirma.png"
    g3 = FIG / "03_regresyon_katsayilari.png"

    grafik_test_tahmin(test_df, g1)
    grafik_2023_kuraklik(test_df, g2)
    grafik_katsayilar(model_json, g3)

    print("=== TEST KÜMESİ KARŞILAŞTIRMA TABLOSU (2022 - 19.01.2024) ===")
    print(tablo.to_string(index=False))
    print("\nOluşturulan dosyalar:")
    print(f"  - Tablo : {tablo_csv}")
    print(f"  - Grafik: {g1}")
    print(f"  - Grafik: {g2}")
    print(f"  - Grafik: {g3}")


if __name__ == "__main__":
    main()