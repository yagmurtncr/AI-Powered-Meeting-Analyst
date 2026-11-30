# 🧠 AI-Powered Meeting Analyst: turn meeting recordings into reports, fully on your computer

<p>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/Whisper-ASR-EE4C2C" />
  <img src="https://img.shields.io/badge/Pyannote-Diarization-blue" />
  <img src="https://img.shields.io/badge/Ollama-Llama%203.1-000000?logo=ollama&logoColor=white" />
  <img src="https://img.shields.io/badge/Elasticsearch-005571?logo=elasticsearch&logoColor=white" />
  <img src="https://img.shields.io/badge/License-MIT-green.svg" />
</p>

A **privacy-first, fully local** meeting analysis system. Upload meeting audio and get a clean
transcript, speaker diarization, summary, action items, and sentiment — all processed
**on-device** so data never leaves the machine.

> 📚 Detailed design and guides live in the docs below (written in Turkish):
> [ARCHITECTURE](ARCHITECTURE.md) · [RUNNING](RUNNING.md) ·
> [DATASET_PREPARATION](DATASET_PREPARATION.md) · [MODEL_EVALUATION](MODEL_EVALUATION.md) ·
> [SPEAKER_IDENTITY_PLAN](SPEAKER_IDENTITY_PLAN.md)

**English** · [Türkçe](README.tr.md)

## What is this?

After a meeting, someone has to write down who said what, what was decided and who will do what next. This project does that for Turkish meetings and calls: give it the recording and it returns a cleaned transcript split by speaker, a short summary, the mood of each speaker, and a list of action items. Everything runs **on your own machine**, so sensitive conversations are never sent to an outside service.

- **Who said what:** voices are separated and each line is labelled with its speaker.
- **What to do next:** decisions, action items and a to-do list are pulled out automatically.
- **Private by design:** local speech models and a local LLM (Ollama, Llama 3.1).
- **Searchable memory:** past meetings are stored in Elasticsearch to look up later.

![From a meeting recording to a ready report](docs/images/how_it_works_en.svg)

## 👀 A real example

Here is part of the report the analyst produced for a real 2-minute complaint call in the repo ([`outputs/1059856_report.md`](outputs/1059856_report.md)). It found both speakers, measured how much each one talked, and listed four follow-up tasks without any manual work.

![Sample report from a real call](docs/images/sample_report_en.svg)

---

## 🔎 Pipeline

<details>
<summary>Detailed pipeline</summary>

```mermaid
flowchart LR
    A["🎙️ Meeting audio"] --> PP["Preprocess<br/>VAD + denoise (Silero)"]
    PP --> DIAR["Speaker diarization<br/>(Pyannote / ECAPA)"]
    DIAR --> STT["Speech-to-text<br/>(Whisper)"]
    STT --> ALIGN["Align + Turkish cleanup"]
    ALIGN --> NLP["Task NLP"]
    NLP --> SUM["Summary<br/>(Ollama · Llama 3.1)"]
    SUM --> MEM[("Elasticsearch<br/>meeting memory")]
    SUM --> REP["Reports<br/>(JSON + Markdown)"]
```

</details>

1. **Audio preprocessing** — VAD & denoising (Silero) to drop non-speech (`audio_preprocessor.py`, `ffmpeg_utils.py`)
2. **Speaker diarization** — "who spoke when" (Pyannote / ECAPA embeddings)
3. **Speech-to-text** — Whisper-based transcription
4. **Alignment & Turkish text cleanup** — merge timestamps + punctuation/spelling
5. **NLP analysis** — task-focused Turkish NLP; optional LLM fallback (`meeting_nlp.py`)
6. **Summarization** — extractive/LLM summary via Ollama (Llama 3.1) (`llm_summary.py`)
7. **Memory & search** — meeting memory indexed in Elasticsearch (`elastic_meeting_memory.py`, `meeting_store.py`)
8. **Reporting** — per-meeting JSON + Markdown reports (`meeting_reports.py`, see `outputs/`)

Orchestrated by `meeting_pipeline.py` and exposed through a FastAPI app (`api_app.py`).

---

## 🚀 Running

```bash
# 1. Configure environment (see .env.example)
cp .env.example .env      # set HF_TOKEN, ELASTICSEARCH_URL, OLLAMA_URL, ...

# 2. Start Elasticsearch (for meeting memory)
docker compose -f docker-compose.elasticsearch.yml up -d

# 3. Start the API app
docker compose -f docker-compose.app.yml up --build
```

See [RUNNING.md](RUNNING.md) for the full, step-by-step guide. A quick proof-of-concept is in
`poc.py`.

---

## ⚙️ Configuration (`.env`)

| Variable | Purpose |
|----------|---------|
| `HF_TOKEN` | Hugging Face token for gated models (diarization) |
| `ELASTICSEARCH_URL` | Meeting-memory index endpoint |
| `OLLAMA_URL` / `OLLAMA_MODEL` | Local LLM for summarization (e.g. `llama3.1:8b`) |
| `SUMMARY_MODEL_NAME` | Turkish summarization model |
| `ENABLE_LLM_FALLBACK` | Use the LLM only when task-NLP is insufficient |

---

## 🛠️ Tech Stack

- **Whisper** (STT), **Pyannote / ECAPA** (diarization), **Silero VAD**
- **Turkish NLP** models + **Ollama / Llama 3.1** for summarization
- **FastAPI** backend, **Elasticsearch** memory, **Docker Compose** deployment
