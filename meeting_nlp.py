import json
import re
from collections import Counter, defaultdict
from pathlib import Path


TURKISH_STOPWORDS = {
    "acaba", "ama", "aslinda", "az", "bazı", "belki", "biri", "birkaç",
    "birşey", "biz", "bu", "çok", "çünkü", "da", "daha", "de", "defa",
    "diye", "eğer", "en", "gibi", "hem", "hep", "hepsi", "her", "hiç",
    "için", "ile", "ise", "kez", "ki", "kim", "mı", "mi", "mu", "mü",
    "nasıl", "ne", "neden", "nerde", "nerede", "nereye", "niye", "o",
    "sanki", "şey", "siz", "şu", "tüm", "ve", "veya", "ya", "yani",
}

ACTION_PATTERNS = [
    r"\b(?P<owner>[A-ZÇĞİÖŞÜ][a-zçğıöşü]+)\s+(?P<task>[^.!?]{3,120}?\b(?:hazırlayacak|gönderecek|kontrol edecek|paylaşacak|tamamlayacak|yapacak|iletecek|çıkartacak))\b",
    r"\b(?P<task>[^.!?]{3,140}?\b(?:hazırlanması|gönderilmesi|kontrol edilmesi|tamamlanması|paylaşılması))\s+(?:gerekiyor|lazım|gerekli)\b",
    r"\b(?P<task>[^.!?]{3,140}?\b(?:yapmamız|bitirmemiz|hazırlamamız|göndermemiz|kontrol etmemiz))\s+(?:gerekiyor|lazım|gerekli)\b",
    r"\b(?P<task>[^.!?]{3,140}?\b(?:müdahale|inceleme|talep|şikayet)[^.!?]{0,80}?\b(?:sağlanacak|oluşturuldu|oluşturdum|oluşturuyorum|talep edilmektedir))\b",
]

DATE_PATTERNS = [
    r"\bbugün\b",
    r"\byarın\b",
    r"\bhaftaya\b",
    r"\b(?:pazartesi|salı|çarşamba|perşembe|cuma|cumartesi|pazar)\b",
    r"\b\d{1,2}[./-]\d{1,2}(?:[./-]\d{2,4})?\b",
    r"\b\d{1,2}\s+(?:ocak|şubat|mart|nisan|mayıs|haziran|temmuz|ağustos|eylül|ekim|kasım|aralık)\b",
]

DECISION_CUES = (
    "karar verdik", "kararlaştırdık", "onayladık", "netleştirdik",
    "bundan sonra", "şu şekilde ilerleyelim", "kabul edildi",
)


def format_time(seconds):
    minutes = int(seconds // 60)
    secs = int(seconds % 60)
    return f"{minutes:02d}:{secs:02d}"


def build_transcript_text(segments):
    lines = []
    for segment in segments:
        lines.append(
            f"[{format_time(segment['start'])}-{format_time(segment['end'])}] "
            f"{segment['speaker']}: {segment['text']}"
        )
    return "\n".join(lines)


def extract_keywords(segments, limit=12):
    words = []
    for segment in segments:
        clean_text = re.sub(r"[^a-zA-ZçğıöşüÇĞİÖŞÜ\s]", " ", segment["text"].lower())
        for word in clean_text.split():
            if len(word) >= 4 and word not in TURKISH_STOPWORDS:
                words.append(word)
    return [word for word, _ in Counter(words).most_common(limit)]


def generate_executive_summary(segments, max_items=5):
    if not segments:
        return []

    keywords = set(extract_keywords(segments, limit=10))
    scored = []
    for index, segment in enumerate(segments):
        text = segment["text"].strip()
        if len(text) < 15:
            continue

        lower_text = text.lower()
        score = 0
        score += sum(1 for keyword in keywords if keyword in lower_text)
        score += 3 if any(cue in lower_text for cue in DECISION_CUES) else 0
        score += 2 if _looks_like_action(lower_text) else 0
        score += min(len(text) / 120, 2)
        scored.append((score, index, segment))

    top_segments = sorted(scored, reverse=True)[:max_items]
    return [
        {
            "time": format_time(segment["start"]),
            "speaker": segment["speaker"],
            "text": segment["text"],
        }
        for _, _, segment in sorted(top_segments, key=lambda item: item[1])
    ]


def extract_action_items(segments):
    action_items = []
    for segment in segments:
        text = segment["text"].strip()
        lower_text = text.lower()
        if not _looks_like_action(lower_text):
            continue

        owner = segment["speaker"]
        task = text

        for pattern in ACTION_PATTERNS:
            match = re.search(pattern, text, flags=re.IGNORECASE)
            if match:
                owner = match.groupdict().get("owner") or owner
                task = match.groupdict().get("task") or task
                break

        action_items.append(
            {
                "time": format_time(segment["start"]),
                "owner": owner,
                "task": _clean_task(task),
                "due_hint": _extract_due_hint(lower_text),
                "source": text,
            }
        )

    return action_items


def build_todo_list(action_items):
    todos = []
    for index, item in enumerate(action_items, start=1):
        source = item.get("source", "")
        priority = _estimate_priority(source)
        todos.append(
            {
                "id": f"TODO-{index:03d}",
                "status": "open",
                "priority": priority,
                "owner": item["owner"],
                "task": item["task"],
                "due_hint": item.get("due_hint"),
                "created_at": item["time"],
                "source": source,
            }
        )
    return todos


def extract_decisions(segments):
    decisions = []
    for segment in segments:
        lower_text = segment["text"].lower()
        if any(cue in lower_text for cue in DECISION_CUES):
            decisions.append(
                {
                    "time": format_time(segment["start"]),
                    "speaker": segment["speaker"],
                    "text": segment["text"],
                }
            )
    return decisions


def track_topics(segments, window_size=4):
    semantic_topics = _track_topics_semantic(segments, window_size)
    if semantic_topics:
        return semantic_topics

    topics = []
    current_topic = None

    for start_index in range(0, len(segments), window_size):
        window = segments[start_index:start_index + window_size]
        if not window:
            continue

        keywords = extract_keywords(window, limit=4)
        title = _topic_title(keywords)
        topic = {
            "start": format_time(window[0]["start"]),
            "end": format_time(window[-1]["end"]),
            "title": title,
            "keywords": keywords,
            "speakers": sorted({item["speaker"] for item in window}),
        }

        if current_topic and current_topic["title"] == topic["title"]:
            current_topic["end"] = topic["end"]
            current_topic["keywords"] = list(
                dict.fromkeys(current_topic["keywords"] + topic["keywords"])
            )[:6]
            current_topic["speakers"] = sorted(
                set(current_topic["speakers"]) | set(topic["speakers"])
            )
        else:
            topics.append(topic)
            current_topic = topic

    return topics


def _track_topics_semantic(segments, window_size):
    try:
        from summary_model import embed_texts
    except Exception:
        return []

    windows = []
    for start_index in range(0, len(segments), window_size):
        window = segments[start_index:start_index + window_size]
        if not window:
            continue
        text = " ".join(item["text"] for item in window)
        keywords = extract_keywords(window, limit=5)
        windows.append(
            {
                "start": format_time(window[0]["start"]),
                "end": format_time(window[-1]["end"]),
                "text": text,
                "keywords": keywords,
                "speakers": sorted({item["speaker"] for item in window}),
            }
        )

    if not windows:
        return []

    embeddings = embed_texts([item["text"] for item in windows])
    topics = []
    current = None

    for index, window in enumerate(windows):
        title = _semantic_topic_title(window["keywords"], window["text"])
        topic = {
            "start": window["start"],
            "end": window["end"],
            "title": title,
            "keywords": window["keywords"],
            "speakers": window["speakers"],
        }

        if (
            current
            and current["title"] == topic["title"]
            and _cosine(embeddings[index - 1], embeddings[index]) > 0.92
        ):
            current["end"] = topic["end"]
            current["keywords"] = list(dict.fromkeys(current["keywords"] + topic["keywords"]))[:6]
            current["speakers"] = sorted(set(current["speakers"]) | set(topic["speakers"]))
        else:
            topics.append(topic)
            current = topic

    return topics


def build_interaction_network(segments):
    nodes = defaultdict(
        lambda: {
            "talk_time_seconds": 0.0,
            "turn_count": 0,
            "positive": 0,
            "negative": 0,
        }
    )
    edges = Counter()
    interruption_edges = Counter()
    previous = None

    for segment in segments:
        speaker = segment["speaker"]
        nodes[speaker]["talk_time_seconds"] += max(0, segment["end"] - segment["start"])
        nodes[speaker]["turn_count"] += 1

        sentiment = segment.get("sentiment", "").lower()
        if "pozitif" in sentiment:
            nodes[speaker]["positive"] += 1
        elif "negatif" in sentiment:
            nodes[speaker]["negative"] += 1

        if previous and previous["speaker"] != speaker:
            edge = (previous["speaker"], speaker)
            edges[edge] += 1
            if segment["start"] - previous["end"] < 0.7:
                interruption_edges[edge] += 1
        previous = segment

    graph_edges = []
    for (source, target), count in edges.items():
        graph_edges.append(
            {
                "source": source,
                "target": target,
                "turn_transitions": count,
                "fast_transitions": interruption_edges[(source, target)],
            }
        )

    dominant_speaker = None
    if nodes:
        dominant_speaker = max(
            nodes.items(),
            key=lambda item: (item[1]["talk_time_seconds"], item[1]["turn_count"]),
        )[0]

    return {
        "nodes": {
            speaker: {
                **stats,
                "talk_time_seconds": round(stats["talk_time_seconds"], 2),
            }
            for speaker, stats in sorted(nodes.items())
        },
        "edges": sorted(
            graph_edges,
            key=lambda item: (item["source"], item["target"]),
        ),
        "speaker_count": len(nodes),
        "dominant_speaker": dominant_speaker,
        "mermaid": render_interaction_mermaid(graph_edges),
    }


def calculate_speaker_sentiments(segments):
    speaker_votes = defaultdict(Counter)
    for segment in segments:
        sentiment = segment.get("sentiment", "N/A")
        if sentiment and sentiment != "N/A":
            speaker_votes[segment["speaker"]][sentiment] += 1

    speaker_sentiments = {}
    for speaker, votes in speaker_votes.items():
        speaker_sentiments[speaker] = votes.most_common(1)[0][0]
    return dict(sorted(speaker_sentiments.items()))


def calculate_meeting_health(segments, speaker_sentiments=None):
    total_duration = sum(max(0, item["end"] - item["start"]) for item in segments)
    talk_time = defaultdict(float)
    sentiment_counts = Counter()
    fast_turn_changes = 0

    previous = None
    for segment in segments:
        duration = max(0, segment["end"] - segment["start"])
        talk_time[segment["speaker"]] += duration

        if previous and previous["speaker"] != segment["speaker"]:
            gap = segment["start"] - previous["end"]
            if gap < 0.7:
                fast_turn_changes += 1
        previous = segment

    speaker_sentiments = speaker_sentiments or calculate_speaker_sentiments(segments)
    for sentiment in speaker_sentiments.values():
        lower_sentiment = sentiment.lower()
        if "pozitif" in lower_sentiment:
            sentiment_counts["positive"] += 1
        elif "negatif" in lower_sentiment:
            sentiment_counts["negative"] += 1
        elif lower_sentiment and lower_sentiment != "n/a":
            sentiment_counts["neutral"] += 1

    speaker_share = {
        speaker: round((seconds / total_duration) * 100, 1) if total_duration else 0
        for speaker, seconds in sorted(talk_time.items())
    }

    total_sentiments = sum(sentiment_counts.values())
    positive_ratio = (
        sentiment_counts["positive"] / total_sentiments if total_sentiments else 0
    )
    negative_ratio = (
        sentiment_counts["negative"] / total_sentiments if total_sentiments else 0
    )

    health_score = 70
    health_score += int(positive_ratio * 20)
    health_score -= int(negative_ratio * 30)
    health_score -= min(fast_turn_changes * 2, 20)

    if speaker_share:
        dominant_share = max(speaker_share.values())
        if dominant_share > 65:
            health_score -= min(int((dominant_share - 65) / 2), 15)

    health_score = max(0, min(100, health_score))

    return {
        "duration_seconds": round(total_duration, 2),
        "speaker_count": len(talk_time),
        "speaker_share_percent": speaker_share,
        "sentiment_counts": dict(sentiment_counts),
        "fast_turn_changes": fast_turn_changes,
        "scoring_basis": {
            "base": 70,
            "positive_speaker_bonus_max": 20,
            "negative_speaker_penalty_max": 30,
            "fast_turn_penalty_max": 20,
            "dominance_penalty_threshold_percent": 65,
        },
        "health_score": health_score,
    }


def build_meeting_report(audio_path, segments):
    action_items = extract_action_items(segments)
    speaker_sentiments = calculate_speaker_sentiments(segments)
    return {
        "audio_path": audio_path,
        "keywords": extract_keywords(segments),
        "executive_summary": generate_executive_summary(segments),
        "model_summary": None,
        "model_summary_status": "not_generated",
        "model_summary_error": None,
        "speaker_sentiments": speaker_sentiments,
        "decisions": extract_decisions(segments),
        "topic_timeline": track_topics(segments),
        "action_items": action_items,
        "todo_list": build_todo_list(action_items),
        "interaction_network": build_interaction_network(segments),
        "meeting_health": calculate_meeting_health(segments, speaker_sentiments),
        "transcript": segments,
    }


def save_report(report, output_dir="outputs"):
    output_path = Path(output_dir)
    output_path.mkdir(exist_ok=True)

    stem = Path(report["audio_path"]).stem
    json_path = output_path / f"{stem}_analysis.json"
    md_path = output_path / f"{stem}_report.md"

    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    md_path.write_text(render_markdown_report(report), encoding="utf-8")

    return json_path, md_path


def render_markdown_report(report):
    health = report["meeting_health"]
    network = report.get("interaction_network", {})
    lines = [
        "# Akıllı Toplantı Analizi",
        "",
        f"**Ses dosyası:** `{report['audio_path']}`",
        f"**Toplantı sağlık skoru:** {health['health_score']}/100",
        f"**Konuşmacı sayısı:** {health.get('speaker_count', 0)}",
        f"**Hızlı konuşmacı geçişleri:** {health['fast_turn_changes']}",
        f"**Dominant konuşmacı:** {network.get('dominant_speaker') or 'Bulunamadı.'}",
        "",
        "## Konuşmacı Duyguları",
    ]

    preprocessing = report.get("preprocessing")
    if preprocessing:
        lines[4:4] = [
            f"**Analiz dosyası:** `{preprocessing.get('analysis_path')}`",
            (
                "**Analiz aralığı:** "
                f"{format_time(preprocessing.get('analysis_start', 0))} - "
                f"{format_time(preprocessing.get('analysis_start', 0) + preprocessing.get('analysis_duration', 0))}"
            ),
            f"**Konuşma yoğunluğu:** %{round(preprocessing.get('speech_ratio', 0) * 100)}",
        ]

    if report.get("speaker_sentiments"):
        for speaker, sentiment in report["speaker_sentiments"].items():
            lines.append(f"- {speaker}: {sentiment}")
    else:
        lines.append("- Bulunamadı.")

    lines.extend([
        "",
        "## Anahtar Kelimeler",
        ", ".join(report["keywords"]) or "Bulunamadı.",
        "",
        "## Yönetici Özeti",
    ])

    lines.extend(_bullet_lines(report["executive_summary"], "text"))
    if report.get("model_summary"):
        lines.extend(["", "## Model Özeti", report["model_summary"]])

    lines.extend(["", "## Konu Zaman Çizelgesi"])
    if report.get("topic_timeline"):
        for topic in report["topic_timeline"]:
            keywords = ", ".join(topic["keywords"]) or "anahtar kelime yok"
            lines.append(f"- [{topic['start']}-{topic['end']}] {topic['title']} ({keywords})")
    else:
        lines.append("- Bulunamadı.")

    lines.extend(["", "## Kararlar"])
    lines.extend(_bullet_lines(report["decisions"], "text"))
    lines.extend(["", "## Aksiyon Maddeleri"])

    if report["action_items"]:
        for item in report["action_items"]:
            due = f" | zaman ipucu: {item['due_hint']}" if item["due_hint"] else ""
            lines.append(f"- [{item['time']}] {item['owner']}: {_clean_task(item['task'])}{due}")
    else:
        lines.append("- Bulunamadı.")

    lines.extend(["", "## To-Do List"])
    if report.get("todo_list"):
        for todo in report["todo_list"]:
            due = f" | due: {todo['due_hint']}" if todo["due_hint"] else ""
            lines.append(
                f"- [{todo['status']}] {todo['id']} | {todo['priority']} | "
                f"{todo['owner']}: {_clean_task(todo['task'])}{due}"
            )
    else:
        lines.append("- Bulunamadı.")

    lines.extend(["", "## Konuşmacı Dağılımı"])
    for speaker, percent in health["speaker_share_percent"].items():
        lines.append(f"- {speaker}: %{percent}")

    lines.extend(["", "## Etkileşim Ağı"])
    if network.get("edges"):
        for edge in network["edges"]:
            lines.append(
                f"- {edge['source']} -> {edge['target']}: "
                f"{edge['turn_transitions']} geçiş, "
                f"{edge['fast_transitions']} hızlı geçiş"
            )
        lines.extend(["", "```mermaid", network.get("mermaid", ""), "```"])
    else:
        lines.append("- Bulunamadı.")

    lines.extend(["", "## Döküm"])
    for segment in report["transcript"]:
        lines.append(
            f"- [{format_time(segment['start'])}-{format_time(segment['end'])}] "
            f"{segment['speaker']} | {segment['sentiment']}: {segment['text']}"
        )

    return "\n".join(lines) + "\n"


def _bullet_lines(items, key):
    if not items:
        return ["- Bulunamadı."]
    return [f"- [{item['time']}] {item['speaker']}: {item[key]}" for item in items]


def _looks_like_action(lower_text):
    action_cues = (
        "yapacak", "hazırlayacak", "gönderecek", "tamamlayacak", "paylaşacak",
        "kontrol edecek", "gerekiyor", "lazım", "deadline", "teslim",
        "takip edelim", "aksiyon", "sorumlu", "bitirmemiz", "hazırlamamız",
        "sağlanacak", "talep oluştur", "talebinizi oluştur", "şikayet talebi",
        "müdahale talep", "talep edilmektedir",
    )
    return any(cue in lower_text for cue in action_cues)


def render_interaction_mermaid(edges):
    if not edges:
        return "graph LR"

    lines = ["graph LR"]
    for edge in edges:
        label = edge["turn_transitions"]
        if edge["fast_transitions"]:
            label = f"{label} geçiş / {edge['fast_transitions']} hızlı"
        lines.append(f"    {edge['source']} -->|{label}| {edge['target']}")
    return "\n".join(lines)


def _topic_title(keywords):
    if not keywords:
        return "Genel Görüşme"
    if len(keywords) == 1:
        return keywords[0].title()
    return f"{keywords[0].title()} / {keywords[1].title()}"


def _semantic_topic_title(keywords, text):
    lower_text = text.lower()
    if any(word in lower_text for word in ("adres", "mahalle", "konut", "yolu", "mevki")):
        return "Adres ve Konum Bilgisi"
    if any(word in lower_text for word in ("müdahale", "talep", "oluşturdum", "oluşturuyorum")):
        return "Talep ve Müdahale Süreci"
    if any(word in lower_text for word in ("yapacak", "hazırlayacak", "gönderecek", "gerekiyor")):
        return "Aksiyon Maddeleri"
    if any(word in lower_text for word in ("karar", "onay", "netleştirdik")):
        return "Kararlar"
    if any(word in lower_text for word in ("şikayet", "koku", "arıtma", "rahatsız")):
        return "Şikayet ve Problem Tanımı"
    return _topic_title(keywords)


def _cosine(left, right):
    numerator = float((left * right).sum())
    denominator = float((left.norm() * right.norm()).clamp(min=1e-9))
    return numerator / denominator


def _estimate_priority(text):
    lower_text = text.lower()
    high_cues = ("acil", "hemen", "bugün", "kritik", "şikayet", "aşırı", "kötü")
    medium_cues = ("yarın", "haftaya", "teslim", "deadline", "müdahale", "talep")

    if any(cue in lower_text for cue in high_cues):
        return "high"
    if any(cue in lower_text for cue in medium_cues):
        return "medium"
    return "normal"


def _extract_due_hint(lower_text):
    for pattern in DATE_PATTERNS:
        match = re.search(pattern, lower_text, flags=re.IGNORECASE)
        if match:
            return match.group(0)
    return None


def _clean_task(task):
    task = re.sub(r"\s+", " ", task).strip(" -:;,.")
    normalized = _normalize_task(task)
    if normalized:
        return normalized
    return task[:1].upper() + task[1:] if task else task


def _normalize_task(task):
    lower_task = task.lower()
    if "şikayet talebinizi oluşturdum" in lower_task or "şikayet talebi" in lower_task:
        return "Şikayet kaydı oluşturuldu."
    if "talebinizi oluşturuyorum" in lower_task or "talep oluştur" in lower_task:
        return "Talep kaydı oluşturulacak."
    if "müdahale sağlanacak" in lower_task:
        return "İlgili ekip müdahale sağlayacak."
    if "müdahale talep" in lower_task or "talep edilmektedir" in lower_task:
        return "Müdahale talebi ilgili ekibe iletilecek."
    return None
