# Sonraki oturum

Plan onaylandı (2 Aralık 2026). Ayrıntı: `docs/plan.md`, kararlar: `docs/kararlar.md`.

Sıradaki adım: `scripts/06_ozellik.py`

- Girdi: `data/processed/model_veri.csv`
- Hedef: `delta_30 = y(t+30) - y(t)`, `y = doluluk_buyuk_dort`
- Gerçek tahmin özellikleri: `y_t`, `y_t - y_(t-30)`, 7/30/90 günlük birikimli yağış (dört barajın kapasite ağırlıklı ortalaması), 30 günlük ortalama tüketim, gün sin/cos
- Senaryo modeli için ek sütun: önümüzdeki 30 günün yağış toplamı
- Küme etiketi: eğitim 2011–2020, doğrulama 2021, test 2022 – 19.01.2024
- Çıktı: `data/processed/ozellikler.csv`

Sonra: `07_baseline.py` (persistence + mevsimsel ortalama).
