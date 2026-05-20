from meeting_nlp import format_time


def print_segments(segments):
    for segment in segments:
        print(
            f"[{format_time(segment['start'])}] "
            f"{segment['speaker']} | {segment['sentiment']}: {segment['text']}"
        )


def print_report_summary(report):
    _print_speaker_sentiments(report)
    _print_executive_summary(report)
    _print_model_summary(report)
    _print_action_items(report)
    _print_todos(report)
    _print_topics(report)
    _print_health(report)
    _print_interaction_network(report)


def _print_executive_summary(report):
    print("\nYÖNETİCİ ÖZETİ")
    for item in report["executive_summary"]:
        print(f"- [{item['time']}] {item['speaker']}: {item['text']}")


def _print_speaker_sentiments(report):
    print("\nKONUŞMACI DUYGULARI")
    if not report.get("speaker_sentiments"):
        print("- Bulunamadı.")
        return

    for speaker, sentiment in report["speaker_sentiments"].items():
        print(f"- {speaker}: {sentiment}")


def _print_model_summary(report):
    if not report.get("model_summary"):
        return

    print("\nMODEL ÖZETİ")
    print(report["model_summary"])


def _print_action_items(report):
    print("\nAKSİYON MADDELERİ")
    if not report["action_items"]:
        print("- Bulunamadı.")
        return

    for item in report["action_items"]:
        due = f" | zaman ipucu: {item['due_hint']}" if item["due_hint"] else ""
        print(f"- [{item['time']}] {item['owner']}: {item['task']}{due}")


def _print_todos(report):
    print("\nTO-DO LIST")
    if not report["todo_list"]:
        print("- Bulunamadı.")
        return

    for todo in report["todo_list"]:
        due = f" | due: {todo['due_hint']}" if todo["due_hint"] else ""
        print(
            f"- [{todo['status']}] {todo['id']} | {todo['priority']} | "
            f"{todo['owner']}: {todo['task']}{due}"
        )


def _print_topics(report):
    print("\nKONU ZAMAN ÇİZELGESİ")
    if not report["topic_timeline"]:
        print("- Bulunamadı.")
        return

    for topic in report["topic_timeline"]:
        print(f"- [{topic['start']}-{topic['end']}] {topic['title']}")


def _print_health(report):
    print("\nTOPLANTI SAĞLIĞI")
    health = report["meeting_health"]
    print(f"- Sağlık skoru: {health['health_score']}/100")
    print(f"- Konuşmacı sayısı: {health['speaker_count']}")
    print(f"- Konuşmacı dağılımı: {health['speaker_share_percent']}")
    print(f"- Duygu dağılımı: {health['sentiment_counts']}")
    print(f"- Hızlı konuşmacı geçişleri: {health['fast_turn_changes']}")


def _print_interaction_network(report):
    print("\nETKİLEŞİM AĞI")
    network = report["interaction_network"]
    print(f"- Dominant konuşmacı: {network['dominant_speaker']}")
    if not network["edges"]:
        print("- Geçiş bulunamadı.")
        return

    for edge in network["edges"]:
        print(
            f"- {edge['source']} -> {edge['target']}: "
            f"{edge['turn_transitions']} geçiş, {edge['fast_transitions']} hızlı geçiş"
        )
