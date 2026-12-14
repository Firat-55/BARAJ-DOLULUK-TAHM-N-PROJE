# Kararlar

Projede verilen kararlar, en yeni en altta. Ayrıntılı gerekçe `docs/plan.md`'de.

| No | Tarih | Karar | Neden | Ayrıntı |
|---|---|---|---|---|
| 001 | 01.12.2026 | Ana kaynak İBB Açık Veri. AllDams ve Open-Meteo yalnızca doğrulama için. | Resmi kaynak. Diğer ikisi bağımsız karşılaştırma sağlıyor. | `report/rapor.html` |
| 002 | 01.12.2026 | Ham dosyalar değiştirilmez. Temizlik yalnızca `data/processed`'da. | Her düzeltme tekrar üretilebilir ve geri alınabilir olsun. | README, "Temizleme kararları" |
| 003 | 02.12.2026 | Model barajları: Ömerli, Darlık, Terkos, Büyükçekmece. Elmalı ve Istrancalar kullanılmıyor. | Kapasitenin %75,3'ü ve en temiz veri. | plan 3.2 |
| 004 | 02.12.2026 | Hedef: tek seri, `doluluk_buyuk_dort` (kapasite ağırlıklı toplam). | Dört ayrı model iş yükünü dörde katlar, ders projesine yeni bir şey katmaz. | plan 4 |
| 005 | 02.12.2026 | Aralık: 01.01.2011 – 18.02.2024. 2009–2010 için Open-Meteo eklenmiyor. | O yıllar için tüketim verisi yok. | plan 3 |
| 006 | 02.12.2026 | Ufuk 30 gün. Hedef doluluğun kendisi değil, 30 günlük değişim $\Delta_t = y_{t+30} - y_t$. | Doluluğun kendisi hedef olursa model değeri kopyalar ve R² sahte biçimde yüksek çıkar. 30 günde persistence hatası 7,4 puan, yani yenilebilir. | plan 4.2, 4.3 |
| 007 | 02.12.2026 | İki model: gerçek tahmin (yalnızca geçmiş) ve senaryo (gelecek 30 günün yağışı da girdi). | Belirsizliğin ne kadarının gelecek yağıştan geldiğini göstermek. | plan 6 |
| 008 | 02.12.2026 | Ana model doğrusal regresyon. Random Forest isteğe bağlı karşılaştırma. Alt sınırlar: persistence ve mevsimsel ortalama. | Dersin "basit regresyon" kapsamı ve yorumlanabilir katsayılar. | plan 7 |
| 009 | 02.12.2026 | Zamana göre bölme: eğitim 2011–2020, doğrulama 2021, test 2022 – 19.01.2024. Ana metrik persistence'a göre beceri skoru (MAE). | Rastgele bölme geleceği eğitime sızdırır. R² bu problemde yanıltıcı. | plan 8 |
| 010 | 02.12.2026 | Kodun çoğunu Claude (AI asistan) yazıyor. Ekip, kodu ve kararları anlatabilecek düzeyde anlıyor ve gözden geçiriyor. | Ekip kararı. | — |
