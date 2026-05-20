from meeting_nlp import build_meeting_report


class RealtimeMeetingSession:
    """
    Real-time sürüme hazırlık sınıfı.

    Streaming STT ve diarization hazır olduğunda her canlı segment bu sınıfa
    eklenecek. Şimdilik aynı rapor motorunu incremental şekilde kullanır.
    """

    def __init__(self, meeting_id):
        self.meeting_id = meeting_id
        self.segments = []
        self.emitted_todo_ids = set()

    def add_segment(self, start, end, speaker, text, sentiment="N/A"):
        segment = {
            "start": round(start, 2),
            "end": round(end, 2),
            "speaker": speaker,
            "sentiment": sentiment,
            "text": text.strip(),
        }
        self.segments.append(segment)
        snapshot = self.build_live_snapshot()
        return {
            "type": "segment_added",
            "meeting_id": self.meeting_id,
            "segment": segment,
            "snapshot": snapshot,
            "events": self._build_new_events(snapshot),
        }

    def build_live_snapshot(self):
        return build_meeting_report(self.meeting_id, self.segments)

    def get_pending_todos(self):
        return self.build_live_snapshot()["todo_list"]

    def _build_new_events(self, snapshot):
        events = []
        for todo in snapshot["todo_list"]:
            stable_key = _todo_stable_key(todo)
            if stable_key in self.emitted_todo_ids:
                continue

            self.emitted_todo_ids.add(stable_key)
            events.append(
                {
                    "type": "todo_detected",
                    "meeting_id": self.meeting_id,
                    "todo": todo,
                }
            )

        return events


def _todo_stable_key(todo):
    return "|".join(
        [
            todo.get("created_at", ""),
            todo.get("owner", ""),
            todo.get("task", ""),
        ]
    )
