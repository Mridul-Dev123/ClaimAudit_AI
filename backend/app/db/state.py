from contextlib import contextmanager
import sqlite3

from backend.app.core.config import settings


TABLE_DELETES = (
    "DELETE FROM question_logs",
    "DELETE FROM bill_uploads",
    "DELETE FROM policy_clauses",
    "DELETE FROM policy_documents",
    "DELETE FROM sessions",
    "DELETE FROM users",
)


def get_connection() -> sqlite3.Connection:
    settings.backend_dir.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(settings.app_state_db)
    connection.row_factory = sqlite3.Row
    return connection


@contextmanager
def connection_scope():
    connection = get_connection()
    try:
        yield connection
    finally:
        connection.close()


def initialize_database() -> None:
    with connection_scope() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL DEFAULT '',
                password_salt TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS policy_documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                original_filename TEXT NOT NULL,
                stored_path TEXT NOT NULL,
                collection_name TEXT NOT NULL,
                uploaded_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS bill_uploads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                original_filename TEXT NOT NULL,
                stored_path TEXT NOT NULL,
                uploaded_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS policy_clauses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                rule_id TEXT NOT NULL,
                source_file TEXT NOT NULL,
                section_header TEXT NOT NULL,
                page_number INTEGER NOT NULL DEFAULT 0,
                paragraph_number INTEGER NOT NULL DEFAULT 0,
                chunk_index INTEGER NOT NULL DEFAULT 0,
                chunk_type TEXT NOT NULL DEFAULT 'CLAUSE',
                rule_type TEXT NOT NULL DEFAULT 'UNKNOWN',
                clause_text TEXT NOT NULL,
                limit_value REAL,
                benefit_name TEXT NOT NULL DEFAULT '',
                coverage_scope TEXT NOT NULL DEFAULT '',
                waiting_period TEXT NOT NULL DEFAULT '',
                keyword_blob TEXT NOT NULL DEFAULT '',
                vector_id TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY(document_id) REFERENCES policy_documents(id),
                FOREIGN KEY(user_id) REFERENCES users(id),
                UNIQUE(user_id, rule_id)
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS question_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                question TEXT NOT NULL,
                answer TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """
        )
        connection.commit()


def reset_database() -> None:
    initialize_database()
    with connection_scope() as connection:
        for statement in TABLE_DELETES:
            connection.execute(statement)
        connection.commit()
