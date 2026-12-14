"""Doğrusal regresyon (ana ve senaryo) ile karşılaştırma amaçlı Random Forest modellerini eğitir."""
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import StandardScaler

from ortak import PROCESSED, REPORT, json_yaz

ANA_OZELLIKLER = [
    "doluluk_mevcut",
    "doluluk_degisim_onceki_30g",
    "yagis_7g_mm",
    "yagis_30g_mm",
    "yagis_90g_mm",
    "tuketim_30g_ort",
    "mevsim_sin",
    "mevsim_cos",
]

SENARYO_OZELLIKLER = ANA_OZELLIKLER + ["senaryo_gelecek_30g_yagis_mm"]


def metrik_hesapla(gercek_degisim: pd.Series, tahmin_degisim: np.ndarray) -> dict:
    """MAE, RMSE ve Persistence'a göre Beceri Skorunu puan (0-100) cinsinden hesaplar."""
    hata_puan = (tahmin_degisim - gercek_degisim) * 100.0
    mae = float(np.abs(hata_puan).mean())
    rmse = float(np.sqrt(np.mean(hata_puan ** 2)))
    mae_persistence = float(np.abs(gercek_degisim * 100.0).mean())
    beceri = float(1.0 - (mae / mae_persistence))
    return {
        "mae_puan": round(mae, 4),
        "rmse_puan": round(rmse, 4),
        "beceri_skoru": round(beceri, 4),
    }


def linreg_egit(df: pd.DataFrame, ozellik_listesi: list[str]) -> tuple[np.ndarray, dict]:
    """Yalnızca eğitim kümesinde ölçekleyici ve doğrusal regresyonu eğitir."""
    egitim = df[df["kume"] == "egitim"]

    olcekleyici = StandardScaler()
    X_egitim = olcekleyici.fit_transform(egitim[ozellik_listesi])
    y_egitim = egitim["hedef_degisim_30g"].to_numpy()

    model = LinearRegression()
    model.fit(X_egitim, y_egitim)

    X_tum = olcekleyici.transform(df[ozellik_listesi])
    tahmin_tum = model.predict(X_tum)

    # Standartlaştırılmış (1 standart sapma değişimin puan etkisi) ve ham katsayılar
    std_katsayilar = {
        ad: round(float(k * 100.0), 4)
        for ad, k in zip(ozellik_listesi, model.coef_)
    }
    ham_katsayilar = {
        ad: round(float((k / s) * 100.0), 6)
        for ad, k, s in zip(ozellik_listesi, model.coef_, olcekleyici.scale_)
    }

    detay = {
        "katsayilar_standart_puan": std_katsayilar,
        "katsayilar_ham_puan": ham_katsayilar,
    }
    return tahmin_tum, detay


def rf_egit(df: pd.DataFrame, ozellik_listesi: list[str]) -> tuple[np.ndarray, dict]:
    """Doğrulama kümesinde (2021) en iyi ağaç derinliğini seçip Random Forest eğitir."""
    egitim = df[df["kume"] == "egitim"]
    dogrulama = df[df["kume"] == "dogrulama"]

    X_egitim = egitim[ozellik_listesi]
    y_egitim = egitim["hedef_degisim_30g"]
    X_dog = dogrulama[ozellik_listesi]
    y_dog = dogrulama["hedef_degisim_30g"]

    en_iyi_mae = float("inf")
    en_iyi_ayar = None
    en_iyi_model = None

    for derinlik in [4, 6, 8, 12, None]:
        for min_yaprak in [5, 15, 30]:
            rf = RandomForestRegressor(
                n_estimators=300,
                max_depth=derinlik,
                min_samples_leaf=min_yaprak,
                random_state=42,
                n_jobs=-1,
            )
            rf.fit(X_egitim, y_egitim)
            dog_tahmin = rf.predict(X_dog)
            mae = metrik_hesapla(y_dog, dog_tahmin)["mae_puan"]
            if mae < en_iyi_mae:
                en_iyi_mae = mae
                en_iyi_ayar = {"max_depth": derinlik, "min_samples_leaf": min_yaprak}
                en_iyi_model = rf

    tahmin_tum = en_iyi_model.predict(df[ozellik_listesi])
    detay = {
        "secilen_ayarlar": en_iyi_ayar,
        "dogrulama_mae_puan": en_iyi_mae,
    }
    return tahmin_tum, detay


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

    # 1. Ana Doğrusal Regresyon
    tahmin_ana, detay_ana = linreg_egit(df, ANA_OZELLIKLER)
    tahminler["linreg_ana_degisim"] = tahmin_ana
    tahminler["linreg_ana_doluluk"] = df["doluluk_mevcut"] + tahmin_ana

    # 2. Senaryo Doğrusal Regresyon (gelecek 30g yağış bilgisiyle)
    tahmin_senaryo, detay_senaryo = linreg_egit(df, SENARYO_OZELLIKLER)
    tahminler["linreg_senaryo_degisim"] = tahmin_senaryo
    tahminler["linreg_senaryo_doluluk"] = df["doluluk_mevcut"] + tahmin_senaryo

    # 3. Random Forest (karşılaştırma)
    tahmin_rf, detay_rf = rf_egit(df, ANA_OZELLIKLER)
    tahminler["rf_ana_degisim"] = tahmin_rf
    tahminler["rf_ana_doluluk"] = df["doluluk_mevcut"] + tahmin_rf

    sonuclar = {
        "linreg_ana": detay_ana,
        "linreg_senaryo": detay_senaryo,
        "random_forest": detay_rf,
        "metrikler": {},
    }

    model_kolonlari = {
        "linreg_ana": "linreg_ana_degisim",
        "linreg_senaryo": "linreg_senaryo_degisim",
        "random_forest": "rf_ana_degisim",
    }

    for kume_adi in ["egitim", "dogrulama", "test"]:
        alt = tahminler[tahminler["kume"] == kume_adi]
        sonuclar["metrikler"][kume_adi] = {
            model_adi: metrik_hesapla(alt["hedef_degisim_30g"], alt[kolon].to_numpy())
            for model_adi, kolon in model_kolonlari.items()
        }

    tahminler.round(6).to_csv(
        PROCESSED / "model_tahminler.csv", date_format="%Y-%m-%d", index_label="tarih"
    )
    json_yaz(REPORT / "model_sonuclar.json", sonuclar)

    print("=== MODEL SONUÇLARI (TEST KÜMESİ: 2022 - 19.01.2024) ===")
    test_m = sonuclar["metrikler"]["test"]
    for ad, m in test_m.items():
        print(
            f"{ad:16s} | MAE: {m['mae_puan']:.2f} puan | "
            f"RMSE: {m['rmse_puan']:.2f} | Beceri Skoru: {m['beceri_skoru']:.3f}"
        )

    print("\n=== ANA DOĞRUSAL REGRESYON STANDART KATSAYILARI (Puan Etkisi) ===")
    for ozellik, deger in sorted(
        detay_ana["katsayilar_standart_puan"].items(), key=lambda x: abs(x[1]), reverse=True
    ):
        print(f"  {ozellik:28s}: {deger:+.2f} puan")


if __name__ == "__main__":
    main()