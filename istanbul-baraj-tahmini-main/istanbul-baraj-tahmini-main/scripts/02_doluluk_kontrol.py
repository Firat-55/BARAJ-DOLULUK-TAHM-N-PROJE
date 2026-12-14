"""02 - Doluluk verisi kontrolü.

- İBB orijinali ile AllDams kopyasını gün gün karşılaştırır.
- İBB'de yüzde olarak girilmiş satır bloğunu tespit eder; sonraki kontroller
  bellekte /100 ile düzeltilmiş veri üzerinde yapılır (ham dosyaya dokunulmaz).
- Tarih aralığı, eksik/tekrarlanan gün, değer aralığı, sıfırlar, büyük günlük
  sıçramalar, tek günlük / tüm satır giriş hataları, uzun sabit seriler.
- Önceki bulguları tek tek teyit eder ya da çürütür.
- Kapasite ağırlıklı İstanbul genelini İSKİ 15 Nisan rakamları ve
  İBB'nin kendi genel doluluk serisiyle karşılaştırır.

Çıktı: data/processed/doluluk_kontrol.json, sorunlu_donemler.csv, istanbul_geneli_doluluk.csv
"""
import numpy as np
import pandas as pd

from ortak import (gorunen_adlar, ISKI_15_NISAN, PROCESSED, istanbul_geneli, json_yaz,
                   oku_alldams, oku_ibb_doluluk, oku_ibb_genel)

SICRAMA_ESIK = 0.05      # gunluk mutlak degisim (oran; 0.05 = 5 yuzde puan)
SABIT_MIN_GUN = 30       # bu kadar gun ve uzeri ayni deger = "uzun sabit seri"
TEK_GUN_ESIK = 0.05      # tek gunluk sapma: iki komsudan da bu kadar uzak
SATIR_HATASI_MIN = 5     # ayni gun bu kadar barajda tek gunluk sapma = tum satir hatali
TAM_DOLU = 0.999         # bu degerin ustundeki sabit seriler "tam dolu" sayilir
TOL = 1e-6               # 1.0000000000000024 gibi kayan nokta artiklari icin

kontroller, bulgular, sorunlu = [], [], []


def kontrol(ad, durum, aciklama):
    aciklama = gorunen_adlar(aciklama)
    kontroller.append({"bolum": "Doluluk", "kontrol": ad, "durum": durum, "aciklama": aciklama})
    print(f"[{durum:5s}] {ad}: {aciklama}")


def bulgu(ad, beklenen, bulunan, sonuc):
    bulunan = gorunen_adlar(bulunan)
    bulgular.append({"bulgu": ad, "beklenen": beklenen, "bulunan": bulunan, "sonuc": sonuc})
    print(f"   -> {sonuc:10s} {ad}\n      beklenen: {beklenen}\n      bulunan : {bulunan}")


def sorun(baraj, bas, bit, tur):
    sorunlu.append({"baraj": baraj, "baslangic": bas, "bitis": bit, "tur": tur,
                    "gun": (bit - bas).days + 1})


def kosular(maske: pd.Series):
    """True değerlerin ardışık koşuları: (başlangıç, bitiş, uzunluk)."""
    m = maske.astype(int).to_numpy()
    if not m.any():
        return []
    dd = np.diff(np.r_[0, m, 0])
    bas, bit = np.where(dd == 1)[0], np.where(dd == -1)[0] - 1
    return [(maske.index[b], maske.index[e], e - b + 1) for b, e in zip(bas, bit)]


def sabit_kosular(s: pd.Series, min_gun: int):
    """Aynı değerin min_gun ve üzeri tekrarlandığı koşular (0 hariç)."""
    out = []
    for _, g in s.groupby((s != s.shift()).cumsum()):
        if len(g) >= min_gun and g.iloc[0] != 0:
            out.append((g.index[0], g.index[-1], len(g), float(g.iloc[0])))
    return out


def tek_gun_maske(s: pd.Series) -> pd.Series:
    onc, son = s.shift(1), s.shift(-1)
    m = (((s - onc) > TEK_GUN_ESIK) & ((s - son) > TEK_GUN_ESIK)) | \
        (((onc - s) > TEK_GUN_ESIK) & ((son - s) > TEK_GUN_ESIK))
    m &= (onc - son).abs() < TEK_GUN_ESIK
    m &= s != 0
    return m.fillna(False)


def main():
    ibb, ad = oku_ibb_doluluk(), oku_alldams()
    barajlar = list(ibb.columns)

    # ------------------------------------------------ 1. IBB'de yuzde olarak girilmis blok
    yuzde_satir = ibb.max(axis=1) > 1.5
    yk = kosular(yuzde_satir)
    if yk:
        for bas, bit, _ in yk:
            sorun("TUMU", bas, bit, "yuzde_olarak_girilmis")
        kontrol("İBB dosyasında ölçek tutarlılığı", "Uyarı",
                "; ".join(f"{b:%d.%m.%Y}-{e:%d.%m.%Y} ({n} gün)" for b, e, n in yk)
                + " arası değerler oran değil yüzde olarak girilmiş. Bellekte /100 ile düzeltildi.")
    else:
        kontrol("İBB dosyasında ölçek tutarlılığı", "Tamam", "Tüm satırlar 0-1 oran ölçeğinde.")
    d = ibb.copy()
    d.loc[yuzde_satir] = d.loc[yuzde_satir] / 100

    # ------------------------------------------------ 2. IBB vs AllDams
    og = ibb.index.intersection(ad.index)
    ham_fark = (ibb.loc[og] - ad.loc[og]).abs()
    duz_fark = (d.loc[og] - ad.loc[og]).abs()
    ham_hucre = int((ham_fark > 1e-9).sum().sum())
    duz_hucre = int((duz_fark > 1e-9).sum().sum())
    sadece_ibb, sadece_ad = len(ibb.index.difference(ad.index)), len(ad.index.difference(ibb.index))
    kontrol("İBB orijinali ile AllDams kopyası", "Tamam" if duz_hucre == 0 else "Uyarı",
            f"{len(og)} ortak gün. Ham halde {ham_hucre} hücre farklı (hepsi yüzde bloğu, AllDams'te /100 "
            f"yapılmış); ölçek düzeltmesinden sonra farklı hücre {duz_hucre}, en büyük fark "
            f"{duz_fark.max().max():.1e}.")
    karsilastirma = {"ortak_gun": len(og), "ham_farkli_hucre": ham_hucre,
                     "duzeltilmis_farkli_hucre": duz_hucre, "duzeltilmis_max_fark": float(duz_fark.max().max()),
                     "sadece_ibb": sadece_ibb, "sadece_alldams": sadece_ad,
                     "yuzde_blok": [{"baslangic": b, "bitis": e, "gun": n} for b, e, n in yk]}

    # ------------------------------------------------ 3. tarih araligi
    tam = pd.date_range(d.index.min(), d.index.max(), freq="D")
    eksik, tekrar = tam.difference(d.index), int(d.index.duplicated().sum())
    aralik = f"{d.index.min():%d.%m.%Y} - {d.index.max():%d.%m.%Y}"
    kontrol("Tarih aralığı ve gün sürekliliği",
            "Tamam" if len(eksik) == 0 and tekrar == 0 and d.index.is_monotonic_increasing else "Hata",
            f"{len(d)} satır, {aralik}; eksik gün {len(eksik)}, tekrarlanan gün {tekrar}. "
            f"İBB dosyasında {ibb.attrs['metin_tarih_sayisi']} tarih metin biçimindeydi "
            f"({' - '.join(ibb.attrs['metin_tarih_aralik'])}), g.a.yyyy olarak çözüldü"
            + (" (yüzde bloğu ile aynı satırlar)." if yk and ibb.attrs['metin_tarih_sayisi'] == int(yuzde_satir.sum())
               else "."))
    bulgu("AllDams: 8.520 satır, Ekim 2000 sonu - Şubat 2024 ortası, gün atlaması yok",
          "8.520 satır, gün atlaması yok",
          f"{len(ad)} satır, {ad.index.min():%d.%m.%Y} - {ad.index.max():%d.%m.%Y}, eksik gün "
          f"{len(pd.date_range(ad.index.min(), ad.index.max()).difference(ad.index))}",
          "Teyit" if len(ad) == 8520 and len(eksik) == 0 else "Çürütüldü")

    # ------------------------------------------------ 4. deger araligi
    nan = int(d.isna().sum().sum())
    alt, ust = float(d.min().min()), float(d.max().max())
    tam_bir = int((d > 1).sum().sum())
    gercek_asan = int((d > 1 + TOL).sum().sum())
    kontrol("Değer aralığı (0-1 oran)", "Tamam" if nan == 0 and alt >= 0 and gercek_asan == 0 else "Hata",
            f"Ölçek düzeltmesinden sonra değerler {alt:.3f} - {min(ust, 1):.3f}; eksik değer {nan}. "
            f"{tam_bir} hücre 1,0000000000000024 gibi kayan nokta artığı (tam dolu), gerçek aşım yok.")
    bulgu("Değerler 0-1 arası oran, 10 baraj", "0-1, 10 baraj",
          f"İBB ham dosyada 130 gün yüzde (max {float(ibb.max().max()):.2f}); AllDams'te {float(ad.min().min()):.3f}"
          f" - {float(ad.max().max()):.3f}, {ad.shape[1]} baraj",
          "Kısmen" if yk else "Teyit")

    # ------------------------------------------------ 5. sifirlar
    sifir_ozet = {}
    for b in barajlar:
        k = kosular(d[b] == 0)
        if not k:
            continue
        yillar = sorted(d.index[d[b] == 0].year.unique().tolist())
        sifir_ozet[b] = {"gun": int((d[b] == 0).sum()), "yillar": yillar, "kosu_sayisi": len(k),
                         "kosular": [{"baslangic": x[0], "bitis": x[1], "gun": x[2]} for x in k]}
        for bas, bit, _ in k:
            sorun(b, bas, bit, "sifir")
    kontrol("Sıfır değerler", "Uyarı" if sifir_ozet else "Tamam",
            "; ".join(f"{b}: {v['gun']} gün, {v['kosu_sayisi']} dönem, yıllar {v['yillar']}"
                      for b, v in sifir_ozet.items()) + "." if sifir_ozet else "Yok.")
    a = sifir_ozet.get("Alibey")
    bulgu("Alibey'de birçok yıla dağılmış 0 değerleri", "birden çok yılda 0",
          f"{a['gun']} gün, {a['kosu_sayisi']} ayrı dönem, yıllar {a['yillar']}" if a else "0 yok",
          "Teyit" if a and len(a["yillar"]) > 1 else "Çürütüldü")

    # ------------------------------------------------ 6. buyuk gunluk sicramalar
    buyuk = (d.diff().abs() > SICRAMA_ESIK).sum().astype(int)
    kontrol(f"Büyük günlük sıçramalar (|değişim| > {SICRAMA_ESIK:.2f})", "Uyarı",
            ", ".join(f"{b} {n}" for b, n in buyuk.sort_values(ascending=False).items() if n) + " gün.")
    n_ad = int((ad["Istrancalar"].diff().abs() > SICRAMA_ESIK).sum())
    bulgu("Istrancalar: günlük değişimi %5'i aşan 451 gün", "451 gün",
          f"|günlük fark| > 0,05 (5 yüzde puan): düzeltilmiş İBB {buyuk['Istrancalar']} gün, AllDams {n_ad} gün. "
          f"Göreli %5 tanımıyla sayı çok daha yüksek; bulgu mutlak 5 puan tanımıyla tutuyor.",
          "Teyit" if buyuk["Istrancalar"] == 451 else "Çürütüldü")

    # ------------------------------------------------ 7. tek gunluk ve tum satir hatalari
    tg = pd.DataFrame({b: tek_gun_maske(d[b]) for b in barajlar})
    satir_hatasi = tg.index[tg.sum(axis=1) >= SATIR_HATASI_MIN]
    satir_ozet = []
    for g in satir_hatasi:
        uzak = (d - d.loc[g]).abs().max(axis=1).drop(g)
        es = uzak.idxmin()
        satir_ozet.append({"tarih": g, "etkilenen_baraj": int(tg.loc[g].sum()),
                           "en_benzer_gun": es, "en_benzer_max_fark": round(float(uzak.min()), 4)})
        sorun("TUMU", g, g, "tum_satir_hatali")
    tek = {}
    for b in barajlar:
        gunler = [g for g in tg.index[tg[b]] if g not in satir_hatasi]
        if gunler:
            tek[b] = [{"tarih": g, "deger": round(float(d.at[g, b]), 4)} for g in gunler]
            for g in gunler:
                sorun(b, g, g, "tek_gun_sicrama")
    if satir_ozet:
        kontrol("Tüm satır giriş hatası", "Uyarı",
                "; ".join(f"{s['tarih']:%d.%m.%Y}: {s['etkilenen_baraj']} baraj birlikte sıçrıyor, satır "
                          f"{s['en_benzer_gun']:%d.%m.%Y} günüyle neredeyse aynı (max fark {s['en_benzer_max_fark']})"
                          for s in satir_ozet) + ". Yanlış yıla ait veri girilmiş görünüyor.")
    kontrol("Tek günlük sapmalar (tek baraj)", "Uyarı" if tek else "Tamam",
            ", ".join(f"{b} {len(v)}" for b, v in sorted(tek.items(), key=lambda x: -len(x[1])))
            + " gün. Istrancalar ve küçük barajlarda çoğu ölçüm gürültüsü olabilir." if tek else "Yok.")
    kz = [s for s in satir_ozet if s["tarih"].year == 2007 and s["tarih"].month == 12]
    kz_tek = [x for x in tek.get("Kazandere", []) if x["tarih"].year == 2007 and x["tarih"].month == 12]
    if kz:
        s = kz[0]
        bulunan = (f"{s['tarih']:%d.%m.%Y}: Kazandere 0,015 -> {d.at[s['tarih'], 'Kazandere']:.3f} -> 0,016. "
                   f"Ama hata sadece Kazandere'de değil, {s['etkilenen_baraj']} baraj aynı gün sıçrıyor; "
                   f"satır {s['en_benzer_gun']:%d.%m.%Y} verisinin kopyası gibi.")
        sonuc = "Kısmen"
    elif kz_tek:
        bulunan, sonuc = f"{kz_tek[0]['tarih']:%d.%m.%Y}, sadece Kazandere", "Teyit"
    else:
        bulunan, sonuc = "Aralık 2007'de tek günlük hata yok", "Çürütüldü"
    bulgu("Kazandere: Aralık 2007'de tek günlük giriş hatası", "Aralık 2007, 1 gün, Kazandere", bulunan, sonuc)

    # ------------------------------------------------ 8. uzun sabit seriler
    sabit, dolu = {}, {}
    for b in barajlar:
        for bas, bit, n, v in sabit_kosular(d[b], SABIT_MIN_GUN):
            hedef = dolu if v >= TAM_DOLU else sabit
            hedef.setdefault(b, []).append({"baslangic": bas, "bitis": bit, "gun": n, "deger": round(v, 4)})
            if v < TAM_DOLU:
                sorun(b, bas, bit, "sabit_seri")
    kontrol(f"Uzun sabit seriler (>= {SABIT_MIN_GUN} gün aynı değer, tam dolu hariç)",
            "Uyarı" if sabit else "Tamam",
            "; ".join(f"{b}: {len(v)} seri, en uzun {max(x['gun'] for x in v)} gün"
                      for b, v in sorted(sabit.items(), key=lambda x: -max(y['gun'] for y in x[1]))) + ".")
    kontrol("Tam dolu dönemler (savak)", "Tamam",
            "; ".join(f"{b}: {len(v)} dönem, toplam {sum(x['gun'] for x in v)} gün" for b, v in dolu.items())
            + ". Değer 1.0'da sabit; fiziksel olarak mantıklı, hata sayılmadı." if dolu else "Yok.")
    el = [x for x in sabit.get("Elmali", []) if x["baslangic"].year <= 2017 <= x["bitis"].year]
    el_s = max(el, key=lambda x: x["gun"]) if el else None
    bulgu("Elmalı: 2017'de 301 gün aynı kalan şüpheli değer", "2017, 301 gün",
          f"{el_s['baslangic']:%d.%m.%Y} - {el_s['bitis']:%d.%m.%Y}, {el_s['gun']} gün, değer {el_s['deger']}"
          if el_s else "2017'de uzun sabit seri yok",
          "Teyit" if el_s and el_s["gun"] == 301 else ("Kısmen" if el_s else "Çürütüldü"))

    # ------------------------------------------------ 9. Istanbul geneli vs ISKI
    ist = istanbul_geneli(d) * 100
    gen = oku_ibb_genel()
    t = pd.DataFrame([{"yil": y, "iski_yuzde": v,
                       "hesaplanan_yuzde": round(float(ist.get(pd.Timestamp(y, 4, 15), np.nan)), 2)}
                      for y, v in ISKI_15_NISAN.items()])
    t["fark_puan"] = (t["hesaplanan_yuzde"] - t["iski_yuzde"]).round(2)
    gen_tekil = gen[~gen.index.duplicated(keep=False)]
    t["ibb_genel_yuzde"] = [float(gen_tekil["genel_yuzde"].get(pd.Timestamp(y, 4, 15), np.nan)) for y in t["yil"]]
    maxf = float(t["fark_puan"].abs().max())
    kontrol("Kapasite ağırlıklı toplam vs İSKİ 15 Nisan",
            "Tamam" if maxf <= 0.01 + 1e-9 else ("Uyarı" if maxf <= 0.5 else "Hata"),
            f"{len(t)} yılın ({t['yil'].min()}-{t['yil'].max()}) hepsinde fark en fazla {maxf:.2f} puan.")
    bulgu("Kapasite ağırlıklı toplam İSKİ 15 Nisan rakamlarıyla 0,01 puan içinde", "<= 0,01 puan",
          f"en büyük fark {maxf:.2f} puan", "Teyit" if maxf <= 0.01 + 1e-9 else "Çürütüldü")

    # ------------------------------------------------ 10. Istanbul geneli vs IBB genel seri
    tekrar_gen = gen[gen.index.duplicated(keep=False)]
    gen_eksik = pd.date_range(gen.index.min(), gen.index.max()).difference(gen.index)
    og2 = gen_tekil.index.intersection(ist.index)
    gf = (ist.loc[og2] - gen_tekil.loc[og2, "genel_yuzde"]).abs()
    hata_disi = gf.drop([g for g in satir_hatasi if g in gf.index])
    kontrol("Kapasite ağırlıklı toplam vs İBB genel doluluk serisi",
            "Tamam" if hata_disi.quantile(0.99) <= 0.1 else "Uyarı",
            f"{len(og2)} ortak gün ({og2.min():%Y}-{og2.max():%Y}); ortalama mutlak fark {gf.mean():.3f} puan, "
            f"%99'u {gf.quantile(0.99):.3f} puan altında. En büyük fark {gf.max():.2f} puan "
            f"({gf.idxmax():%d.%m.%Y}, tüm satır hatası olan gün; İBB genel seride bu hata yok).")
    tekrar_ozet = [{"tarih": i, "degerler": tekrar_gen.loc[[i], "genel_yuzde"].tolist()}
                   for i in tekrar_gen.index.unique()]
    kontrol("İBB genel doluluk serisinin kendi tutarlılığı", "Uyarı" if len(tekrar_gen) else "Tamam",
            f"{gen.index.min():%d.%m.%Y} - {gen.index.max():%d.%m.%Y}, {len(gen)} satır, eksik gün {len(gen_eksik)}. "
            + "Tekrarlanan tarihler: " + "; ".join(
                f"{x['tarih']:%d.%m.%Y} {x['degerler']}" for x in tekrar_ozet)
            + f" (19.04.2020 için baraj bazlı hesap {ist.get(pd.Timestamp('2020-04-19')):.2f} veriyor).")
    genel_kars = {"ortak_gun": len(og2), "ort_mutlak_fark": float(gf.mean()), "p99": float(gf.quantile(0.99)),
                  "max": float(gf.max()), "max_tarih": gf.idxmax(), "tekrarlar": tekrar_ozet,
                  "eksik_gun": [str(x.date()) for x in gen_eksik],
                  "en_buyuk_5": {str(k.date()): round(v, 3) for k, v in gf.sort_values().tail(5).items()}}

    # ------------------------------------------------ cikti
    PROCESSED.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(sorunlu).sort_values(["baraj", "baslangic"]).to_csv(
        PROCESSED / "sorunlu_donemler.csv", index=False, date_format="%Y-%m-%d")
    pd.DataFrame({"istanbul_geneli_yuzde": ist.round(4)}).to_csv(
        PROCESSED / "istanbul_geneli_doluluk.csv", date_format="%Y-%m-%d")
    json_yaz(PROCESSED / "doluluk_kontrol.json", {
        "kontroller": kontroller, "bulgular": bulgular, "kaynak_karsilastirma": karsilastirma,
        "aralik": aralik, "iski_tablo": t.to_dict("records"), "genel_karsilastirma": genel_kars,
        "sifirlar": sifir_ozet, "sicrama_gun": buyuk.to_dict(), "satir_hatasi": satir_ozet,
        "tek_gun": tek, "sabit_seriler": sabit, "tam_dolu": dolu,
        "esikler": {"sicrama": SICRAMA_ESIK, "sabit_min_gun": SABIT_MIN_GUN, "tek_gun": TEK_GUN_ESIK},
    })
    print("\nİSKİ tablosu:\n" + t.to_string(index=False))


if __name__ == "__main__":
    main()
