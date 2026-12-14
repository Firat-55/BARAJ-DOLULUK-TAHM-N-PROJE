"""05 - report/rapor.html üret.

02-04'ün çıktılarını okur; grafikleri PNG olarak HTML'in içine gömer (tek dosya).
"""
import base64
import html
import io

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from ortak import (BUYUK_DORT, GORUNEN, KAPASITE, KAPASITE_TOPLAM, PROCESSED,  # noqa: E402
                   REPORT, istanbul_geneli, json_oku, oku_ibb_doluluk, oku_openmeteo, oku_yagis)

# Renkler: dataviz referans paleti (kategorik 1-2) ve durum paleti
MAVI, TURUNCU = "#257de0", "#f47230"
KRITIK, CIDDI, UYARI_R, IYI = "#dc3c3d", "#f18a59", "#fbb315", "#0aac23"
GRI, METIN, METIN2, IZGARA = "#9c9c9c", "#191919", "#666666", "#e6e6e6"
DURUM_RENK = {"Tamam": IYI, "Uyarı": UYARI_R, "Hata": KRITIK}
DURUM_IKON = {"Tamam": "✓", "Uyarı": "!", "Hata": "✕"}
SONUC_RENK = {"Teyit": IYI, "Kısmen": UYARI_R, "Çürütüldü": KRITIK}

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": GRI, "axes.labelcolor": METIN2,
    "xtick.color": METIN2, "ytick.color": METIN2, "axes.grid": True, "grid.color": IZGARA,
    "grid.linewidth": 0.6, "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlesize": 10, "axes.titleweight": "bold", "axes.titlecolor": METIN, "legend.frameon": False,
})


def png(fig) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=110, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode()


def e(x) -> str:
    return html.escape(str(x))


# ---------------------------------------------------------------- grafikler
def g_barajlar(d, sorunlu):
    fig, axs = plt.subplots(5, 2, figsize=(11, 11), sharex=True, sharey=True)
    sira = sorted(d.columns, key=lambda b: -KAPASITE[b])
    yuzde = sorunlu[sorunlu["tur"] == "yuzde_olarak_girilmis"]
    satir = sorunlu[sorunlu["tur"] == "tum_satir_hatali"]
    for ax, b in zip(axs.flat, sira):
        for _, r in yuzde.iterrows():
            ax.axvspan(r["baslangic"], r["bitis"], color=GRI, alpha=0.25, lw=0)
        s = sorunlu[sorunlu["baraj"] == b]
        for _, r in s[s["tur"] == "sifir"].iterrows():
            ax.axvspan(r["baslangic"], r["bitis"] + pd.Timedelta(days=1), color=UYARI_R, alpha=0.45, lw=0)
        for _, r in s[s["tur"] == "sabit_seri"].iterrows():
            ax.axvspan(r["baslangic"], r["bitis"], color=CIDDI, alpha=0.45, lw=0)
        ax.plot(d.index, d[b], color=MAVI, lw=0.8)
        tg = s[s["tur"] == "tek_gun_sicrama"]["baslangic"]
        ax.scatter(tg, d.loc[tg, b], s=14, marker="^", color=KRITIK, zorder=3, lw=0)
        sg = satir["baslangic"]
        ax.scatter(sg, d.loc[sg, b], s=26, marker="D", facecolor="white", edgecolor=KRITIK, lw=1.4, zorder=4)
        ax.set_title(f"{GORUNEN[b]}  ({KAPASITE[b]:.0f} milyon m³)", loc="left")
        ax.set_ylim(0, 1.05)
        ax.yaxis.set_major_formatter(lambda v, _: f"%{v*100:.0f}")
        ax.xaxis.set_major_locator(mdates.YearLocator(4))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    el = [Line2D([], [], color=MAVI, lw=1.5, label="Doluluk (ölçek düzeltilmiş)"),
          Patch(color=GRI, alpha=0.35, label="Yüzde olarak girilmiş blok (2023)"),
          Patch(color=UYARI_R, alpha=0.6, label="Sıfır değer dönemi"),
          Patch(color=CIDDI, alpha=0.6, label="≥30 gün sabit değer"),
          Line2D([], [], marker="^", ls="", color=KRITIK, label="Tek günlük sapma"),
          Line2D([], [], marker="D", ls="", markerfacecolor="white", markeredgecolor=KRITIK,
                 label="Tüm satır hatalı gün (25.12.2007)")]
    fig.legend(handles=el, loc="upper center", ncol=3, bbox_to_anchor=(0.5, 1.03), fontsize=9)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    return png(fig)


def g_istanbul(ist, iski, sorunlu):
    fig, ax = plt.subplots(figsize=(11, 3.6))
    for _, r in sorunlu[sorunlu["tur"] == "yuzde_olarak_girilmis"].iterrows():
        ax.axvspan(r["baslangic"], r["bitis"], color=GRI, alpha=0.25, lw=0)
    ax.plot(ist.index, ist, color=MAVI, lw=1, label="Kapasite ağırlıklı İstanbul geneli (hesaplanan)")
    t = pd.DataFrame(iski)
    ax.scatter(pd.to_datetime(t["yil"].astype(str) + "-04-15"), t["iski_yuzde"], s=40, color=TURUNCU,
               edgecolor="white", lw=1.5, zorder=3, label="İSKİ 15 Nisan rakamı")
    g = sorunlu.loc[sorunlu["tur"] == "tum_satir_hatali", "baslangic"]
    for x in g:
        ax.annotate(f"{x:%d.%m.%Y}: tüm satır hatalı\n({ist[x]:.1f}%, komşu günler ~25,6%)",
                    xy=(x, ist[x]), xytext=(pd.Timestamp("2002-06-01"), 8), fontsize=8, color=METIN2,
                    arrowprops=dict(arrowstyle="-", color=GRI, lw=0.8))
    ax.set_ylim(0, 105)
    ax.yaxis.set_major_formatter(lambda v, _: f"%{v:.0f}")
    from matplotlib.patches import Patch
    h, _ = ax.get_legend_handles_labels()
    h.append(Patch(color=GRI, alpha=0.35, label="Yüzde olarak girilmiş blok (düzeltildi)"))
    ax.legend(handles=h, loc="upper center", bbox_to_anchor=(0.5, 1.16), ncol=3, fontsize=8.5)
    ax.xaxis.set_major_locator(mdates.YearLocator(2))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    return png(fig)


def g_yagis(yag, om, tam_yillar):
    y = yag.groupby(yag.index.year).sum().loc[tam_yillar].mean(axis=1)
    o = om.groupby(om.index.year).sum().loc[tam_yillar].mean(axis=1)
    fig, ax = plt.subplots(figsize=(11, 3.4))
    x = range(len(tam_yillar))
    w = 0.38
    ax.bar([i - w / 2 - 0.01 for i in x], y, w, color=MAVI, label="İBB: 10 baraj ortalaması")
    ax.bar([i + w / 2 + 0.01 for i in x], o, w, color=TURUNCU, label="Open-Meteo: 3 nokta ortalaması")
    ax.set_xticks(list(x), tam_yillar)
    ax.set_ylabel("Yıllık toplam yağış (mm)")
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper left", ncol=2, fontsize=8.5)
    ax.set_ylim(0, max(y.max(), o.max()) * 1.18)
    return png(fig)


def g_tuketim(tuk, aykiri, kopya):
    fig, ax = plt.subplots(figsize=(11, 3.4))
    ax.plot(tuk.index, tuk / 1e6, color=MAVI, lw=0.5, label="Günlük")
    ax.plot(tuk.index, tuk.rolling(365, center=True, min_periods=180).mean() / 1e6, color=TURUNCU, lw=2,
            label="365 günlük hareketli ortalama")
    a = pd.to_datetime(list(aykiri))
    ax.scatter(a, tuk.loc[a] / 1e6, s=18, marker="v", color=KRITIK, zorder=3,
               label="15 günlük medyandan >%15 sapan gün")
    k = pd.to_datetime(kopya)
    ax.scatter(k, tuk.loc[k] / 1e6, s=26, marker="D", facecolor="white", edgecolor=KRITIK, lw=1.3,
               zorder=4, label="Kopya değer (04-07.01.2011)")
    ax.set_ylabel("milyon m³/gün")
    ax.legend(loc="upper left", ncol=2, fontsize=8.5)
    ax.set_ylim(tuk.min() / 1e6 * 0.95, tuk.max() / 1e6 * 1.1)
    return png(fig)


# ---------------------------------------------------------------- html parçaları
def durum_hucre(dur, renkler=DURUM_RENK):
    r = renkler.get(dur, GRI)
    ikon = DURUM_IKON.get(dur, {"Teyit": "✓", "Kısmen": "!", "Çürütüldü": "✕"}.get(dur, "?"))
    return f'<td class="durum"><span class="rozet" style="background:{r}">{ikon}</span>{e(dur)}</td>'


def tablo(basliklar, satirlar, sinif=""):
    th = "".join(f"<th>{e(b)}</th>" for b in basliklar)
    return f'<table class="{sinif}"><thead><tr>{th}</tr></thead><tbody>{"".join(satirlar)}</tbody></table>'


CSS = """
body{font-family:system-ui,-apple-system,'Segoe UI',sans-serif;color:#191919;background:#fff;
max-width:1100px;margin:32px auto;padding:0 20px;line-height:1.5;font-size:15px}
h1{font-size:24px;margin-bottom:4px}h2{font-size:19px;margin-top:40px;border-bottom:1px solid #e6e6e6;padding-bottom:4px}
h3{font-size:16px;margin-top:24px}.alt{color:#666;font-size:13px}
table{border-collapse:collapse;width:100%;font-size:13.5px;margin:10px 0}
th,td{text-align:left;padding:6px 8px;border-bottom:1px solid #eee;vertical-align:top}
th{background:#f6f6f6;font-weight:600}td.num{text-align:right;font-variant-numeric:tabular-nums}
td.durum{white-space:nowrap;font-weight:600}
.rozet{display:inline-block;width:18px;height:18px;border-radius:50%;color:#fff;text-align:center;
font-size:12px;line-height:18px;margin-right:6px;font-weight:700}
img{max-width:100%;display:block;margin:8px 0}
.kutu{background:#f6f8fb;border-left:3px solid #257de0;padding:10px 16px;margin:12px 0}
code{background:#f3f3f3;padding:1px 4px;border-radius:3px;font-size:12.5px}
ul{padding-left:22px}li{margin:3px 0}
"""


def main():
    dk = json_oku(PROCESSED / "doluluk_kontrol.json")
    yk = json_oku(PROCESSED / "yagis_kontrol.json")
    bk = json_oku(PROCESSED / "birlestirme.json")
    sorunlu = pd.read_csv(PROCESSED / "sorunlu_donemler.csv", parse_dates=["baslangic", "bitis"])
    model = pd.read_csv(PROCESSED / "model_veri.csv", parse_dates=["tarih"], index_col="tarih")

    d = oku_ibb_doluluk()
    yz = d.max(axis=1) > 1.5
    d.loc[yz] = d.loc[yz] / 100
    d = d.clip(upper=1)
    ist = istanbul_geneli(d) * 100
    yag, tuk, _ = oku_yagis()
    om = oku_openmeteo()

    gr = {
        "barajlar": g_barajlar(d, sorunlu),
        "istanbul": g_istanbul(ist, dk["iski_tablo"], sorunlu),
        "yagis": g_yagis(yag, om, yk["tam_yillar"]),
        "tuketim": g_tuketim(tuk, yk["tuketim_aykiri"], yk["tuketim_kopya"]),
    }

    # --- özet tablo
    tum = dk["kontroller"] + yk["kontroller"]
    sayac = {k: sum(1 for x in tum if x["durum"] == k) for k in DURUM_RENK}
    ozet_satir = [f"<tr><td>{e(x['bolum'])}</td><td>{e(x['kontrol'])}</td>{durum_hucre(x['durum'])}"
                  f"<td>{e(x['aciklama'])}</td></tr>" for x in tum]
    bulgu_satir = [f"<tr><td>{e(x['bulgu'])}</td>{durum_hucre(x['sonuc'], SONUC_RENK)}<td>{e(x['bulunan'])}</td></tr>"
                   for x in dk["bulgular"]]

    # --- ISKI tablosu
    iski_satir = []
    for r in dk["iski_tablo"]:
        ibb = r["ibb_genel_yuzde"]
        iski_satir.append(
            f"<tr><td>15.04.{r['yil']}</td><td class='num'>{r['iski_yuzde']:.2f}</td>"
            f"<td class='num'>{r['hesaplanan_yuzde']:.2f}</td><td class='num'>{r['fark_puan']:+.2f}</td>"
            f"<td class='num'>{'—' if ibb != ibb else f'{ibb:.2f}'}</td></tr>")

    # --- sorunlu dönem listesi (tek gün sapmalar hariç, onlar çok)
    sd = sorunlu[sorunlu["tur"] != "tek_gun_sicrama"].sort_values(["tur", "baraj", "baslangic"])
    tur_ad = {"yuzde_olarak_girilmis": "Yüzde olarak girilmiş", "tum_satir_hatali": "Tüm satır hatalı",
              "sifir": "Sıfır değer", "sabit_seri": "≥30 gün sabit değer"}
    sd_satir = [f"<tr><td>{e(tur_ad.get(r.tur, r.tur))}</td><td>{e(GORUNEN.get(r.baraj, 'Tüm barajlar'))}</td>"
                f"<td>{r.baslangic:%d.%m.%Y}</td><td>{r.bitis:%d.%m.%Y}</td><td class='num'>{r.gun}</td></tr>"
                for r in sd.itertuples()]
    tek_n = int((sorunlu["tur"] == "tek_gun_sicrama").sum())

    # --- öneri için sayılar
    b4_pay = sum(KAPASITE[b] for b in BUYUK_DORT) / KAPASITE_TOPLAM * 100
    b4_sorun = sorunlu[sorunlu["baraj"].isin(BUYUK_DORT)]
    b4_nan = {b: int(model[f"doluluk_{b.lower()}"].isna().sum()) for b in BUYUK_DORT}
    bas, bit = (pd.Timestamp(x) for x in bk["cakisan_aralik"])
    kor = yk["aylik_korelasyon"]
    # model aralığında baraj bazlı sorun tablosu
    ma = sorunlu[(sorunlu["bitis"] >= bas) & (sorunlu["baslangic"] <= bit)]
    dm = d.loc[bas:bit]
    sicr = (dm.diff().abs() > dk["esikler"]["sicrama"]).sum()
    ma_satir, temiz, supheli = [], [], []
    for b in sorted(d.columns, key=lambda x: -KAPASITE[x]):
        mb = ma[ma["baraj"] == b]
        n = {t: int(mb.loc[mb["tur"] == t, "gun"].sum()) for t in ("sifir", "sabit_seri", "tek_gun_sicrama")}
        if n["sabit_seri"] >= 30 or sicr[b] > 100:
            karar = "Hata"; supheli.append(b)
        elif any(n.values()):
            karar = "Uyarı"
        else:
            karar = "Tamam"; temiz.append(b)
        ma_satir.append(f"<tr><td>{e(GORUNEN[b])}</td><td class='num'>{KAPASITE[b]:.1f}</td>"
                        f"<td class='num'>{n['sifir']}</td><td class='num'>{n['sabit_seri']}</td>"
                        f"<td class='num'>{n['tek_gun_sicrama']}</td><td class='num'>{int(sicr[b])}</td>"
                        f"{durum_hucre(karar)}</tr>")
    temiz_kucuk = [b for b in temiz if b not in BUYUK_DORT]
    nan_ozet = ", ".join(f"<code>{k}</code> {v}" for k, v in bk["model_veri_nan"].items() if v) or "yok"

    sayfa = f"""<!doctype html><html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>İstanbul Baraj Doluluk – Veri Kontrol Raporu</title><style>{CSS}</style></head><body>
<h1>İstanbul Baraj Doluluk Oranı – Veri Kontrol Raporu</h1>
<p class="alt">Yapay Zekaya Giriş dersi projesi · Veri hazırlık aşaması (model yok) ·
Kaynaklar <code>data/indirme_log.csv</code> içinde</p>

<h2>1. Özet</h2>
<p>{len(tum)} kontrol: <b>{sayac['Tamam']} Tamam</b>, <b>{sayac['Uyarı']} Uyarı</b>, <b>{sayac['Hata']} Hata</b>.</p>
{tablo(["Bölüm", "Kontrol", "Durum", "Açıklama"], ozet_satir)}

<h3>Önceki bulguların doğrulaması</h3>
{tablo(["Bulgu", "Sonuç", "Bulunan"], bulgu_satir)}

<h2>2. Barajlara göre doluluk</h2>
<p>İBB orijinali, 2023'teki yüzde bloğu /100 ile düzeltilmiş hali. Panoların sırası kapasiteye göre
(büyükten küçüğe). Ölçek ortak (%0–100).</p>
<img alt="Barajlara göre doluluk zaman serisi" src="data:image/png;base64,{gr['barajlar']}">
<h3>Sorunlu dönemler</h3>
<p>{tek_n} adet tek günlük sapma listeye alınmadı (grafikte kırmızı üçgen; çoğu Istrancalar).
Tam dolu (%100'de sabit) dönemler sorun sayılmadı.</p>
{tablo(["Tür", "Baraj", "Başlangıç", "Bitiş", "Gün"], sd_satir)}

<h2>3. İstanbul geneli doluluk ve İSKİ karşılaştırması</h2>
<p>Kapasite ağırlıklı ortalama: Σ(kapasite × doluluk) / {KAPASITE_TOPLAM:.2f} milyon m³.
Ömerli kapasitesi toplamdan diğerleri çıkarılarak {KAPASITE['Omerli']:.3f} alındı.</p>
<img alt="İstanbul geneli doluluk" src="data:image/png;base64,{gr['istanbul']}">
{tablo(["Tarih", "İSKİ (%)", "Hesaplanan (%)", "Fark (puan)", "İBB genel seri (%)"], iski_satir)}
<p class="alt">İBB genel seri (<code>dam_occupancy.csv</code>) 07.04.2021'de bittiği için 2021 ve 2022 boş.
Bu seriyle {dk['genel_karsilastirma']['ortak_gun']} ortak günde ortalama mutlak fark
{dk['genel_karsilastirma']['ort_mutlak_fark']:.3f} puan.</p>

<h2>4. Yağış</h2>
<p>Tam yıllar ({yk['tam_yillar'][0]}–{yk['tam_yillar'][-1]}). 2024 yalnızca {yk['yillik_gun_sayisi']['2024']} gün içerdiği için dışarıda.
Birim: <b>{e(yk['birim'])}</b>. Veri seti açıklaması "kg/m3", sütun etiketleri "%" diyor; değerler ikisiyle de
uyuşmuyor, Open-Meteo ile aynı büyüklükte.</p>
<img alt="Yıllık toplam yağış" src="data:image/png;base64,{gr['yagis']}">
<p class="alt">Open-Meteo noktaları: İstanbul merkez (41.01, 28.98), Ömerli çevresi (41.07, 29.35), Terkos çevresi
(41.33, 28.55); son ikisi yaklaşık koordinat. Büyük dört barajın aylık toplam korelasyonu (en iyi nokta):
{", ".join(f"{GORUNEN[b]} {max(kor[b].values()):.2f}" for b in BUYUK_DORT)}.</p>

<h2>5. Tüketim</h2>
<img alt="Günlük su tüketimi" src="data:image/png;base64,{gr['tuketim']}">

<h2>6. Öneri</h2>
<div class="kutu">
<h3>Barajlar</h3>
<ul>
<li><b>Büyük dört: {", ".join(GORUNEN[b] for b in BUYUK_DORT)}.</b> Toplam kapasitenin %{b4_pay:.1f}'i.
Bu barajlarda hiçbir dönemde sıfır ya da uzun sabit seri yok; tek sorun 25.12.2007 satırı
(model aralığının dışında). Model aralığında doluluk NaN sayısı:
{", ".join(f"{GORUNEN[b]} {n}" for b, n in b4_nan.items())}.</li>
<li><b>Kullanılmamalı:</b> {", ".join(GORUNEN[b] for b in supheli)}. Model aralığında ≥30 gün sabit kalan
şüpheli değerler ya da 100'den fazla >5 puanlık günlük sıçrama var (tablo aşağıda).</li>
<li>{", ".join(GORUNEN[b] for b in temiz_kucuk)} model aralığında temiz, ama kapasiteleri küçük; ilk modelde gerek yok.
Diğer barajlarda yalnızca birkaç tek günlük sorun var.</li>
<li>İstanbul geneli (<code>doluluk_istanbul_geneli</code>) 10 barajdan hesaplanıyor ve İSKİ ile tutuyor; küçük
barajların gürültüsü toplamda kapasiteleri oranında küçülüyor.</li>
<li>Hedef değişken için iki seçenek: dört barajın her biri ayrı ya da kapasite ağırlıklı
<code>doluluk_buyuk_dort</code>.</li>
</ul>
<p><b>Model aralığında ({bas:%d.%m.%Y} – {bit:%d.%m.%Y}) baraj bazlı sorunlar</b> (gün sayısı)</p>
{tablo(["Baraj", "Kapasite (milyon m³)", "Sıfır", "≥30 gün sabit", "Tek gün sapma", "Sıçrama >5 puan", "Durum"], ma_satir)}
<h3>Yıllar</h3>
<ul>
<li><b>{bas:%d.%m.%Y} – {bit:%d.%m.%Y}</b> ({bk['cakisan_gun']} gün). Yağış ve tüketim 2011'de başladığı için
düşünülen 2009–2010 dönemi bu verilerle kurulamaz.</li>
<li>2009–2010 istenirse yağış için Open-Meteo kullanılabilir (bu raporda indirildi), ama tüketim için kaynak yok
(İBB'nin "İstanbul'a Verilen Temiz Su Miktarları" veri seti incelenmedi).</li>
<li>01.04.2023 – 08.08.2023 aralığı model aralığının içinde; <code>model_veri.csv</code>'de /100 ile düzeltilmiş halde.</li>
</ul>
<h3>Hazır özellikler (<code>data/processed/model_veri.csv</code>)</h3>
<ul>
<li>Doluluk: <code>doluluk_omerli</code>, <code>doluluk_darlik</code>, <code>doluluk_terkos</code>,
<code>doluluk_buyukcekmece</code>, <code>doluluk_buyuk_dort</code>, <code>doluluk_istanbul_geneli</code> (0–1 oran).</li>
<li>Yağış (mm/gün): dört barajın kendi sütunları ve <code>yagis_10_baraj_ort_mm</code>.</li>
<li>Tüketim: <code>tuketim_m3_gun</code>.</li>
<li>NaN: {nan_ozet} (kopya değerler).</li>
<li>Henüz yok: gecikmeli değerler, birikimli yağış (7/30/90 gün), mevsim değişkenleri. Bunlar model aşamasında üretilecek.</li>
</ul>
</div>
<p class="alt">Bu rapor <code>scripts/05_rapor.py</code> tarafından üretildi. Ham dosyalar <code>data/raw</code> altında değiştirilmeden duruyor.</p>
</body></html>"""
    REPORT.mkdir(parents=True, exist_ok=True)
    (REPORT / "rapor.html").write_text(sayfa, encoding="utf-8")
    print(f"report/rapor.html yazıldı ({len(sayfa) / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
