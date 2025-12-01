import sqlite3
from datetime import datetime
from typing import Optional
from contextlib import contextmanager
from config import config


class Database:
    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or config.database.db_path
        self._init_db()

    @contextmanager
    def _get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_db(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS copied_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_channel_id INTEGER NOT NULL,
                    source_message_id INTEGER NOT NULL,
                    target_channel_id INTEGER NOT NULL,
                    target_message_id INTEGER,
                    message_type TEXT,
                    copied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    status TEXT DEFAULT 'success',
                    error_message TEXT,
                    UNIQUE(source_channel_id, source_message_id, target_channel_id)
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS copy_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_channel TEXT NOT NULL,
                    target_channel TEXT NOT NULL,
                    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    finished_at TIMESTAMP,
                    total_messages INTEGER DEFAULT 0,
                    copied_count INTEGER DEFAULT 0,
                    failed_count INTEGER DEFAULT 0,
                    status TEXT DEFAULT 'running'
                )
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_source_msg
                ON copied_messages(source_channel_id, source_message_id)
            """)
    
    def is_message_copied(self, source_channel_id: int, source_message_id: int,
                          target_channel_id: int = None) -> bool:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if target_channel_id:
                cursor.execute("""
                    SELECT 1 FROM copied_messages
                    WHERE source_channel_id = ? AND source_message_id = ?
                    AND target_channel_id = ? AND status = 'success'
                """, (source_channel_id, source_message_id, target_channel_id))
            else:
                cursor.execute("""
                    SELECT 1 FROM copied_messages
                    WHERE source_channel_id = ? AND source_message_id = ? AND status = 'success'
                """, (source_channel_id, source_message_id))
            return cursor.fetchone() is not None

    def mark_as_copied(self, source_channel_id: int, source_message_id: int,
                       target_channel_id: int, target_message_id: int = None,
                       message_type: str = "text"):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO copied_messages
                (source_channel_id, source_message_id, target_channel_id,
                 target_message_id, message_type, status)
                VALUES (?, ?, ?, ?, ?, 'success')
            """, (source_channel_id, source_message_id, target_channel_id,
                  target_message_id, message_type))

    def get_copied_count(self, source_channel_id: int, target_channel_id: int) -> int:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT COUNT(*) FROM copied_messages
                WHERE source_channel_id = ? AND target_channel_id = ? AND status = 'success'
            """, (source_channel_id, target_channel_id))
            return cursor.fetchone()[0]

