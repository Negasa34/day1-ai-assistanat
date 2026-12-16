import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import memory_store
from memory_store import (
    create_conversation,
    get_conversation,
    initialize_database,
    list_conversations,
    save_message,
    set_database_scope,
)


class MemoryStoreTests(unittest.TestCase):
    def tearDown(self):
        set_database_scope(None)

    def test_database_scopes_keep_public_sessions_isolated(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(
                memory_store,
                "DATABASE_PATH",
                Path(temp) / "odaacoding.db",
            ):
                set_database_scope("visitor-one")
                initialize_database()
                conversation_id = create_conversation()
                save_message(conversation_id, "user", "private prompt")

                set_database_scope("visitor-two")
                initialize_database()
                self.assertEqual(list_conversations(), [])

                set_database_scope("visitor-one")
                conversation = get_conversation(conversation_id)
                self.assertIsNotNone(conversation)
                self.assertEqual(
                    conversation["messages"][0]["content"],
                    "private prompt",
                )

    def test_public_database_requires_a_session_scope(self):
        with patch.object(memory_store, "PUBLIC_DEPLOYMENT", True):
            set_database_scope(None)
            with self.assertRaisesRegex(RuntimeError, "session-specific"):
                initialize_database()


if __name__ == "__main__":
    unittest.main()
