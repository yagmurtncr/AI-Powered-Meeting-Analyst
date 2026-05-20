from realtime_session import RealtimeMeetingSession


def main():
    session = RealtimeMeetingSession("live-demo")
    demo_segments = [
        (0.0, 3.0, "SPEAKER_00", "Bugün bütçe konusunu netleştirelim.", "Nötr"),
        (3.2, 7.0, "SPEAKER_01", "Ali yarın bütçe raporunu gönderecek.", "Pozitif"),
        (7.1, 11.0, "SPEAKER_02", "Teknik ekip haftaya entegrasyonu kontrol edecek.", "Nötr"),
    ]

    for segment in demo_segments:
        result = session.add_segment(*segment)
        print(f"SEGMENT: {result['segment']['speaker']} -> {result['segment']['text']}")
        for event in result["events"]:
            todo = event["todo"]
            print(
                "EVENT todo_detected: "
                f"{todo['id']} | {todo['priority']} | {todo['owner']}: {todo['task']}"
            )

    snapshot = session.build_live_snapshot()
    print(f"Konuşmacı sayısı: {snapshot['meeting_health']['speaker_count']}")
    print(f"Toplam todo: {len(snapshot['todo_list'])}")


if __name__ == "__main__":
    main()
