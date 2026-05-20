# Model Evaluation Log

Bu dosya, test sesleriyle yapılan kalite değerlendirmelerini tutmak için
kullanılır. Her yeni ses dosyası analiz edildiğinde buraya kısa ve ölçülebilir
bir kayıt eklenir.

## Değerlendirme Ölçeği

Her başlık 1-5 arası puanlanır.

```text
1 = kullanılamaz
2 = zayıf
3 = kabul edilebilir
4 = iyi
5 = çok iyi
```

## Kontrol Başlıkları

- Transcription doğruluğu
- Diarization / konuşmacı ayrımı
- Konuşmacı sayısı tahmini
- Özet kalitesi
- To-do kalitesi
- Topic timeline kalitesi
- Duygu analizi makullüğü
- Speaker identity önerisi
- Mobil/desktop UI okunabilirliği

## Test Kaydı Şablonu

```text
## TEST-XXX - Dosya adı

Tarih:
Kaynak:
Senaryo:
Konuşmacı sayısı:
Ses kalitesi:

Puanlar:
- Transcription:
- Diarization:
- Konuşmacı sayısı:
- Özet:
- To-do:
- Topic timeline:
- Duygu analizi:
- Speaker identity:
- UI okunabilirliği:

Gözlemler:
- 

Hatalar:
- 

Karar:
- 
```

## Başlangıç Testi - 1059856

Tarih: 2026-05-16
Kaynak: mevcut örnek dosya `dataset/1059856.mp3`
Senaryo: telefon/şikayet görüşmesi
Konuşmacı sayısı: 2
Ses kalitesi: telefon benzeri

Puanlar:
- Transcription: 3
- Diarization: 3
- Konuşmacı sayısı: 4
- Özet: 3
- To-do: 3
- Topic timeline: 4
- Duygu analizi: 3
- Speaker identity: test için yeterli geçmiş profil yok
- UI okunabilirliği: 4

Gözlemler:
- Sistem 2 konuşmacı çıkardı.
- To-do list ilk aşamada ham transkript gibi görünüyordu.
- Son iyileştirmeyle to-do cümleleri daha kullanıcı dostu hale getirildi.
- Topic timeline şikayet, adres ve müdahale süreçlerini ayırabildi.

Hatalar:
- Transcription içinde bazı bozuk kelimeler var.
- Bazı görevler gerçek görev değil, kayıt süreci ifadesi.
- Speaker identity önerisi için ikinci toplantı verisi yok.

Karar:
- Bu dosya baseline olarak kalacak.
- Sonraki aşamada en az 3 yeni test dosyasıyla karşılaştırma yapılacak.

## TEST-002 - jwHi-sK92Z4.wav

Tarih: 2026-05-16
Kaynak: Kartal Belediye Meclisi Canlı Yayını - 4 Mayıs 2026
Senaryo: YouTube local-only public meeting kesiti
Konuşmacı sayısı: Pipeline 1 / Bilinmeyen
Ses kalitesi: seçilen kesit konuşma için uygun değil

Dosya:
- `dataset/local_external/youtube/jwHi-sK92Z4.wav`

Rapor:
- `outputs/jwHi-sK92Z4_analysis.json`
- `outputs/jwHi-sK92Z4_report.md`

Puanlar:
- Transcription: 1
- Diarization: 1
- Konuşmacı sayısı: 1
- Özet: 1
- To-do: 0
- Topic timeline: 1
- Duygu analizi: 1
- Speaker identity: test edilemedi
- UI okunabilirliği: 4

Gözlemler:
- Pipeline teknik olarak çalıştı ve rapor üretti.
- Seçilen 00:02:00-00:05:00 aralığı toplantı konuşması için uygun çıkmadı.
- Whisper çıktısı anlamsız/karma dil karakterli üretildi.
- Diarization konuşmacıları ayıramadı ve segmentler `Bilinmeyen` kaldı.
- To-do ve karar çıkarımı doğal olarak boş geldi.

Hatalar:
- Bu test model hatasından çok veri kesiti seçimi problemi gösteriyor.
- YouTube/panel kaynaklarında rastgele ilk dakikalar kullanılmamalı.
- Konuşmanın gerçekten başladığı bölüm manuel veya VAD destekli seçilmeli.

Karar:
- Bu dosya kalite açısından başarısız örnek olarak tutulacak.
- Aynı veya benzer kaynaklarda konuşma ağırlıklı 3 dakikalık yeni kesit seçilecek.

## TEST-003 - jwHi-sK92Z4_analysis.wav / Preprocess Denemesi

Tarih: 2026-05-17
Kaynak: TEST-002 ile aynı local-only YouTube kesiti
Senaryo: preprocess sonrası 60 saniyelik konuşma yoğunluğu yüksek pencere
Konuşmacı sayısı: Pipeline 1 / Bilinmeyen
Ses kalitesi: konuşma için hâlâ zayıf

Dosya:
- `preprocessed_audio/jwHi-sK92Z4_analysis.wav`

Puanlar:
- Transcription: 1
- Diarization: 1
- Konuşmacı sayısı: 1
- Özet: 1
- To-do: 0
- Topic timeline: 1
- Duygu analizi: 1
- Speaker identity: test edilemedi
- UI okunabilirliği: 4

Gözlemler:
- Preprocess teknik olarak çalıştı.
- 180 saniyelik kayıttan 60 saniyelik pencere seçildi.
- Örnek metadata: analysis_start=66s, speech_ratio=0.583.
- Ancak seçilen kaynak bölümünde konuşma hâlâ yeterince temiz değil.
- Whisper yine anlamsız/karma kelimeler üretti.

Karar:
- Preprocess gerekli ama tek başına yeterli değil.
- Pipeline'a transcription kalite kapısı eklendi.
- Sonraki testler konuşma ağırlıklı kaynaklarla ve kalite filtresi açıkken yapılacak.

## TEST-004 - Common Voice Synthetic Speaker Mix

Tarih: 2026-05-17
Kaynak: Mozilla Common Voice Turkish 25.0 local subset
Senaryo: sentetik çok konuşmacılı geçiş testi
Konuşmacı sayısı: 3
Ses kalitesi: temiz, kısa okuma cümleleri

Dosya:
- `dataset/test_audio/common_voice_synthetic/cv_synthetic_3speaker_mix.wav`

Rapor:
- `outputs/cv_synthetic_3speaker_mix_analysis.json`
- `outputs/cv_synthetic_3speaker_mix_report.md`

Puanlar:
- Transcription: 3
- Diarization: 4
- Konuşmacı sayısı: 4
- Özet: 2
- To-do: beklenmiyor
- Topic timeline: 2
- Duygu analizi: 2
- Speaker identity: test edilmedi
- UI okunabilirliği: 4

Gözlemler:
- Sistem 3 konuşmacı ayırdı.
- Interaction network geçişleri üretti.
- Common Voice cümleleri toplantı akışı olmadığı için özet/to-do kalitesi
  bu testte ana metrik değil.

Karar:
- Common Voice, ASR ve diarization sanity check için tutulacak.
- Meeting summary/to-do değerlendirmesi için gerçek toplantı veya görüşme
  kayıtları kullanılmalı.

## TEST-005 - z0vnPbSTdE_10m13m.wav / Podcast Kesiti

Tarih: 2026-05-17
Kaynak: S.O.B.A Podcast #2 local-only YouTube kesiti
Senaryo: 3 dakikalık çok konuşmacılı sohbet/podcast
Konuşmacı sayısı: 3
Ses kalitesi: konuşma yoğunluğu yüksek

Dosya:
- `dataset/local_external/youtube/z0vnPbSTdE_10m13m.wav`

Rapor:
- `outputs/z0vnPbSTdE_10m13m_analysis.json`
- `outputs/z0vnPbSTdE_10m13m_report.md`

Puanlar:
- Transcription: 3
- Diarization: 4
- Konuşmacı sayısı: 4
- Özet: 2
- To-do: beklenmiyor
- Topic timeline: 3
- Duygu analizi: 2
- Speaker identity: test edilmedi
- UI okunabilirliği: 4

Gözlemler:
- Preprocess konuşma yoğunluğunu %92.2 ölçtü.
- Whisper small ile CPU üzerinde makul sürede çıktı üretildi.
- 3 konuşmacı ayrıldı.
- SPEAKER_01 dominant konuşmacı olarak bulundu.
- Hızlı konuşmacı geçişleri interaction network içinde yakalandı.
- Sohbet/podcast formatı görev içermediği için to-do boş kaldı.

Karar:
- Bu kayıt çok konuşmacılı transcript ve interaction graph testi için iyi.
- Toplantı analisti kalitesi için hâlâ görev/karar içeren gerçek toplantı
  kaydı gerekli.
- CPU testlerinde `WHISPER_MODEL_NAME=small`, kalite testlerinde `medium`
  kullanılabilir.
