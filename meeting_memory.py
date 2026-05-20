import argparse
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

from meeting_reports import iter_segment_documents


def build_memory_index(outputs_dir="outputs", memory_dir="memory"):
    documents = []

    for document in iter_segment_documents(outputs_dir):
        documents.append(
            {
                "meeting": document["meeting"],
                "time": document["time"],
                "speaker": document["speaker"],
                "text": document["text"],
                "todo_statuses": document.get("todo_statuses", []),
                "indexed_at": document.get("indexed_at"),
                "tokens": _tokenize(document["text"]),
            }
        )

    idf = _build_idf(documents)
    index = {
        "documents": [
            {key: value for key, value in doc.items() if key != "tokens"}
            | {"tf": dict(Counter(doc["tokens"]))}
            for doc in documents
        ],
        "idf": idf,
    }

    memory_path = Path(memory_dir)
    memory_path.mkdir(exist_ok=True)
    index_path = memory_path / "meeting_memory.json"
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    return index_path, len(documents)


def search_memory(
    query,
    memory_dir="memory",
    top_k=5,
    meeting_id=None,
    speaker=None,
    todo_status=None,
    date_from=None,
    date_to=None,
):
    index_path = Path(memory_dir) / "meeting_memory.json"
    if not index_path.exists():
        build_memory_index()

    index = json.loads(index_path.read_text(encoding="utf-8"))
    query_tokens = _tokenize(query)
    if not query_tokens:
        return []

    query_tf = Counter(query_tokens)
    query_vector = _tfidf_vector(query_tf, index["idf"])
    results = []

    for doc in index["documents"]:
        if meeting_id and _meeting_id(doc["meeting"]) != meeting_id:
            continue
        if speaker and doc["speaker"] != speaker:
            continue
        if todo_status and todo_status not in doc.get("todo_statuses", []):
            continue
        if date_from and (not doc.get("indexed_at") or doc["indexed_at"] < date_from):
            continue
        if date_to and (not doc.get("indexed_at") or doc["indexed_at"] > date_to):
            continue

        doc_vector = _tfidf_vector(doc["tf"], index["idf"])
        score = _cosine_similarity(query_vector, doc_vector)
        if score > 0:
            results.append(
                {
                    "score": round(score, 4),
                    "meeting": doc["meeting"],
                    "time": doc["time"],
                    "speaker": doc["speaker"],
                    "text": doc["text"],
                    "todo_statuses": doc.get("todo_statuses", []),
                    "indexed_at": doc.get("indexed_at"),
                }
            )

    return sorted(results, key=lambda item: item["score"], reverse=True)[:top_k]


def answer_from_memory(
    query,
    memory_dir="memory",
    top_k=5,
    meeting_id=None,
    speaker=None,
    todo_status=None,
    date_from=None,
    date_to=None,
):
    matches = search_memory(
        query,
        memory_dir=memory_dir,
        top_k=top_k,
        meeting_id=meeting_id,
        speaker=speaker,
        todo_status=todo_status,
        date_from=date_from,
        date_to=date_to,
    )
    if not matches:
        return {
            "answer": "Bu soru için geçmiş toplantı kayıtlarında eşleşme bulunamadı.",
            "sources": [],
        }

    context = " ".join(match["text"] for match in matches[:3])
    return {
        "answer": f"En ilgili kayıtlar şunu gösteriyor: {context}",
        "sources": matches,
    }


def _build_idf(documents):
    document_frequency = defaultdict(int)
    total_docs = max(len(documents), 1)

    for doc in documents:
        for token in set(doc["tokens"]):
            document_frequency[token] += 1

    return {
        token: math.log((1 + total_docs) / (1 + count)) + 1
        for token, count in document_frequency.items()
    }


def _tfidf_vector(tf, idf):
    return {
        token: count * idf.get(token, 0.0)
        for token, count in tf.items()
        if token in idf
    }


def _cosine_similarity(left, right):
    common = set(left) & set(right)
    numerator = sum(left[token] * right[token] for token in common)
    left_norm = math.sqrt(sum(value * value for value in left.values()))
    right_norm = math.sqrt(sum(value * value for value in right.values()))
    if not left_norm or not right_norm:
        return 0.0
    return numerator / (left_norm * right_norm)


def _tokenize(text):
    cleaned = re.sub(r"[^a-zA-ZçğıöşüÇĞİÖŞÜ0-9\s]", " ", text.lower())
    return [token for token in cleaned.split() if len(token) >= 3]


def _meeting_id(path):
    return Path(path).stem


def main():
    parser = argparse.ArgumentParser(description="Toplantılar arası yerel hafıza aracı")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("index", help="outputs klasöründeki raporları indeksler")

    search_parser = subparsers.add_parser("ask", help="geçmiş toplantılarda arama yapar")
    search_parser.add_argument("query")
    search_parser.add_argument("--top-k", type=int, default=5)

    args = parser.parse_args()

    if args.command == "index":
        index_path, count = build_memory_index()
        print(f"Memory index hazır: {index_path} ({count} segment)")
    elif args.command == "ask":
        result = answer_from_memory(args.query, top_k=args.top_k)
        print(result["answer"])
        for source in result["sources"]:
            print(
                f"- {source['score']:.4f} | {source['meeting']} "
                f"[{source['time']}] {source['speaker']}: {source['text']}"
            )


if __name__ == "__main__":
    main()
