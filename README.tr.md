# 🧠 AI-Powered Meeting Analyst: toplantı kayıtlarını tamamen kendi bilgisayarınızda rapora dönüştürün

<p>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/Whisper-ASR-EE4C2C" />
  <img src="https://img.shields.io/badge/Pyannote-Diarization-blue" />
  <img src="https://img.shields.io/badge/Ollama-Llama%203.1-000000?logo=ollama&logoColor=white" />
  <img src="https://img.shields.io/badge/Elasticsearch-005571?logo=elasticsearch&logoColor=white" />
  <img src="https://img.shields.io/badge/License-MIT-green.svg" />
</p>

**Gizliliği önceleyen, tamamen yerel** bir toplantı analiz sistemi. Toplantı sesini yükleyin; temiz bir döküm,
konuşmacı ayrıştırma, özet, aksiyon maddeleri ve duygu analizi alın. Her şey **cihaz üzerinde** işlenir,
veri makineden dışarı çıkmaz.

> 📚 Ayrıntılı tasarım ve rehberler şu belgelerde (Türkçe):
> [ARCHITECTURE](ARCHITECTURE.md) · [RUNNING](RUNNING.md) ·
> [DATASET_PREPARATION](DATASET_PREPARATION.md) · [MODEL_EVALUATION](MODEL_EVALUATION.md) ·
> [SPEAKER_IDENTITY_PLAN](SPEAKER_IDENTITY_PLAN.md)

[English](README.md) · **Türkçe**

## Bu nedir?

Bir toplantıdan sonra birinin kimin ne dediğini, neye karar verildiğini ve sırada kimin ne yapacağını yazması gerekir. Bu proje bunu Türkçe toplantılar ve görüşmeler için yapar: kaydı verin, konuşmacılara ayrılmış temiz bir döküm, kısa bir özet, her konuşmacının duygu durumu ve bir aksiyon listesi geri alın. Her şey **kendi makinenizde** çalışır; hassas görüşmeler hiçbir dış servise gönderilmez.

- **Kim ne dedi:** sesler ayrılır ve her satır konuşmacısıyla etiketlenir.
- **Sırada ne var:** kararlar, aksiyon maddeleri ve yapılacaklar listesi otomatik çıkarılır.
- **Tasarımı gereği gizli:** yerel konuşma modelleri ve yerel bir LLM (Ollama, Llama 3.1).
- **Aranabilir hafıza:** geçmiş toplantılar sonradan bulmak için Elasticsearch'te saklanır.

![Toplantı kaydından hazır rapora](docs/images/how_it_works_tr.svg)

## 👀 Gerçek bir örnek

Repodaki gerçek, 2 dakikalık bir şikâyet görüşmesi için üretilen raporun bir bölümü ([`outputs/1059856_report.md`](outputs/1059856_report.md)). Sistem iki konuşmacıyı da buldu, her birinin ne kadar konuştuğunu ölçtü ve hiçbir elle müdahale olmadan dört takip görevini listeledi.

![Gerçek bir görüşmeden örnek rapor](docs/images/sample_report_tr.svg)

---

## 🔎 Akış

<details>
<summary>Ayrıntılı akış</summary>

```mermaid
flowchart LR
    A["🎙️ Toplantı sesi"] --> PP["Ön işleme<br/>VAD + gürültü giderme (Silero)"]
    PP --> DIAR["Konuşmacı ayrıştırma<br/>(Pyannote / ECAPA)"]
    DIAR --> STT["Konuşmadan metne<br/>(Whisper)"]
    STT --> ALIGN["Hizalama + Türkçe temizlik"]
    ALIGN --> NLP["Görev odaklı NLP"]
    NLP --> SUM["Özet<br/>(Ollama · Llama 3.1)"]
    SUM --> MEM[("Elasticsearch<br/>toplantı hafızası")]
    SUM --> REP["Raporlar<br/>(JSON + Markdown)"]
```

</details>

1. **Ses ön işleme**: konuşma olmayan kısımları atmak için VAD ve gürültü giderme (Silero) (`audio_preprocessor.py`, `ffmpeg_utils.py`)
2. **Konuşmacı ayrıştırma**: "kim ne zaman konuştu" (Pyannote / ECAPA gömmeleri)
3. **Konuşmadan metne**: Whisper tabanlı yazıya dökme
4. **Hizalama ve Türkçe metin temizliği**: zaman damgalarını birleştirme + noktalama/yazım
5. **NLP analizi**: görev odaklı Türkçe NLP; isteğe bağlı LLM yedeği (`meeting_nlp.py`)
6. **Özetleme**: Ollama (Llama 3.1) ile çıkarımsal/LLM özeti (`llm_summary.py`)
7. **Hafıza ve arama**: Elasticsearch'te indekslenen toplantı hafızası (`elastic_meeting_memory.py`, `meeting_store.py`)
8. **Raporlama**: her toplantı için JSON + Markdown raporlar (`meeting_reports.py`, bkz. `outputs/`)

Akışı `meeting_pipeline.py` yönetir ve bir FastAPI uygulaması (`api_app.py`) üzerinden sunulur.

---

## 🚀 Çalıştırma

```bash
# 1. Ortamı yapılandırın (bkz. .env.example)
cp .env.example .env      # HF_TOKEN, ELASTICSEARCH_URL, OLLAMA_URL, ... ayarlayın

# 2. Elasticsearch'ü başlatın (toplantı hafızası için)
docker compose -f docker-compose.elasticsearch.yml up -d

# 3. API uygulamasını başlatın
docker compose -f docker-compose.app.yml up --build
```

Adım adım tam rehber için [RUNNING.md](RUNNING.md) dosyasına bakın. Hızlı bir kavram kanıtı
`poc.py` içinde.

---

## ⚙️ Yapılandırma (`.env`)

| Değişken | Amaç |
|----------|------|
| `HF_TOKEN` | Erişimi kısıtlı modeller için Hugging Face token'ı (ayrıştırma) |
| `ELASTICSEARCH_URL` | Toplantı hafızası indeks adresi |
| `OLLAMA_URL` / `OLLAMA_MODEL` | Özetleme için yerel LLM (ör. `llama3.1:8b`) |
| `SUMMARY_MODEL_NAME` | Türkçe özetleme modeli |
| `ENABLE_LLM_FALLBACK` | LLM'i yalnızca görev NLP'si yetersiz kaldığında kullan |

---

## 🛠️ Teknolojiler

- **Whisper** (STT), **Pyannote / ECAPA** (ayrıştırma), **Silero VAD**
- Özetleme için **Türkçe NLP** modelleri + **Ollama / Llama 3.1**
- **FastAPI** backend, **Elasticsearch** hafıza, **Docker Compose** dağıtımı
