"""model_veri.csv dosyasından regresyon girdilerini ve 30 günlük hedef değişimi üretir."""
import numpy as np
import pandas as pd

from ortak import BUYUK_DORT, KAPASITE, PROCESSED, json_yaz


def main() -> None:
    m = (
        pd.read_csv(PROCESSED / "model_veri.csv", parse_dates=["tarih"])
        .set_index("tarih")
        .sort_index()
    )

    # 1. Dört büyük barajın kapasite ağırlıklı günlük yağışı (mm)
    agirliklar = pd.Series({b: KAPASITE[b] for b in BUYUK_DORT})
    yagis_df = pd.DataFrame({b: m[f"yagis_{b.lower()}_mm"] for b in BUYUK_DORT})
    yagis_agirlikli = (yagis_df * agirliklar).sum(axis=1) / agirliklar.sum()

    ozellikler = pd.DataFrame(index=m.index)

    # 2. Geçmişe dönük girdiler (yalnızca t gününe kadar bilinen bilgi)
    ozellikler["doluluk_mevcut"] = m["doluluk_buyuk_dort"]
    ozellikler["doluluk_degisim_onceki_30g"] = (
        m["doluluk_buyuk_dort"] - m["doluluk_buyuk_dort"].shift(30)
    )
    ozellikler["yagis_7g_mm"] = yagis_agirlikli.rolling(7).sum()
    ozellikler["yagis_30g_mm"] = yagis_agirlikli.rolling(30).sum()
    ozellikler["yagis_90g_mm"] = yagis_agirlikli.rolling(90).sum()
    ozellikler["tuketim_30g_ort"] = m["tuketim_m3_gun"].rolling(30, min_periods=25).mean()

    # 3. Mevsim döngüsü (31 Aralık - 1 Ocak sürekliliği)
    yil_gunu = m.index.dayofyear
    ozellikler["mevsim_sin"] = np.sin(2 * np.pi * yil_gunu / 365.0)
    ozellikler["mevsim_cos"] = np.cos(2 * np.pi * yil_gunu / 365.0)

    # 4. Senaryo modeli (6.2) için gelecek 30 günün gerçekleşen yağış toplamı
    ozellikler["senaryo_gelecek_30g_yagis_mm"] = (
        yagis_agirlikli.rolling(30).sum().shift(-30)
    )

    # 5. Hedef değişkenler: 30 gün sonraki doluluk ve 30 günlük değişim (Delta)
    ozellikler["hedef_doluluk_30g"] = m["doluluk_buyuk_dort"].shift(-30)
    ozellikler["hedef_degisim_30g"] = (
        ozellikler["hedef_doluluk_30g"] - ozellikler["doluluk_mevcut"]
    )

    # İlk 90 günü (pencere ısınması) ve son 30 günü (30 gün sonrası yok) çıkar
    ozellikler = ozellikler.iloc[90:-30].copy()

    # 6. Kronolojik küme etiketleri
    yil = ozellikler.index.year
    ozellikler["kume"] = np.select(
        [
            yil <= 2020,
            yil == 2021,
            (yil >= 2022) & (ozellikler.index <= "2024-01-19"),
        ],
        ["egitim", "dogrulama", "test"],
        default="disarida",
    )

    assert (ozellikler["kume"] != "disarida").all(), "Aralık dışı tarih oluştu!"
    assert ozellikler.isna().sum().sum() == 0, "Beklenmeyen NaN değer var!"

    ozellikler = ozellikler.round(6)
    cikti_yolu = PROCESSED / "ozellikler.csv"
    ozellikler.to_csv(cikti_yolu, date_format="%Y-%m-%d", index_label="tarih")

    ozet = {
        "aralik": [ozellikler.index.min(), ozellikler.index.max()],
        "toplam_satir": int(len(ozellikler)),
        "kume_dagilimi": ozellikler["kume"].value_counts().to_dict(),
        "sutunlar": list(ozellikler.columns),
    }
    json_yaz(PROCESSED / "ozellik_ozet.json", ozet)

    print(f"Kaydedildi: {cikti_yolu}")
    print(f"Tarih aralığı: {ozellikler.index.min():%d.%m.%Y} - {ozellikler.index.max():%d.%m.%Y}")
    print(f"Toplam gün: {len(ozellikler)}")
    print("Küme dağılımı:", ozet["kume_dagilimi"])


if __name__ == "__main__":
    main()