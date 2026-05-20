import json
import sqlite3
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "meeting_analyst.db"


def init_db(db_path=DEFAULT_DB_PATH):
    path = Path(db_path)
    path.parent.mkdir(exist_ok=True)

    with sqlite3.connect(path) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS meetings (
                meeting_id TEXT PRIMARY KEY,
                audio_path TEXT NOT NULL,
                health_score INTEGER,
                speaker_count INTEGER,
                model_summary TEXT,
                model_summary_status TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                raw_json TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS segments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                meeting_id TEXT NOT NULL,
                segment_index INTEGER NOT NULL,
                start REAL NOT NULL,
                end REAL NOT NULL,
                speaker TEXT NOT NULL,
                sentiment TEXT,
                text TEXT NOT NULL,
                FOREIGN KEY(meeting_id) REFERENCES meetings(meeting_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS todos (
                id TEXT NOT NULL,
                meeting_id TEXT NOT NULL,
                status TEXT NOT NULL,
                priority TEXT NOT NULL,
                owner TEXT NOT NULL,
                task TEXT NOT NULL,
                due_hint TEXT,
                created_at TEXT,
                source TEXT,
                PRIMARY KEY (meeting_id, id),
                FOREIGN KEY(meeting_id) REFERENCES meetings(meeting_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS topics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                meeting_id TEXT NOT NULL,
                start TEXT NOT NULL,
                end TEXT NOT NULL,
                title TEXT NOT NULL,
                keywords TEXT,
                FOREIGN KEY(meeting_id) REFERENCES meetings(meeting_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS speaker_aliases (
                meeting_id TEXT NOT NULL,
                speaker_label TEXT NOT NULL,
                display_name TEXT NOT NULL,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (meeting_id, speaker_label),
                FOREIGN KEY(meeting_id) REFERENCES meetings(meeting_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS speaker_identities (
                identity_id INTEGER PRIMARY KEY AUTOINCREMENT,
                display_name TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS speaker_embeddings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                identity_id INTEGER,
                meeting_id TEXT NOT NULL,
                speaker_label TEXT NOT NULL,
                model_name TEXT NOT NULL,
                embedding_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(identity_id) REFERENCES speaker_identities(identity_id) ON DELETE SET NULL,
                FOREIGN KEY(meeting_id) REFERENCES meetings(meeting_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS speaker_identity_suggestions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                meeting_id TEXT NOT NULL,
                speaker_label TEXT NOT NULL,
                suggested_identity_id INTEGER,
                suggested_name TEXT,
                score REAL NOT NULL,
                status TEXT DEFAULT 'pending',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(meeting_id) REFERENCES meetings(meeting_id) ON DELETE CASCADE,
                FOREIGN KEY(suggested_identity_id) REFERENCES speaker_identities(identity_id) ON DELETE SET NULL
            );
            """
        )


def save_report_to_db(report, db_path=DEFAULT_DB_PATH):
    init_db(db_path)
    meeting_id = _meeting_id(report)
    health = report.get("meeting_health", {})

    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("DELETE FROM segments WHERE meeting_id = ?", (meeting_id,))
        conn.execute("DELETE FROM todos WHERE meeting_id = ?", (meeting_id,))
        conn.execute("DELETE FROM topics WHERE meeting_id = ?", (meeting_id,))
        conn.execute(
            """
            INSERT INTO meetings (
                meeting_id, audio_path, health_score, speaker_count,
                model_summary, model_summary_status, raw_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(meeting_id)
            DO UPDATE SET
                audio_path = excluded.audio_path,
                health_score = excluded.health_score,
                speaker_count = excluded.speaker_count,
                model_summary = excluded.model_summary,
                model_summary_status = excluded.model_summary_status,
                raw_json = excluded.raw_json
            """,
            (
                meeting_id,
                report.get("audio_path", ""),
                health.get("health_score"),
                health.get("speaker_count"),
                report.get("model_summary"),
                report.get("model_summary_status"),
                json.dumps(report, ensure_ascii=False),
            ),
        )

        for index, segment in enumerate(report.get("transcript", [])):
            conn.execute(
                """
                INSERT INTO segments (
                    meeting_id, segment_index, start, end, speaker, sentiment, text
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    meeting_id,
                    index,
                    segment["start"],
                    segment["end"],
                    segment["speaker"],
                    segment.get("sentiment"),
                    segment["text"],
                ),
            )

        for todo in report.get("todo_list", []):
            conn.execute(
                """
                INSERT INTO todos (
                    id, meeting_id, status, priority, owner, task,
                    due_hint, created_at, source
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    todo["id"],
                    meeting_id,
                    todo["status"],
                    todo["priority"],
                    todo["owner"],
                    todo["task"],
                    todo.get("due_hint"),
                    todo.get("created_at"),
                    todo.get("source"),
                ),
            )

        for topic in report.get("topic_timeline", []):
            conn.execute(
                """
                INSERT INTO topics (meeting_id, start, end, title, keywords)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    meeting_id,
                    topic["start"],
                    topic["end"],
                    topic["title"],
                    json.dumps(topic.get("keywords", []), ensure_ascii=False),
                ),
            )

    return meeting_id


def list_meetings(db_path=DEFAULT_DB_PATH):
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT
                m.meeting_id,
                m.audio_path,
                m.health_score,
                m.speaker_count,
                m.model_summary_status,
                COUNT(DISTINCT t.id) AS todo_count,
                COUNT(DISTINCT tp.id) AS topic_count
            FROM meetings m
            LEFT JOIN todos t ON t.meeting_id = m.meeting_id
            LEFT JOIN topics tp ON tp.meeting_id = m.meeting_id
            GROUP BY m.meeting_id
            ORDER BY m.created_at DESC
            """
        ).fetchall()
        return [dict(row) for row in rows]


def get_report_from_db(meeting_id, db_path=DEFAULT_DB_PATH):
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT raw_json FROM meetings WHERE meeting_id = ?",
            (meeting_id,),
        ).fetchone()

    if not row:
        return None
    report = json.loads(row[0])
    aliases = get_speaker_aliases(meeting_id, db_path)
    if aliases:
        report["speaker_aliases"] = aliases
    suggestions = list_identity_suggestions(meeting_id, db_path=db_path)
    if suggestions:
        report["speaker_identity_suggestions"] = suggestions
    return report


def update_todo_status(meeting_id, todo_id, status, db_path=DEFAULT_DB_PATH):
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        cursor = conn.execute(
            """
            UPDATE todos
            SET status = ?
            WHERE meeting_id = ? AND id = ?
            """,
            (status, meeting_id, todo_id),
        )
        return cursor.rowcount > 0


def set_speaker_alias(meeting_id, speaker_label, display_name, db_path=DEFAULT_DB_PATH):
    init_db(db_path)
    display_name = display_name.strip()
    if not display_name:
        return False

    with sqlite3.connect(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO speaker_aliases (meeting_id, speaker_label, display_name, updated_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(meeting_id, speaker_label)
            DO UPDATE SET display_name = excluded.display_name, updated_at = CURRENT_TIMESTAMP
            """,
            (meeting_id, speaker_label, display_name),
        )
        if not display_name.upper().startswith("SPEAKER_"):
            identity_id = _get_or_create_identity_with_conn(conn, display_name)
            conn.execute(
                """
                UPDATE speaker_embeddings
                SET identity_id = ?
                WHERE meeting_id = ? AND speaker_label = ?
                """,
                (identity_id, meeting_id, speaker_label),
            )
        return cursor.rowcount > 0


def get_speaker_aliases(meeting_id, db_path=DEFAULT_DB_PATH):
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT speaker_label, display_name
            FROM speaker_aliases
            WHERE meeting_id = ?
            ORDER BY speaker_label
            """,
            (meeting_id,),
        ).fetchall()

    return {speaker_label: display_name for speaker_label, display_name in rows}


def get_or_create_identity(display_name, db_path=DEFAULT_DB_PATH):
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        return _get_or_create_identity_with_conn(conn, display_name)


def save_speaker_embedding(
    meeting_id,
    speaker_label,
    model_name,
    embedding,
    identity_id=None,
    db_path=DEFAULT_DB_PATH,
):
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO speaker_embeddings (
                identity_id, meeting_id, speaker_label, model_name, embedding_json
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                identity_id,
                meeting_id,
                speaker_label,
                model_name,
                json.dumps(embedding),
            ),
        )


def list_named_speaker_embeddings(model_name, db_path=DEFAULT_DB_PATH):
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT
                e.identity_id,
                i.display_name,
                e.meeting_id,
                e.speaker_label,
                e.embedding_json
            FROM speaker_embeddings e
            JOIN speaker_identities i ON i.identity_id = e.identity_id
            WHERE e.model_name = ?
            """,
            (model_name,),
        ).fetchall()

    return [
        {
            "identity_id": row["identity_id"],
            "display_name": row["display_name"],
            "meeting_id": row["meeting_id"],
            "speaker_label": row["speaker_label"],
            "embedding": json.loads(row["embedding_json"]),
        }
        for row in rows
    ]


def save_identity_suggestion(
    meeting_id,
    speaker_label,
    suggested_identity_id,
    suggested_name,
    score,
    db_path=DEFAULT_DB_PATH,
):
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO speaker_identity_suggestions (
                meeting_id, speaker_label, suggested_identity_id, suggested_name, score
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                meeting_id,
                speaker_label,
                suggested_identity_id,
                suggested_name,
                score,
            ),
        )
        return cursor.lastrowid


def clear_identity_suggestions(meeting_id, speaker_label=None, db_path=DEFAULT_DB_PATH):
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        if speaker_label:
            conn.execute(
                """
                DELETE FROM speaker_identity_suggestions
                WHERE meeting_id = ? AND speaker_label = ? AND status = 'pending'
                """,
                (meeting_id, speaker_label),
            )
        else:
            conn.execute(
                """
                DELETE FROM speaker_identity_suggestions
                WHERE meeting_id = ? AND status = 'pending'
                """,
                (meeting_id,),
            )


def list_identity_suggestions(meeting_id, db_path=DEFAULT_DB_PATH):
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT
                id,
                meeting_id,
                speaker_label,
                suggested_identity_id,
                suggested_name,
                score,
                status,
                created_at
            FROM speaker_identity_suggestions
            WHERE meeting_id = ?
            ORDER BY status = 'pending' DESC, score DESC, created_at DESC
            """,
            (meeting_id,),
        ).fetchall()

    return [dict(row) for row in rows]


def accept_identity_suggestion(meeting_id, suggestion_id, db_path=DEFAULT_DB_PATH):
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            """
            SELECT id, speaker_label, suggested_identity_id, suggested_name, score
            FROM speaker_identity_suggestions
            WHERE id = ? AND meeting_id = ?
            """,
            (suggestion_id, meeting_id),
        ).fetchone()
        if not row:
            return None

        speaker_label = row["speaker_label"]
        identity_id = row["suggested_identity_id"]
        display_name = row["suggested_name"]

        conn.execute(
            """
            UPDATE speaker_identity_suggestions
            SET status = CASE WHEN id = ? THEN 'accepted' ELSE 'rejected' END
            WHERE meeting_id = ? AND speaker_label = ? AND status = 'pending'
            """,
            (suggestion_id, meeting_id, speaker_label),
        )
        conn.execute(
            """
            INSERT INTO speaker_aliases (meeting_id, speaker_label, display_name, updated_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(meeting_id, speaker_label)
            DO UPDATE SET display_name = excluded.display_name, updated_at = CURRENT_TIMESTAMP
            """,
            (meeting_id, speaker_label, display_name),
        )
        conn.execute(
            """
            UPDATE speaker_embeddings
            SET identity_id = ?
            WHERE meeting_id = ? AND speaker_label = ?
            """,
            (identity_id, meeting_id, speaker_label),
        )
        return {
            "suggestion_id": row["id"],
            "speaker_label": speaker_label,
            "identity_id": identity_id,
            "display_name": display_name,
            "score": row["score"],
        }


def _meeting_id(report):
    return Path(report.get("audio_path", "unknown")).stem


def _get_or_create_identity_with_conn(conn, display_name):
    row = conn.execute(
        "SELECT identity_id FROM speaker_identities WHERE display_name = ?",
        (display_name,),
    ).fetchone()
    if row:
        return row[0]

    cursor = conn.execute(
        "INSERT INTO speaker_identities (display_name) VALUES (?)",
        (display_name,),
    )
    return cursor.lastrowid
