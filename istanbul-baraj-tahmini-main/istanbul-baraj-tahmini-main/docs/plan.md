# Proje planı: İstanbul baraj doluluğunu 30 gün önceden tahmin etmek

Bu dosya projeyi hiç görmemiş birinin baştan sona anlaması için yazıldı. Önce ne yaptığımızı,
sonra neden böyle yaptığımızı anlatır. Kararların kısa listesi `docs/kararlar.md`'de,
veri kontrollerinin ayrıntısı `report/rapor.html`'de.

Son güncelleme: 2 Aralık 2026.

---

## 1. Tek cümlede proje

Bugünkü doluluğa, son haftalardaki yağışa, su tüketimine ve mevsime bakarak İstanbul'un
dört büyük barajının **30 gün sonraki toplam doluluk oranını** tahmin eden bir regresyon modeli.

## 2. Nerede kaldık

| Aşama | Durum |
|---|---|
| Veriyi indirmek (İBB Açık Veri + iki yedek kaynak) | Bitti |
| Veriyi doğrulamak (23 kontrol, rapor) | Bitti |
| Modelin tasarımı (bu dosya) | Bitti |
| Özellik üretimi (`06_ozellik.py`) | Sırada |
| Referans modeller (`07_baseline.py`) | Yapılacak |
| Regresyon modeli (`08_model.py`) | Yapılacak |
| Değerlendirme ve grafikler (`09_degerlendirme.py`) | Yapılacak |

---

## 3. Elimizdeki veri

Hepsi günlük. Model için kullandığımız ortak aralık **01.01.2011 – 18.02.2024 (4.797 gün)**.
Bu aralığın sebebi: yağış ve tüketim verisi 2011'de başlıyor, bütün seriler 2024 Şubat'ta bitiyor.

### 3.1 Kullandıklarımız

| Veri | Sütun (`data/processed/model_veri.csv`) | Ne kadar güvenilir |
|---|---|---|
| Ömerli, Darlık, Terkos, Büyükçekmece doluluk oranı (0–1) | `doluluk_omerli` ... `doluluk_buyukcekmece` | Çok güvenilir. Toplamı İSKİ'nin resmi rakamlarıyla 0,01 puan içinde tutuyor. Bu aralıkta hiç eksik yok. |
| Dördünün kapasite ağırlıklı toplamı | `doluluk_buyuk_dort` | Yukarıdakilerden hesaplandı. **Tahmin hedefimiz bu.** |
| Aynı dört barajın günlük yağışı (mm) | `yagis_omerli_mm` ... `yagis_buyukcekmece_mm` | Güvenilir. Bağımsız bir hava modeliyle (Open-Meteo) aylık korelasyon 0,81–0,83. Birim kaynakta yazmıyor, değerlerin büyüklüğünden mm olduğu çıktı. |
| İstanbul'un günlük su tüketimi (m³) | `tuketim_m3_gun` | Makul. Yıllar içinde düzenli artıyor. Dış kaynakla karşılaştırılmadı. 4 gün dolgu değer olduğu için boş. |

### 3.2 Neden sadece dört baraj

İstanbul'un 10 barajı var ama bu dördü toplam kapasitenin **%75,3**'ünü tutuyor ve verisi en temiz olanlar.
Küçük barajlardan Elmalı'da 301 gün aynı kalan değer var, Istrancalar'da ise yüzlerce mantıksız sıçrama.
Bunları hedefe katmak modele gürültü eklerdi.

Kapasite ağırlıklı toplam şöyle hesaplanıyor ($K_i$ barajın kapasitesi, $d_i$ doluluk oranı):

$$y_t = \frac{\sum_i K_i \, d_{i,t}}{\sum_i K_i}$$

Yani büyük baraj toplama daha çok etki ediyor. Ömerli 235 milyon m³, Darlık 107,5 milyon m³.

### 3.3 Verideki temizlenmiş hatalar (hoca sorarsa)

- İBB dosyasında 01.04.2023 – 08.08.2023 arası değerler oran yerine yüzde girilmiş (0,79 yerine 79).
  100'e bölündü. İkinci kaynak (AllDams) aynı düzeltmeyi yapmış, düzeltmeden sonra iki kaynak birebir aynı.
- 25.12.2007 satırı 25.12.2015'in kopyası. Boş bırakıldı (zaten model aralığının dışında).
- Tüketimde 04–07.01.2011 günleri önceki günlerin kopyası. Boş bırakıldı.

### 3.4 Elimizde olmayanlar (modelin sınırları)

- **Su transferleri:** İstanbul'a Melen ve Yeşilçay'dan dışarıdan su geliyor. Bu veri yok.
- **Buharlaşma ve sıcaklık:** Yazın barajlar buharlaşmayla da su kaybeder.
- **Baraj başına çekilen su:** Tüketim yalnızca şehir toplamı olarak var.
- **2024 sonrası veri.**

Bu yüzden model doluluğu hiçbir zaman mükemmel tahmin edemez. Raporda bunu açıkça yazacağız.

---

## 4. Neyi tahmin ediyoruz

### 4.1 Hedef: 30 gündeki değişim

$y_t$, $t$ günündeki toplam doluluk (0–1). Model doğrudan $y_{t+30}$'u değil, **30 gündeki değişimi** öğreniyor:

$$\Delta_t = y_{t+30} - y_t$$

Tahmin edilen değişimi bugünkü değere ekleyerek 30 gün sonraki doluluğu buluyoruz:

$$\hat{y}_{t+30} = y_t + \hat{\Delta}_t$$

### 4.2 Neden doğrudan doluluk değil

Baraj doluluğu çok yavaş değişir. Yarınki doluluk neredeyse bugünküyle aynıdır. Hedef doluluğun kendisi olursa
model "bugünkü değeri kopyala" kuralını öğrenir ve R² 0,99'un üstüne çıkar. Bu yüksek bir skor gibi
görünse de hiçbir şey öğrenilmemiştir.

Hedef değişim olunca kopyalamanın faydası kalmaz. Model, yağışın ve mevsimin gerçek etkisini öğrenmek zorunda kalır.

### 4.3 Neden 30 gün

"Hiçbir şey değişmeyecek" tahmininin (persistence) bu veride ortalama hatası, ufka göre şöyle:

| Ne kadar sonrası | Ortalama mutlak hata |
|---|---|
| 1 gün | 0,29 puan |
| 7 gün | 1,90 puan |
| 30 gün | 7,41 puan |
| 90 gün | 19,31 puan |

1 günde bu tahmini yenmenin bir anlamı yok, hata zaten çok küçük. 90 günde gelecekteki yağış o kadar belirleyici ki
geçmişe bakarak tahmin yapmak zorlaşıyor. 30 gün ikisinin ortası. Ayrıca "bir ay sonra barajlar ne durumda olur"
gerçek hayatta sorulan bir soru.

---

## 5. Girdiler (özellikler)

Her satır bir gün ($t$). En önemli kural: **bir özellik yalnızca $t$ gününe kadar bilinen bilgiden üretilir.**
Geleceğe ait bilgi girdiye karışırsa model testte sahte biçimde iyi görünür (buna veri sızıntısı denir).

| Özellik | Nasıl hesaplanıyor | Neden var |
|---|---|---|
| Mevcut doluluk | $y_t$ | Dolu baraj daha az artabilir (taşma/savak). Boş baraj aynı yağışla daha çok yükselir. |
| Son 30 gündeki değişim | $y_t - y_{t-30}$ | Barajın dolma ya da boşalma yönünde olup olmadığını gösterir. |
| Son 7, 30 ve 90 günün yağış toplamı | Dört barajın yağışının kapasite ağırlıklı ortalaması, sonra geriye doğru toplam | Yağış barajı hemen doldurmaz. Önce toprak ıslanır, sonra dereler akar. Uzun pencere bu gecikmeyi yakalar. |
| Son 30 günün ortalama tüketimi | `tuketim_m3_gun` için kayan ortalama | Şehrin çektiği su. 2011'den 2023'e %35 arttı. |
| Mevsim | $\sin(2\pi g / 365)$ ve $\cos(2\pi g / 365)$, $g$ yılın kaçıncı günü olduğu | Kışın dolma, yazın boşalma döngüsü. Sinüs/kosinüs kullanılıyor çünkü 31 Aralık ile 1 Ocak birbirine yakın olmalı. Ay numarası (12 ve 1) bunu gösteremez. |

Yalnızca 90 günlük pencereyi doldurmak için ilk 90 gün atılıyor. Model fiilen 2011 Nisan başından itibaren başlıyor.

---

## 6. İki model türü

### 6.1 Gerçek tahmin (ana model)

Yalnızca yukarıdaki geçmiş bilgiyi kullanıyor. "Bugünden bakınca bir ay sonra doluluk ne olur?" sorusunu yanıtlıyor.
Önümüzdeki 30 günün yağışını bilemediği için hata payı yüksek kalacak. Bu normal.

### 6.2 Senaryo modeli (ek)

Aynı girdiler, artı **önümüzdeki 30 günün gerçekleşen yağış toplamı**. "Bu ay 80 mm yağarsa doluluk ne olur?"
sorusunu yanıtlıyor. Gerçek hayatta bu bilgiyi önceden bilemeyiz, bu yüzden bu model tahmin değil, **senaryo** modeli.
Raporda bu ayrım açıkça belirtilecek.

### 6.3 İkisini neden yapıyoruz

İki modelin hata farkı, hatanın ne kadarının "gelecekte ne kadar yağacağını bilmemekten" geldiğini gösterir.
Senaryo modeli çok daha iyi çıkarsa, şu sonucu yazabiliriz: doluluğu önceden tahmin etmenin asıl sınırı
model değil, yağış tahmininin kendisi.

---

## 7. Modeller

| Model | Ne yapıyor | Rolü |
|---|---|---|
| **Persistence** | $\hat{\Delta} = 0$, yani "30 gün sonra da aynı kalır" | Alt sınır. Model bunu yenemezse işe yaramıyor demektir. |
| **Mevsimsel ortalama** | Eğitim yıllarında aynı ayın ortalama $\Delta$ değeri | İkinci alt sınır. "Her Mart ortalama şu kadar artar" kuralı. |
| **Doğrusal regresyon** | $\hat{\Delta}_t = \beta_0 + \beta_1 x_1 + \dots + \beta_k x_k$ | Ana model. Katsayıları yorumlanabilir: "30 günde 10 mm fazla yağış doluluğu ortalama x puan artırır." |
| **Random Forest** (isteğe bağlı) | Karar ağaçlarının ortalaması | Doğrusal olmayan etkileri yakalayabilir. Örneğin baraj %95 doluyken yağışın etkisi azalır. Doğrusal regresyona göre ne kadar kazandırdığına bakılacak. |

Ders "basit regresyon" istediği için ana sonuç doğrusal regresyon. Random Forest yalnızca karşılaştırma için.

---

## 8. Değerlendirme

### 8.1 Veriyi bölme: zamana göre

| Küme | Aralık | Kullanımı |
|---|---|---|
| Eğitim | 2011 – 2020 | Model katsayıları burada öğrenilir |
| Doğrulama | 2021 | Model seçimi (örneğin Random Forest ayarları) |
| Test | 2022 – 19.01.2024 | Sadece en sonda, bir kez bakılır |

Test 19.01.2024'te bitiyor, çünkü o günün 30 gün sonrası verinin son günü (18.02.2024).

**Neden rastgele bölme yok:** Ardışık iki gün neredeyse aynıdır. Rastgele bölünürse 5 Mart eğitimde,
6 Mart testte olur ve model cevabı aslında görmüş olur. Zamana göre bölünce model gerçekten
"görmediği gelecek" üzerinde test edilmiş olur. Test dönemine 2023'teki kuraklık da dahil, bu iyi bir zorlayıcı sınav.

### 8.2 Metrikler

- **MAE (ortalama mutlak hata), puan cinsinden.** "Model ortalama kaç puan yanılıyor?" sorusunun cevabı.
- **RMSE.** Büyük hataları daha çok cezalandırır.
- **Beceri skoru**, ana sonuç:

$$\text{Beceri} = 1 - \frac{\text{MAE}_{\text{model}}}{\text{MAE}_{\text{persistence}}}$$

Beceri 0 ise model "hiçbir şey değişmez" demekten daha iyi değil. 0,3 ise persistence'ın hatasının %30'unu ortadan kaldırıyor.
R² tek başına raporlanmayacak, çünkü doluluk için yanıltıcı derecede yüksek çıkar (bkz. 4.2).

### 8.3 Grafikler

- Test döneminde tahmin edilen ve gerçek doluluk, aynı eksende
- 2023 kuraklığı yakınlaştırılmış olarak: model düşüşü yakaladı mı?
- Doğrusal regresyon katsayıları (standartlaştırılmış): hangi girdi ne kadar etkili?
- Ufuk denemesi (isteğe bağlı): 7, 30 ve 90 gün için beceri skoru

---

## 9. Kod yapısı

Her adım ayrı bir script. Sırayla çalışır, her biri bir öncekinin çıktısını okur.

| Script | Girdi | Çıktı |
|---|---|---|
| `01_indir.py` | İnternet | `data/raw/` |
| `02_doluluk_kontrol.py` | Ham doluluk | Kontrol sonuçları (JSON) |
| `03_yagis_kontrol.py` | Ham yağış/tüketim | Kontrol sonuçları (JSON) |
| `04_birlestir.py` | Ham veri + kontroller | `data/processed/model_veri.csv` |
| `05_rapor.py` | Kontroller | `report/rapor.html` |
| `06_ozellik.py` | `model_veri.csv` | `data/processed/ozellikler.csv` (girdiler, hedef, küme etiketi) |
| `07_baseline.py` | `ozellikler.csv` | Persistence ve mevsimsel ortalamanın hataları |
| `08_model.py` | `ozellikler.csv` | Doğrusal regresyon (iki tür), isteğe bağlı Random Forest, tahminler |
| `09_degerlendirme.py` | Tahminler | Metrik tablosu, grafikler, sonuç raporu |

Ortak sabitler (dosya yolları, baraj kapasiteleri) `scripts/ortak.py`'de.

---

## 10. Hocanın sorabileceği sorular

**Neden basit doğrusal regresyon?**
Ders kapsamı ve yorumlanabilirlik. Katsayılar doğrudan "yağış şu kadar etkiler" diye okunabiliyor.
Random Forest'ı karşılaştırma olarak koyduk, ne kadar fark ettiğini gösteriyoruz.

**R²'niz neden düşük?**
Hedef doluluk değil, 30 günlük değişim. Doluluğu hedef yapsaydık R² 0,99 çıkardı ama anlamsız olurdu (bkz. 4.2).
Asıl ölçütümüz persistence'a göre beceri skoru.

**Veri doğru mu, nasıl emin oldunuz?**
Kapasite ağırlıklı toplamı İSKİ'nin resmi 15 Nisan rakamlarıyla 2014–2022 arası 9 yılda karşılaştırdık.
En büyük fark 0,01 puan. Doluluk verisini iki farklı kaynaktan aldık, birebir aynı. Yağışı bağımsız bir hava modeliyle
karşılaştırdık (korelasyon ~0,82). 23 kontrolün sonucu `report/rapor.html`'de.

**Gelecek yağışı bilmeden nasıl tahmin ediyorsunuz?**
Ana model bilmiyor, yalnızca geçmiş yağışı kullanıyor. Bu yüzden hata payı var. Senaryo modeli gelecek yağışı
veriyor ve aradaki fark belirsizliğin kaynağını gösteriyor (bkz. 6.3).

**Neden rastgele train/test bölmesi yapmadınız?**
Zaman serisinde rastgele bölmek geleceği eğitime sızdırır (bkz. 8.1).

**Modelin eksikleri ne?**
Melen ve Yeşilçay transferleri, buharlaşma ve baraj bazlı su çekimi yok (bkz. 3.4). Veri 2024 Şubat'ta bitiyor.

**Neden 10 baraj değil 4?**
Dördü kapasitenin %75'i ve verileri temiz. Küçüklerden ikisinde ciddi veri hatası var (bkz. 3.2).
