import argparse
import os

from meeting_reports import iter_report_documents, iter_segment_documents


DEFAULT_ES_URL = os.getenv("ELASTICSEARCH_URL", "http://localhost:9200")
SEGMENT_INDEX = os.getenv("MEETING_SEGMENT_INDEX", "meeting_segments")
REPORT_INDEX = os.getenv("MEETING_REPORT_INDEX", "meeting_reports")


def create_client(url=DEFAULT_ES_URL):
    try:
        from elasticsearch import Elasticsearch
    except ImportError as exc:
        raise RuntimeError(
            "Elasticsearch client kurulu değil. `pip install -r requirements.txt` çalıştır."
        ) from exc

    client = Elasticsearch(url, request_timeout=3, max_retries=0, retry_on_timeout=False)
    if not client.ping():
        raise RuntimeError(
            f"Elasticsearch erişilemiyor: {url}. Local ES'i başlatıp tekrar dene."
        )
    return client


def ensure_indices(client):
    if not client.indices.exists(index=SEGMENT_INDEX):
        client.indices.create(index=SEGMENT_INDEX, mappings=_segment_mappings())
    else:
        client.indices.put_mapping(index=SEGMENT_INDEX, properties=_segment_mappings()["properties"])

    if not client.indices.exists(index=REPORT_INDEX):
        client.indices.create(index=REPORT_INDEX, mappings=_report_mappings())
    else:
        client.indices.put_mapping(index=REPORT_INDEX, properties=_report_mappings()["properties"])


def index_outputs(outputs_dir="outputs", url=DEFAULT_ES_URL):
    client = create_client(url)
    ensure_indices(client)

    report_count = 0
    for report in iter_report_documents(outputs_dir):
        client.index(index=REPORT_INDEX, id=report["id"], document=report)
        report_count += 1

    segment_count = 0
    for document in iter_segment_documents(outputs_dir):
        client.index(index=SEGMENT_INDEX, id=document["id"], document=document)
        segment_count += 1

    client.indices.refresh(index=SEGMENT_INDEX)
    client.indices.refresh(index=REPORT_INDEX)
    return report_count, segment_count


def index_report_document(report, url=DEFAULT_ES_URL):
    client = create_client(url)
    ensure_indices(client)
    client.index(index=REPORT_INDEX, id=report["id"], document=report)
    client.indices.refresh(index=REPORT_INDEX)


def index_segment_document(document, url=DEFAULT_ES_URL):
    client = create_client(url)
    ensure_indices(client)
    client.index(index=SEGMENT_INDEX, id=document["id"], document=document)
    client.indices.refresh(index=SEGMENT_INDEX)


def search_segments(
    query,
    top_k=5,
    url=DEFAULT_ES_URL,
    meeting_id=None,
    speaker=None,
    todo_status=None,
    date_from=None,
    date_to=None,
):
    client = create_client(url)
    filters = []
    if meeting_id:
        filters.append({"term": {"meeting_id": meeting_id}})
    if speaker:
        filters.append({"term": {"speaker": speaker}})
    if todo_status:
        filters.append({"term": {"todo_statuses": todo_status}})
    if date_from or date_to:
        range_filter = {}
        if date_from:
            range_filter["gte"] = date_from
        if date_to:
            range_filter["lte"] = date_to
        filters.append({"range": {"indexed_at": range_filter}})

    response = client.search(
        index=SEGMENT_INDEX,
        size=top_k,
        query={
            "bool": {
                "must": [
                    {
                        "multi_match": {
                            "query": query,
                            "fields": ["text^4", "speaker", "sentiment", "keywords^2"],
                            "type": "best_fields",
                            "fuzziness": "AUTO",
                        }
                    }
                ],
                "filter": filters,
            }
        },
        highlight={"fields": {"text": {}}},
    )

    return [_hit_to_result(hit) for hit in response["hits"]["hits"]]


def answer_from_elastic(
    query,
    top_k=5,
    url=DEFAULT_ES_URL,
    meeting_id=None,
    speaker=None,
    todo_status=None,
    date_from=None,
    date_to=None,
):
    matches = search_segments(
        query,
        top_k=top_k,
        url=url,
        meeting_id=meeting_id,
        speaker=speaker,
        todo_status=todo_status,
        date_from=date_from,
        date_to=date_to,
    )
    if not matches:
        return {
            "answer": "Elasticsearch içinde bu soru için eşleşme bulunamadı.",
            "sources": [],
        }

    context = " ".join(match["text"] for match in matches[:3])
    return {
        "answer": f"En ilgili kayıtlar şunu gösteriyor: {context}",
        "sources": matches,
    }


def _hit_to_result(hit):
    source = hit["_source"]
    return {
        "score": round(hit["_score"], 4),
        "meeting": source["meeting"],
        "time": source["time"],
        "speaker": source["speaker"],
        "sentiment": source.get("sentiment", "N/A"),
        "text": source["text"],
        "todo_statuses": source.get("todo_statuses", []),
        "indexed_at": source.get("indexed_at"),
        "highlight": hit.get("highlight", {}).get("text", []),
    }


def _segment_mappings():
    return {
        "properties": {
            "meeting_id": {"type": "keyword"},
            "meeting": {"type": "keyword"},
            "segment_index": {"type": "integer"},
            "start": {"type": "float"},
            "end": {"type": "float"},
            "time": {"type": "keyword"},
            "speaker": {"type": "keyword"},
            "sentiment": {"type": "keyword"},
            "text": {"type": "text", "analyzer": "standard"},
            "keywords": {"type": "keyword"},
            "has_todo": {"type": "boolean"},
            "todo_ids": {"type": "keyword"},
            "todo_statuses": {"type": "keyword"},
            "todo_priorities": {"type": "keyword"},
            "indexed_at": {"type": "date"},
        }
    }


def _report_mappings():
    return {
        "properties": {
            "meeting_id": {"type": "keyword"},
            "meeting": {"type": "keyword"},
            "keywords": {"type": "keyword"},
            "speaker_sentiments": {"type": "object", "enabled": True},
            "model_summary": {"type": "text", "analyzer": "standard"},
            "executive_summary": {"type": "object", "enabled": True},
            "topic_timeline": {"type": "object", "enabled": True},
            "action_items": {"type": "object", "enabled": True},
            "todo_list": {"type": "object", "enabled": True},
            "todo_count": {"type": "integer"},
            "todo_statuses": {"type": "keyword"},
            "meeting_health": {"type": "object", "enabled": True},
            "interaction_network": {"type": "object", "enabled": True},
            "indexed_at": {"type": "date"},
        }
    }


def main():
    parser = argparse.ArgumentParser(description="Elasticsearch tabanlı meeting memory")
    parser.add_argument("--url", default=DEFAULT_ES_URL)
    subparsers = parser.add_subparsers(dest="command", required=True)

    index_parser = subparsers.add_parser("index")
    index_parser.add_argument("--outputs-dir", default="outputs")

    ask_parser = subparsers.add_parser("ask")
    ask_parser.add_argument("query")
    ask_parser.add_argument("--top-k", type=int, default=5)

    args = parser.parse_args()

    try:
        if args.command == "index":
            report_count, segment_count = index_outputs(args.outputs_dir, url=args.url)
            print(
                f"Elasticsearch index hazır: {report_count} rapor, "
                f"{segment_count} segment"
            )
        elif args.command == "ask":
            result = answer_from_elastic(args.query, top_k=args.top_k, url=args.url)
            print(result["answer"])
            for source in result["sources"]:
                print(
                    f"- {source['score']:.4f} | {source['meeting']} "
                    f"[{source['time']}] {source['speaker']}: {source['text']}"
                )
    except RuntimeError as exc:
        print(f"[HATA] {exc}")


if __name__ == "__main__":
    main()
