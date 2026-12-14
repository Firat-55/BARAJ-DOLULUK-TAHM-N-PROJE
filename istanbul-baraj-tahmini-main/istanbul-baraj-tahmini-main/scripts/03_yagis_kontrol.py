"""03 - Yağış ve tüketim verisi kontrolü.

- Tarih aralığı, eksik/tekrarlanan gün, boş sütunlar, NaN, negatif ve aşırı değerler.
- Birim: meta verideki ifadeler + değerlerden çıkarım (yıllık toplamlar, Open-Meteo uyumu).
- Tüketim sütununun aralığı, trendi, tekrar eden dolgu değerleri, aykırı günler.

Çıktı: data/processed/yagis_kontrol.json
"""
import json

import numpy as np
import pandas as pd

from ortak import (gorunen_adlar, F_IBB_YAGIS, PROCESSED, RAW, json_yaz, oku_ibb_doluluk,
                   oku_openmeteo, oku_yagis)

ASIRI_MM = 100           # gunluk bu degerin uzeri "asiri" olarak listelenir
TUKETIM_SAPMA = 0.15     # 15 gunluk hareketli medyandan bu oranda sapma = aykiri gun
META_YAGIS = RAW / "meta" / "istanbul-barajlarina-dusen-gunluk-toplam-yagis-miktari.json"

kontroller = []


def binlik(x):
    return f"{x:,.0f}".replace(",", ".")


def kontrol(ad, durum, aciklama, bolum="Yağış"):
    aciklama = gorunen_adlar(aciklama)
    kontroller.append({"bolum": bolum, "kontrol": ad, "durum": durum, "aciklama": aciklama})
    print(f"[{durum:5s}] {bolum}/{ad}: {aciklama}")


def main():
    yag, tuk, ham_sutun = oku_yagis()
    om = oku_openmeteo()
    barajlar = list(yag.columns)

    # ------------------------------------------------ 1. tarih
    tam = pd.date_range(yag.index.min(), yag.index.max())
    eksik, tekrar = tam.difference(yag.index), int(yag.index.duplicated().sum())
    aralik = f"{yag.index.min():%d.%m.%Y} - {yag.index.max():%d.%m.%Y}"
    kontrol("Tarih aralığı ve gün sürekliliği", "Tamam" if len(eksik) == 0 and tekrar == 0 else "Hata",
            f"{len(yag)} satır, {aralik}; eksik gün {len(eksik)}, tekrarlanan gün {tekrar}.")

    dol = oku_ibb_doluluk()
    kontrol("Doluluk verisiyle zaman kapsamı", "Uyarı",
            f"Yağış/tüketim {yag.index.min():%d.%m.%Y}'de başlıyor, doluluk {dol.index.min():%d.%m.%Y}'de. "
            f"Düşünülen 2009-2024 alt kümesinin 2009-2010 kısmı için yağış ve tüketim yok.")

    # ------------------------------------------------ 2. sutunlar, NaN, negatif
    ham = pd.read_excel(F_IBB_YAGIS)
    bos = [c for c in ham.columns if ham[c].isna().all()]
    nan, neg = int(yag.isna().sum().sum()), int((yag < 0).sum().sum())
    kontrol("Eksik ve negatif değer", "Tamam" if nan == 0 and neg == 0 else "Hata",
            f"10 baraj sütununda eksik {nan}, negatif {neg}. Tamamen boş sütun: {bos} (yok sayıldı).")

    # ------------------------------------------------ 3. asiri degerler
    asiri = yag[(yag > ASIRI_MM).any(axis=1)]
    asiri_liste = []
    for g, satir in asiri.iterrows():
        om_g = om.loc[g - pd.Timedelta(days=1): g + pd.Timedelta(days=1)].max().max()
        for b in satir.index[satir > ASIRI_MM]:
            asiri_liste.append({"tarih": g, "baraj": b, "mm": float(satir[b]),
                                "diger_barajlar_max": float(satir.drop(b).max()),
                                "openmeteo_pm1gun_max": float(om_g)})
    a = pd.DataFrame(asiri_liste)
    destekli = int(((a["diger_barajlar_max"] >= 20) | (a["openmeteo_pm1gun_max"] >= 20)).sum())
    kontrol(f"Aşırı günlük yağış (> {ASIRI_MM})", "Tamam" if destekli == len(a) else "Uyarı",
            f"En yüksek {yag.max().max():.1f} ({yag.max().idxmax()}, {yag.stack().idxmax()[0]:%d.%m.%Y}). "
            f"{len(a)} hücre {ASIRI_MM}'u aşıyor; {destekli} tanesinde aynı gün başka bir baraj ya da "
            f"Open-Meteo (+-1 gün) da en az 20 gösteriyor, yani gerçek fırtına günleri.")

    # ------------------------------------------------ 4. birim
    meta = json.loads(META_YAGIS.read_text(encoding="utf-8")) if META_YAGIS.exists() else None
    metin = meta["package"]["notes"] if meta else "meta veri yok"
    etiketler = [f["info"]["label"] for f in (meta or {}).get("datastore_fields") or []
                 if f.get("info", {}).get("label") and "%" in f["info"]["label"]]
    tam_yillar = [y for y, n in yag.groupby(yag.index.year).size().items() if n >= 365]
    yt = yag.groupby(yag.index.year).sum().loc[tam_yillar]
    omt = om.groupby(om.index.year).sum().loc[tam_yillar]
    oran = float(yt.mean(axis=1).mean() / omt.mean(axis=1).mean())
    # aylik korelasyon: her baraj icin en iyi uyan Open-Meteo noktasi
    ay_ibb = yag.resample("ME").sum()
    ay_om = om.loc[yag.index.min():yag.index.max()].resample("ME").sum()
    kor = {b: {n: round(float(ay_ibb[b].corr(ay_om[n])), 3) for n in ay_om.columns} for b in barajlar}
    en_iyi = {b: max(v.values()) for b, v in kor.items()}
    birim = "mm (= kg/m2)"
    kontrol("Yağış birimi", "Uyarı",
            f"Meta veri metni '{'kg/m3' if 'kg/m3' in metin else '?'}' diyor, datastore sütun etiketleri "
            f"'Günlük Yağış Oranı (%)' diyor ({len(etiketler)} sütun). İkisi de değerlerle uyuşmuyor. "
            f"Tam yıllarda ({tam_yillar[0]}-{tam_yillar[-1]}) baraj ortalaması yıllık {yt.mean(axis=1).mean():.0f}, "
            f"Open-Meteo {omt.mean(axis=1).mean():.0f} (oran {oran:.2f}); günlük maks {yag.max().max():.0f}, yüzde olamaz. "
            f"Sonuç: birim {birim}.")
    kontrol("Open-Meteo ile uyum (aylık toplam korelasyonu)",
            "Tamam" if min(en_iyi.values()) >= 0.7 else "Uyarı",
            f"Barajlara göre en iyi uyan nokta ile r = {min(en_iyi.values()):.2f} - {max(en_iyi.values()):.2f}. "
            f"Büyük dört: " + ", ".join(f"{b} {en_iyi[b]:.2f}" for b in ["Omerli", "Darlik", "Terkos", "Buyukcekmece"])
            + ". Open-Meteo noktaları yaklaşık koordinatlı model verisi; birebir eşitlik beklenmez.")

    # ------------------------------------------------ 5. tuketim
    kontrol("Tüketim: aralık ve eksik", "Tamam" if tuk.isna().sum() == 0 and (tuk > 0).all() else "Hata",
            f"{binlik(tuk.min())} - {binlik(tuk.max())} m3/gün, ortalama {binlik(tuk.mean())}; "
            f"eksik {int(tuk.isna().sum())}, sıfır/negatif {int((tuk <= 0).sum())}.", bolum="Tüketim")
    yillik = tuk.groupby(tuk.index.year).mean()
    artis = yillik.loc[tam_yillar].diff().dropna()
    kontrol("Tüketim: yıllık trend", "Tamam" if (artis > -0.05 * yillik.mean()).all() else "Uyarı",
            f"Yıllık ortalama {yillik.loc[tam_yillar[0]]/1e6:.2f} milyon m3/gün ({tam_yillar[0]}) -> "
            f"{yillik.loc[tam_yillar[-1]]/1e6:.2f} milyon ({tam_yillar[-1]}); "
            f"{int((artis > 0).sum())}/{len(artis)} yılda artış, ani kırılma yok.", bolum="Tüketim")
    # periyodik tekrar: t == t-3 gibi kisa periyotlu kopyalar
    kopya = pd.Series(False, index=tuk.index)
    for lag in (1, 2, 3, 7):
        kopya |= tuk.eq(tuk.shift(lag))
    kopya_gun = tuk.index[kopya]
    kontrol("Tüketim: kopyalanmış dolgu değerleri", "Uyarı" if len(kopya_gun) else "Tamam",
            (f"{len(kopya_gun)} gün kendinden 1-7 gün önceki bir değerin birebir kopyası: "
             + ", ".join(f"{g:%d.%m.%Y}" for g in kopya_gun)
             + ". 01-07.01.2011 haftasi 3 günlük periyotla tekrar ediyor, dolgu veri gibi.")
            if len(kopya_gun) else "Yok.", bolum="Tüketim")
    med = tuk.rolling(15, center=True, min_periods=5).median()
    sapma = (tuk - med) / med
    aykiri = sapma[sapma.abs() > TUKETIM_SAPMA]
    kontrol(f"Tüketim: aykırı günler (15 günlük medyandan > %{TUKETIM_SAPMA*100:.0f})",
            "Uyarı" if len(aykiri) else "Tamam",
            f"{len(aykiri)} gün, hepsi {'düşüş' if (aykiri < 0).all() else 'karışık'} yönünde "
            f"(en büyük %{aykiri.abs().max()*100:.0f}). Bayram/arıza gibi gerçek olaylar olabilir; doğrulanamadı.",
            bolum="Tüketim")

    # ------------------------------------------------ cikti
    json_yaz(PROCESSED / "yagis_kontrol.json", {
        "kontroller": kontroller, "aralik": aralik, "birim": birim,
        "meta_metin": metin, "meta_yuzde_etiket_ornek": etiketler[:2],
        "yillik_toplam": yag.groupby(yag.index.year).sum().round(1).to_dict(orient="index"),
        "yillik_gun_sayisi": yag.groupby(yag.index.year).size().to_dict(),
        "openmeteo_yillik": om.groupby(om.index.year).sum().round(1).to_dict(orient="index"),
        "aylik_korelasyon": kor, "asiri": asiri_liste,
        "tuketim_yillik_ort": yillik.round(0).to_dict(),
        "tuketim_kopya": [str(g.date()) for g in kopya_gun],
        "tuketim_aykiri": {str(k.date()): round(float(v), 3) for k, v in aykiri.items()},
        "tam_yillar": tam_yillar,
    })


if __name__ == "__main__":
    main()
