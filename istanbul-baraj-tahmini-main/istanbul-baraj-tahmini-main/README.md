# İstanbul Baraj Doluluk Oranı Tahmini

Hitit Üniversitesi, Yapay Zekaya Giriş dersi projesi.

**Soru:** İstanbul'un dört büyük barajının (Ömerli, Darlık, Terkos, Büyükçekmece) toplam doluluğu
30 gün sonra ne olacak?

**Yöntem:** Bugünkü doluluk, son 7/30/90 günün yağışı, su tüketimi ve mevsimden 30 günlük doluluk
değişimini tahmin eden doğrusal regresyon. Sonuç, "hiçbir şey değişmez" tahmininin (persistence) hatasıyla karşılaştırılıyor.

**Şu anki aşama:** Veri doğrulandı, model tasarlandı. Sıradaki adım özellik üretimi (`06_ozellik.py`).

## Nereden başlamalı

1. [`docs/plan.md`](docs/plan.md): projenin tamamı, nedenleriyle birlikte. İlk okunacak dosya.
2. [`docs/kararlar.md`](docs/kararlar.md): verilen kararların kısa listesi.
3. `report/rapor.html`: veri kontrol raporu (indirip tarayıcıda açın).
4. [`NEXT.md`](NEXT.md): sıradaki iş.

## Çalıştırma

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python scripts/01_indir.py          # data/raw (dosya varsa dokunmaz)
.venv/Scripts/python scripts/02_doluluk_kontrol.py
.venv/Scripts/python scripts/03_yagis_kontrol.py
.venv/Scripts/python scripts/04_birlestir.py
.venv/Scripts/python scripts/05_rapor.py          # report/rapor.html
```

Model script'leri (`06`–`09`) eklendikçe bu listeye girecek.

## Klasörler

| Klasör | İçerik |
|---|---|
| `data/raw` | Ham dosyalar, değiştirilmez. `meta/` altında CKAN meta verisi. |
| `data/indirme_log.csv` | Dosya adı, boyut, sha256, indirme zamanı, URL |
| `data/processed` | Kontrol sonuçları (JSON), sorunlu dönemler, temiz CSV'ler. Model girdisi: `model_veri.csv` |
| `scripts` | Her adım ayrı script. Ortak yollar ve sabitler `ortak.py`'de. |
| `report` | Veri kontrol raporu |
| `docs` | Plan ve kararlar |

## Kaynaklar

- İBB Açık Veri: İstanbul Barajları Günlük Doluluk Oranları, Istanbul General Dam Occupancy Rates,
  İstanbul Barajlarında Yağış ve Günlük Tüketim Verileri (URL'ler CKAN API'den çözülür).
- [fatihki/SSReliabilityClaytonMWD](https://github.com/fatihki/SSReliabilityClaytonMWD) `data/AllDams.rda`
- Open-Meteo arşiv API (günlük yağış, karşılaştırma için)

## Temizleme kararları (sadece `data/processed`)

- İBB doluluk dosyasında 01.04.2023–08.08.2023 arası yüzde olarak girilmiş: /100.
- 25.12.2007 satırı 25.12.2015'in kopyası: NaN.
- Sıfır dönemleri, tam dolu olmayan ≥30 gün sabit seriler, tek günlük sapmalar: NaN.
- Tüketimde 04–07.01.2011 kopya değerler: NaN.
- Büyük günlük sıçramalara dokunulmadı.
