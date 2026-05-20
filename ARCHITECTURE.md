# Akıllı Toplantı Analisti - Sistem Mimarisi (System Architecture)

Sistem tamamen **yerel (local/on-premise)** çalışacak şekilde tasarlanmıştır. Veriler cihazdan dışarı çıkmaz (Privacy-First).

## Mimarideki Ana Katmanlar

### 1. İstemci (Client / Frontend)
Kullanıcının ses dosyalarını yükleyeceği, analiz sonuçlarını (özet, yapılacaklar, duygu durumu) göreceği web arayüzü.
* **Teknoloji Önerisi:** React.js veya basitlik/hız açısından Streamlit / Gradio (Python).

### 2. Sunucu & Orkestrasyon (Backend API)
Arayüzden gelen istekleri alır, ses işleme ve NLP süreçlerini yönetir, veritabanına kaydeder.
* **Teknoloji Önerisi:** FastAPI (Asenkron yapısıyla ses işleme gibi uzun süren işlemlerde idealdir).

### 3. Ses İşleme ve Döküm (Speech Processing Pipeline)
Gelen ses dosyasının işlendiği motor odası.
* **VAD & Denoising:** Sesin temizlenmesi ve konuşma olmayan sessiz kısımların atılması (Örn: Silero VAD).
* **Speaker Diarization:** "Kim, ne zaman konuştu?" tespiti (Örn: Pyannote Audio).
* **Speech-to-Text (STT):** Sesin metne çevrilmesi. (Örn: Whisper CTranslate2 veya Whisper.cpp - Lokal CPU/GPU'da hızlı çalışması için).

### 4. Hizalama & Metin İşleme (Alignment & Text Processing)
Diarization (Zaman damgaları) ve STT çıktılarının birleştirilmesi.
* **Çıktı Formatı:** 
  * Konuşmacı 1 (00:00 - 00:05): "Bugün bütçe raporunu konuşacağız."
  * Konuşmacı 2 (00:05 - 00:10): "Evet, raporu ben hazırladım."
* **Türkçe Optimizasyonu:** Yazım yanlışlarını düzeltme, noktalama işaretlerini koyma.

### 5. Anlamsal Analiz (NLP Engine)
Oluşan diyalog metninin analiz edilmesi. Ana akışta görev odaklı NLP modelleri
kullanılır; LLM yalnızca fallback veya daha karmaşık yorumlama için opsiyoneldir.
* **Modeller:** Türkçe sentiment modeli, Türkçe encoder tabanlı özetleme, opsiyonel Ollama/Llama fallback.
* **Görevler:**
  1. Anlamsal Özetleme (Semantic Summarization)
  2. Aksiyon Maddeleri Çıkarma (Action Item Extraction)
  3. Duygu Analizi (Sentiment Analysis)

## Veri Akışı (Data Flow) Mermaid Şeması

```mermaid
graph TD
    A[Kullanıcı Arayüzü] -->|Ses Dosyası Yükleme| B(FastAPI Backend)
    
    subgraph Ses İşleme Hattı
        B --> C[VAD - Sessizlik Filtreleme]
        C --> D[Pyannote - Speaker Diarization]
        C --> E[Whisper - Speech to Text]
        D -.-> F[Hizalama / Text Alignment]
        E -.-> F
    end

    subgraph NLP Hattı (Lokal)
        F -->|Ham Diyalog Metni| G[Özetleme Modeli / Encoder]
        F --> I[Görev / Action Item Çıkarımı]
        F --> J[Duygu & Ton Analizi]
        G --> H[Model Özeti]
    end

    H --> K[(Veritabanı - SQLite/Postgre)]
    I --> K
    J --> K
    F --> K
    
    K -->|Analiz Raporu| A
```

## Sürdürülebilir Hafıza Katmanı

Proje ChromaDB yerine local Elasticsearch ile ilerler. Amaç, şimdilik raporlanan
toplantı segmentlerini lokal arama indeksine yazmak; ileride real-time akışta
aynı indekse canlı segmentleri ekleyebilmektir.

## Modüler Kod Yapısı

* `poc.py`: Batch demo giriş noktası. Sadece akışı yönetir.
* `meeting_pipeline.py`: Whisper, pyannote ve segment hizalama katmanı.
* `meeting_nlp.py`: Özet, to-do, topic tracking, meeting health ve interaction network.
* `report_printer.py`: Terminal çıktısı. Analiz mantığı içermez.
* `meeting_reports.py`: JSON raporlarını storage/search dokümanlarına dönüştürür.
* `elastic_meeting_memory.py`: Local Elasticsearch index ve arama katmanı.
* `meeting_memory.py`: Elasticsearch yokken çalışan hafif local fallback.
* `realtime_session.py`: Canlı segmentlerden incremental snapshot ve event üretir.
* `realtime_demo.py`: WebSocket öncesi real-time davranışı simüle eder.
* `ffmpeg_utils.py`: Lokal FFmpeg PATH ayarı.

Local Elasticsearch:

```powershell
docker compose -f docker-compose.elasticsearch.yml up -d
.\venv\Scripts\python.exe elastic_meeting_memory.py index
.\venv\Scripts\python.exe elastic_meeting_memory.py ask "geçen toplantıda koku şikayeti neydi"
```

## Real-Time'a Hazırlık

Analiz tarafı konuşmacı sayısını sabitlemez. `SPEAKER_00`, `SPEAKER_01`,
`SPEAKER_02` gibi kaç konuşmacı gelirse rapor, konuşmacı dağılımı ve etkileşim
ağı dinamik olarak genişler.

Real-time sürümde hedef akış:

```mermaid
graph LR
    A[Canlı Ses Chunk] --> B[Streaming STT]
    B --> C[Diarization / Speaker Label]
    C --> D[Incremental NLP Analysis]
    D --> E[WebSocket Event]
    D --> F[Elasticsearch Segment Index]
    E --> G[Dashboard / Anlık To-Do Kartı]
```

`realtime_session.py` şimdiden `todo_detected` event'i üretir. WebSocket
katmanı eklendiğinde bu event doğrudan frontend'e gönderilebilir.

## Toplantı Sağlığı Skoru

Skor 0-100 aralığındadır ve şu sinyallerden oluşur:

* Başlangıç skoru: 70
* Konuşmacı bazlı pozitif duygu oranı: en fazla +20
* Konuşmacı bazlı negatif duygu oranı: en fazla -30
* Hızlı konuşmacı geçişleri / olası bölünmeler: en fazla -20
* Bir konuşmacı konuşma süresinin `%65` üstüne çıkarsa dominantlık cezası

Duygu analizi segment başına değil, konuşmacının tüm metni üzerinden yapılır.
Bu hem daha az model çağrısı yapar hem de konuşmacı profili açısından daha
stabil bir sonuç verir.

## Özetleme Modeli

Heuristic özet her zaman üretilir. Bunun yanında otomatik model özeti için
LLM yerine Türkçe encoder modeline dayalı extractive summarization kullanılır:

```powershell
$env:SUMMARY_MODEL_NAME="TURKCELL/roberta-base-turkish-uncased"
```

LLM sadece fallback / karmaşık analiz katmanı olarak opsiyoneldir:

```powershell
$env:OLLAMA_URL="http://localhost:11434"
$env:OLLAMA_MODEL="llama3.1:8b"
$env:ENABLE_LLM_FALLBACK="true"
```

Yeni analizlerde API, summarization modeliyle `model_summary` üretmeyi dener.
Model ayakta/değilse rapor yine oluşur ve durum `model_summary_status` alanında
görünür. `/api/reports/{meeting_id}/llm-summary` endpointi manuel LLM denemesi
için kalır.
