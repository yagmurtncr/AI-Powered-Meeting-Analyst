# Turkish Meeting Audio Dataset Preparation

Bu doküman, Vox Insights projesi için test edilebilir Türkçe ses seti hazırlama
planını tanımlar. Amaç model eğitmek değil; mevcut pipeline'ın gerçekçi
senaryolarda kalitesini ölçmektir.

## Hedef Test Seti

Minimum test seti:

1. `two_speaker_clean`
   - 2 konuşmacı
   - 2-5 dakika
   - Temiz mikrofon veya telefon kaydı
   - Amaç: temel transcription, diarization, özet ve to-do kalitesi

2. `multi_speaker_meeting`
   - 3+ konuşmacı
   - 3-8 dakika
   - Toplantı benzeri doğal konuşma
   - Amaç: diarization ve konuşmacı dağılımı kalitesi

3. `noisy_phone_call`
   - 2 konuşmacı
   - telefon/gürültülü ortam
   - şikayet, destek, görev veya takip cümleleri içermeli
   - Amaç: düşük kalite ses üzerinde dayanıklılık

## Önerilen Klasör Yapısı

```text
dataset/
  test_audio/
    two_speaker_clean/
      sample_001.wav
      sample_001.notes.md
    multi_speaker_meeting/
      sample_001.wav
      sample_001.notes.md
    noisy_phone_call/
      sample_001.wav
      sample_001.notes.md
```

Her `notes.md` dosyası şu bilgileri içermeli:

```text
# sample_001

Kaynak:
Lisans / izin:
Konuşmacı sayısı:
Beklenen konuşmacılar:
Beklenen konu:
Beklenen to-do:
Beklenen karar:
Notlar:
```

## Nereden Veri Bulabiliriz?

### 1. Kendi Mini Test Setimizi Kaydetmek - En Pratik Yol

Bu proje toplantı analisti olduğu için en hızlı ve en temiz test verisi kendi
izinli kayıtlarımızdır.

Öneri:
- 2 kişiyle 3 dakikalık destek görüşmesi kaydet.
- 3 kişiyle 5 dakikalık proje toplantısı kaydet.
- Telefon veya laptop mikrofonuyla gürültülü kısa görüşme kaydet.

Avantaj:
- KVKK / gizlilik kontrolü bizde olur.
- Beklenen doğru çıktıyı kendimiz yazabiliriz.
- Speaker identity testi için aynı kişiyi iki farklı kayıtta kullanabiliriz.

### 2. Mozilla Common Voice Turkish

Kullanım:
- ASR kalitesi ve Türkçe çeşitlilik testi için iyi.
- Genelde tek konuşmacılı kısa okuma cümleleri olduğu için meeting diarization
  testi için doğrudan ideal değildir.
- Birden fazla clip birleştirilerek sentetik çok konuşmacılı test dosyası
  üretilebilir.

Not:
- Common Voice Turkish v25 datasheet 135.29 saat kayıt, 129.22 saat validated
  veri ve 1816 konuşmacı bilgisi veriyor.

### 3. ODTÜ Sözlü Türkçe Derlemi

Kullanım:
- Doğal Türkçe konuşma örnekleri ve söylem çeşitliliği için değerlendirilebilir.
- Lisans/erişim koşulları ayrıca kontrol edilmeli.

### 4. Hugging Face Turkish Speech Corpus

Kullanım:
- ASR sanity check ve Türkçe transkripsiyon testi için değerlendirilebilir.
- Meeting/diarization testi için tek başına yeterli olmayabilir.

Not:
- Hugging Face'teki `issai/Turkish_Speech_Corpus` açıklamasında 218.2 saat
  transkribe konuşma ve 186,171 utterance bilgisi yer alıyor.

### 5. OpenVoiceTR

Kullanım:
- Türkçe günlük diyalog tarzı veri aramak için değerlendirilebilir.
- Üye girişi ve kullanım koşulları kontrol edilmeli.

### 6. Ticari Call Center / Conversation Datasetleri

Kullanım:
- Telefon kalitesi ve müşteri destek senaryosu için en gerçekçi kaynaklar.
- Genelde ücretli ve lisanslıdır.

Örnek kullanım:
- Ücretsiz demo/sample varsa sadece demo/test amacıyla kullanılabilir.
- Bitirme projesinde "ticari veri opsiyonu" olarak anlatılabilir, ama açık
  lisans yoksa projeye doğrudan eklenmemeli.

### 7. TBMM / Kamu Toplantı Videoları

Kullanım:
- Çok konuşmacılı uzun konuşma ve speaker transition testi için fikir verir.
- Meeting-like değildir; daha çok parlamenter konuşma akışıdır.
- Video/audio kullanım lisansı ve indirme koşulları mutlaka kontrol edilmeli.

### 8. YouTube / Podcast / Canlı Yayın Kesitleri

Kullanım:
- Sadece lokal kalite/stres testi için kullanılabilir.
- Projeye dataset olarak gömülmemeli.
- Sunumda "model geliştirme datası" gibi anlatılmamalı.
- Her kesit için kaynak URL, tarih ve kullanım notu tutulmalı.

Uygun kaynak tipleri:
- Belediye meclisi toplantıları
- Üniversite panel / seminer kayıtları
- Çok konuklu podcast veya canlı yayın
- Kamuya açık konferans/panel kayıtları

Uygun olmayan kaynak tipleri:
- Müzik / konser
- Tek konuşmacılı motivasyon konuşması
- Haber montajları
- Telifli dizi/film/program kesitleri

Önerilen local-only klasör:

```text
dataset/local_external/
  municipal_council/
  university_panel/
  podcast_panel/
```

Bu klasördeki medya dosyaları git'e commit edilmemeli.

## İlk Veri Seti Kararı

Bu proje için ilk sprintte en mantıklı yaklaşım:

1. 3 adet izinli kendi test kaydı oluştur.
2. Common Voice'tan 5-10 kısa Türkçe clip ile sentetik speaker-mix oluştur.
3. Eğer erişim uygunsa OpenVoiceTR / ODTÜ kaynaklarını ikinci aşamada değerlendir.

## Toplanacak Kaynak Kararı

Bulunan kaynaklar arasından öncelik sırası:

### A. Ana test verisi: kendi izinli kayıtlarımız

Kesin toplanacak.

Neden:
- Toplantı analisti projesinin gerçek hedefi toplantı/görüşme akışı.
- Hazır ASR datasetleri genelde tek konuşmacılı kısa okuma cümlelerinden oluşur.
- Speaker diarization, to-do çıkarımı ve speaker identity testi için en güvenilir
  yol kontrollü kendi kayıtlarımızdır.

Toplanacak:
- `two_speaker_clean`: 2 kişi, 2-5 dakika.
- `multi_speaker_meeting`: 3+ kişi, 3-8 dakika.
- `noisy_phone_call`: telefon/gürültülü, 2-5 dakika.

### B. Mozilla Common Voice Turkish

Toplanacak ama ana toplantı testi değil, yardımcı ASR testi olarak.

Kullanım:
- Whisper'ın Türkçe genel transkripsiyon davranışını ölçmek.
- Farklı konuşmacı/ses çeşitliliği görmek.
- 5-10 clip seçip sentetik çok konuşmacılı dosya üretmek.

Seçilecek dataset:
- `Common Voice Scripted Speech 25.0 - Turkish`
- Locale: `tr`
- Format: MP3
- Lisans: CC0-1.0
- Boyut: 2.78 GB

Not:
- Mozilla Data Collective aramasında `tr` yazınca Turkmen, Tush, Tunen gibi
  Türkçe olmayan veya `tr` harflerini içeren başka sonuçlar da gelebilir.
  Biz sadece `Turkish` ve locale `tr` olan dataset'i kullanacağız.

İndirme kararı:
- API proje içine runtime dependency olarak bağlanmayacak.
- Mozilla API sadece bir kere presigned download URL almak için kullanılacak.
- Arşiv indirildikten sonra localde küçük bir alt set çıkarılacak:
  - 5-10 tekil clip ASR sanity check için
  - 6-12 clip sentetik çok konuşmacılı test üretmek için
- Common Voice konuşmacı kimliği tespiti için kullanılmayacak; lisans notlarında
  speaker identity belirlemeye çalışmanın yasak olduğu belirtiliyor.

### C. Hugging Face `issai/Turkish_Speech_Corpus`

Şimdilik indirilmeyecek; ikinci aşama ASR benchmark adayı.

Neden:
- 21.4 GB büyüklüğünde.
- 218.2 saat / 186,171 utterance içeriyor.
- ASR için değerli ama toplantı/diarization senaryosunu doğrudan çözmez.

Kullanım kararı:
- Disk ve zaman uygunsa küçük bir alt örneklem alınır.
- Öncelik kendi kayıtlarımız ve Common Voice küçük seçkisi.

### D. TBMM Safahat ses dosyaları

Bu proje için kullanılmayacak.

Neden:
- Sayfa Safahat şiir seslendirmeleri içeriyor.
- Toplantı, müşteri görüşmesi veya çok konuşmacılı doğal diyalog değil.
- Tek konuşmacılı edebi okuma olduğu için diarization, to-do ve meeting summary
  testine uygun değil.

Alternatif TBMM kullanımı:
- Genel kurul / komisyon tutanak sesleri bulunursa çok konuşmacılı konuşma
  geçişleri için değerlendirilebilir.
- Ancak lisans ve indirme koşulları ayrıca kontrol edilmeli.

### E. Local-only YouTube / Kamu Kaynakları

Toplanabilir ama sadece lokal test için.

Öncelikli linkler:
- İzmir Büyükşehir Belediyesi Meclis Videoları:
  https://www.izmir.bel.tr/tr/MeclisVideolari/241
- İstanbul Büyükşehir Belediyesi Büyükşehir Belediye Meclisi:
  https://ibb.istanbul/ibb/buyuksehir-belediye-meclisi/
- Ankara Büyükşehir Belediyesi ABB TV:
  https://www.ankara.bel.tr/hizmetler/bilgi-hizmetleri/abb-tv
- Bursa Büyükşehir Belediyesi canlı yayın/meclis duyurusu:
  https://www.bursa.bel.tr/haber/meclis-toplantilarina-canli-takip--28036

YouTube arama linkleri:
- Belediye meclis toplantısı:
  https://www.youtube.com/results?search_query=belediye+meclis+toplant%C4%B1s%C4%B1+canl%C4%B1
- İzmir Büyükşehir Belediye Meclisi:
  https://www.youtube.com/results?search_query=%C4%B0zmir+B%C3%BCy%C3%BCk%C5%9Fehir+Belediyesi+Meclis+Toplant%C4%B1s%C4%B1
- Üniversite panel / seminer:
  https://www.youtube.com/results?search_query=T%C3%BCrk%C3%A7e+%C3%BCniversite+panel+seminer
- Türkçe çok konuklu podcast:
  https://www.youtube.com/results?search_query=T%C3%BCrk%C3%A7e+podcast+iki+konuk

Kullanım kararı:
- Bu kaynaklardan 2-5 dakikalık kısa lokal kesit alınabilir.
- Kesitler `dataset/local_external/` altında tutulur.
- `.notes.md` içine kaynak URL ve "local-only test" notu yazılır.
- Bitirme projesinde açık lisans yoksa bu dosyalar dağıtılmaz.

## Kabul Kriterleri

Her test dosyasında şu sonuçlar kontrol edilecek:

- Transcription okunabilir mi?
- Konuşmacı sayısı doğruya yakın mı?
- Aynı konuşmacı çok fazla bölünmüş mü?
- Özet toplantının ana problemini yakalıyor mu?
- To-do list gerçekten görev mi, yoksa gereksiz cümle mi?
- Duygu analizi konuşmacı bazında makul mü?
- Topic timeline insansı başlıklar veriyor mu?
- Export dosyaları doğru oluşuyor mu?
