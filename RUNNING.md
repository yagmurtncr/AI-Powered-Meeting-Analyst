# Çalıştırma Notları

## Local UI ve API

```powershell
.\venv\Scripts\python.exe -m uvicorn api_app:app --host 127.0.0.1 --port 8000
```

Arayüz:

```text
http://127.0.0.1:8000
```

Önemli endpointler:

* `GET /api/health`
* `GET /api/reports`
* `GET /api/reports/{meeting_id}`
* `POST /api/analyze` - ses dosyası yükler ve batch analiz yapar.
* `POST /api/index/local` - JSON raporlarını local fallback memory içine indexler.
* `POST /api/index/elastic` - JSON raporlarını Elasticsearch içine indexler.
* `GET /api/search?q=...&backend=local`
* `GET /api/search?q=...&backend=elastic`
* `POST /api/realtime/{meeting_id}/segment` - real-time segment simülasyonu.
* `GET /api/realtime/{meeting_id}`
* `WS /ws/realtime/{meeting_id}` - WebSocket real-time segment akışı.
* `POST /api/reports/{meeting_id}/llm-summary` - Ollama ile manuel model özeti yenileme.

## Elasticsearch'i Docker ile Çalıştırma

Sadece Elasticsearch:

```powershell
docker compose -f docker-compose.elasticsearch.yml up -d
```

Local makineden API/Python bağlanırken:

```powershell
$env:ELASTICSEARCH_URL="http://localhost:9200"
.\venv\Scripts\python.exe elastic_meeting_memory.py index
```

Docker Compose içindeki API container'ı bağlanırken:

```text
ELASTICSEARCH_URL=http://elasticsearch:9200
```

Sebep: `localhost` container'ın kendi içini gösterir. Compose servisleri birbirine
servis adıyla bağlanır; bu projede servis adı `elasticsearch`.

## API + Elasticsearch Container

Tüm sistemi container ile ayağa kaldırmak için:

```powershell
docker compose -f docker-compose.app.yml up --build
```

Bu modda:

* API: `http://127.0.0.1:8000`
* Elasticsearch: `http://127.0.0.1:9200`
* Container içindeki API'nin ES bağlantısı: `http://elasticsearch:9200`

Not: ML bağımlılıkları ağır olduğu için API image build süresi uzun olabilir.
Geliştirme sırasında pratik yol genelde Elasticsearch'i Docker'da, API'yi venv ile
local çalıştırmaktır.

## Özetleme Modeli

Varsayılan özetleme katmanı LLM değil, Hugging Face Transformers üzerinde
çalışan Türkçe encoder modeline dayalı extractive summarization katmanıdır:

```env
SUMMARY_MODEL_NAME=TURKCELL/roberta-base-turkish-uncased
SUMMARY_SENTENCE_COUNT=5
```

Bu yaklaşım toplantıdan en temsilî cümleleri seçer. Abstractive haber
özetleme modellerine göre daha az yaratıcıdır ama toplantı notlarında uydurma
isim/olay üretme riski çok daha düşüktür.

LLM sadece fallback olarak kullanılacaksa:

```powershell
ollama pull llama3.1:8b
$env:OLLAMA_URL="http://localhost:11434"
$env:OLLAMA_MODEL="llama3.1:8b"
$env:ENABLE_LLM_FALLBACK="true"
```

`.env` içine kalıcı koymak istersen `.env.example` dosyasındaki alanları
kullanabilirsin.

## Veri Saklama Kararı

Bu proje için önerilen yapı:

```text
SQLite/PostgreSQL = ana kayıt sistemi
Elasticsearch    = arama ve filtreleme indeksi
JSON outputs     = geliştirme/debug çıktısı
```

MongoDB bu proje için ilk tercih değil. Toplantı, segment, konuşmacı, to-do ve
event verileri ilişkisel sorgulara daha uygun. Başlangıçta SQLite yeterli olur;
demo büyüyünce PostgreSQL'e geçmek daha temizdir. Elasticsearch tek başına ana
veritabanı gibi kullanılmamalı; search index olarak kalmalı.

## Önerilen Geliştirme Sırası

1. `docker-compose.elasticsearch.yml` ile Elasticsearch'i başlat.
2. FastAPI'yi local venv ile çalıştır.
3. UI'dan mevcut raporları kontrol et.
4. `Elastic Index` butonuyla raporları Elasticsearch'e yaz.
5. `backend=elastic` ile arama yap.
6. Yeni analiz çalıştırıp `model_summary_status` alanını kontrol et.
7. Gerekirse LLM fallback'i açıp zor raporlarda Ollama'yı dene.
7. Real-time demo segmentleriyle `todo_detected` event akışını test et.
