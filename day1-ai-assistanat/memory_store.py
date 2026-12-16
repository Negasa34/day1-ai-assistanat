"""SQLite conversation storage for OdaaCoding."""

import hashlib
import sqlite3
import uuid

from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Dict, Iterator, List, Optional

from config import DATABASE_PATH, PUBLIC_DEPLOYMENT

_database_scope: ContextVar[Optional[str]] = ContextVar(
    "odaacoding_database_scope",
    default=None,
)


def set_database_scope(scope: Optional[str]) -> None:
    """Set the current Streamlit session's isolated database scope."""

    _database_scope.set(scope)


@contextmanager
def _connect() -> Iterator[sqlite3.Connection]:
    """Create a database connection."""

    scope = _database_scope.get()
    if scope:
        scope_hash = hashlib.sha256(scope.encode("utf-8")).hexdigest()
        database_path = DATABASE_PATH.with_name(
            f"{DATABASE_PATH.stem}-{scope_hash}{DATABASE_PATH.suffix}"
        )
    elif PUBLIC_DEPLOYMENT:
        raise RuntimeError(
            "A session-specific database scope is required in public mode."
        )
    else:
        database_path = DATABASE_PATH

    database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(
        database_path,
        timeout=20,
    )

    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        with connection:
            yield connection
    finally:
        connection.close()


def initialize_database() -> None:
    """Create database tables if they do not exist."""

    with _connect() as connection:

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL,

                FOREIGN KEY (conversation_id)
                REFERENCES conversations(id)
                ON DELETE CASCADE
            )
            """
        )

        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS
            idx_messages_conversation
            ON messages(conversation_id)
            """
        )


def _now() -> str:
    """Return a UTC timestamp."""

    return datetime.now(
        timezone.utc
    ).isoformat()


def create_conversation(
    title: str = "New Chat",
) -> str:
    """Create a conversation and return its ID."""

    conversation_id = uuid.uuid4().hex
    timestamp = _now()

    with _connect() as connection:

        connection.execute(
            """
            INSERT INTO conversations (
                id,
                title,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                conversation_id,
                title,
                timestamp,
                timestamp,
            ),
        )

    return conversation_id


def save_message(
    conversation_id: str,
    role: str,
    content: str,
) -> None:
    """Save one chat message."""

    if role not in ("user", "assistant", "system"):
        raise ValueError("Invalid message role.")

    if not content.strip():
        return

    timestamp = _now()

    with _connect() as connection:

        exists = connection.execute(
            """
            SELECT id
            FROM conversations
            WHERE id = ?
            """,
            (conversation_id,),
        ).fetchone()

        if exists is None:
            raise ValueError(
                "Conversation does not exist."
            )

        connection.execute(
            """
            INSERT INTO messages (
                conversation_id,
                role,
                content,
                created_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                conversation_id,
                role,
                content,
                timestamp,
            ),
        )

        connection.execute(
            """
            UPDATE conversations
            SET updated_at = ?
            WHERE id = ?
            """,
            (
                timestamp,
                conversation_id,
            ),
        )


def save_messages(
    conversation_id: str,
    messages: List[Dict[str, str]],
) -> None:
    """Save a complete conversation message list."""

    for message in messages:

        role = message.get("role")
        content = message.get("content", "")

        if role in ("user", "assistant") and content.strip():
            save_message(
                conversation_id,
                role,
                content,
            )


def update_conversation_title(
    conversation_id: str,
    title: str,
) -> None:
    """Update conversation title."""

    clean_title = title.strip()[:100] or "New Chat"

    with _connect() as connection:

        connection.execute(
            """
            UPDATE conversations
            SET title = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                clean_title,
                _now(),
                conversation_id,
            ),
        )


def get_conversation(
    conversation_id: str,
) -> Optional[Dict]:
    """Load a conversation and its messages."""

    with _connect() as connection:

        conversation = connection.execute(
            """
            SELECT *
            FROM conversations
            WHERE id = ?
            """,
            (conversation_id,),
        ).fetchone()

        if conversation is None:
            return None

        rows = connection.execute(
            """
            SELECT role, content, created_at
            FROM messages
            WHERE conversation_id = ?
            ORDER BY id ASC
            """,
            (conversation_id,),
        ).fetchall()

    return {
        "id": conversation["id"],
        "title": conversation["title"],
        "created_at": conversation["created_at"],
        "updated_at": conversation["updated_at"],
        "messages": [
            {
                "role": row["role"],
                "content": row["content"],
                "created_at": row["created_at"],
            }
            for row in rows
        ],
    }


def list_conversations(
    limit: int = 100,
) -> List[Dict]:
    """Return recent conversations."""

    with _connect() as connection:

        rows = connection.execute(
            """
            SELECT
                c.id,
                c.title,
                c.created_at,
                c.updated_at,
                COUNT(m.id) AS message_count

            FROM conversations c

            LEFT JOIN messages m
            ON c.id = m.conversation_id

            GROUP BY c.id

            ORDER BY c.updated_at DESC

            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    return [
        {
            "id": row["id"],
            "title": row["title"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "message_count": row["message_count"],
        }
        for row in rows
    ]


def delete_conversation(
    conversation_id: str,
) -> None:
    """Delete a conversation and its messages."""

    with _connect() as connection:

        connection.execute(
            """
            DELETE FROM conversations
            WHERE id = ?
            """,
            (conversation_id,),
        )


def delete_all_conversations() -> None:
    """Delete all saved conversations."""

    with _connect() as connection:

        connection.execute(
            "DELETE FROM conversations"
        )