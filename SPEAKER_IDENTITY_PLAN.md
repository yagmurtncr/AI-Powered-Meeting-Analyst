# Cross-Meeting Speaker Identity Plan

Amaç: Aynı kişinin farklı toplantılarda farklı `SPEAKER_00`, `SPEAKER_01`
etiketleri alması problemini azaltmak.

## Neden Gerekli?

Diarization modeli gerçek kişi adı bilmez. Sadece aynı ses kümelerini ayırır.
Bu yüzden:

```text
Toplantı A: Yağmur = SPEAKER_00
Toplantı B: Yağmur = SPEAKER_02
```

olabilir. Bu durum konuşmacı bazlı duygu, geçmiş toplantı araması ve to-do
takibinde karışıklık yaratır.

## Ürün Yaklaşımı

Kullanıcıdan her toplantıda isim istemek iyi UX değildir. Ama otomatik yanlış
eşleştirme de daha kötü olabilir. Bu yüzden doğru yaklaşım:

```text
Otomatik öneri + insan onayı
```

Örnek:

```text
SPEAKER_02, önceki toplantılardaki "Yağmur" ile %87 benzer. Eşleştirilsin mi?
```

## Teknik Akış

1. Her toplantıda diarization sonrası her konuşmacı için ses parçaları toplanır.
2. Konuşmacı başına speaker embedding çıkarılır.
3. Embedding SQLite/PostgreSQL içinde saklanır.
4. Yeni toplantıdaki embedding geçmiş embedding'lerle karşılaştırılır.
5. Cosine similarity yüksekse öneri üretilir.
6. Kullanıcı onaylarsa speaker identity ile eşleştirilir.

## Kullanılabilecek Modeller

1. `pyannote/embedding`
   - Pyannote ekosistemiyle uyumlu.
   - Mevcut diarization hattına doğal eklenir.
   - Güncel durum: Hugging Face gated model erişimi nedeniyle bu ortamda indirilemedi.

2. SpeechBrain ECAPA-TDNN
   - Speaker recognition için güçlü bir seçenek.
   - `speechbrain/spkrec-ecapa-voxceleb` gibi modeller denenebilir.
   - Güncel durum: SpeechBrain 1.1.0 + Torch 2.3.0 uyumsuzluğuna takıldı.

3. Resemblyzer
   - Daha basit ve hızlı prototip alternatifi.
   - Güncel durum: Local CPU üzerinde çalıştı ve varsayılan prototip modeli seçildi.

## Veritabanı Tabloları

Şimdiden SQLite tarafına şu tablolar eklendi:

```text
speaker_identities
speaker_embeddings
speaker_identity_suggestions
```

Bu tablolar artık Resemblyzer backend'i ile embedding saklayabiliyor.
İlk testte 1059856 toplantısındaki SPEAKER_00 ve SPEAKER_01 için 256 boyutlu
embedding üretildi.

## Eşikler

İlk öneri:

```text
cosine >= 0.85 -> güçlü öneri
0.75 - 0.85   -> zayıf öneri
< 0.75        -> öneri yok
```

Bu eşikler veri geldikçe ayarlanmalı.

## Güvenlik ve Gizlilik

Embedding'ler ham ses değildir ama yine de biyometrik sinyal sayılabilir.
Bu yüzden:

* Local-first saklanmalı.
* Kullanıcıya silme imkanı verilmeli.
* Kurumsal kullanımda açık izin ve retention policy gerekir.

## Uygulama Sırası

1. Mevcut manual alias altyapısını kullan. [TAMAMLANDI]
2. Speaker embedding extractor ekle. [TAMAMLANDI: Resemblyzer]
3. Embedding'leri SQLite'a yaz. [TAMAMLANDI]
4. Similarity search ile öneri üret.
5. UI'da "Bu kişi Yağmur olabilir" önerisini göster.
6. Onaylanmış identity'leri sonraki toplantılarda otomatik kullan.
