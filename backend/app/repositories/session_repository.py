from backend.app.db.state import connection_scope, initialize_database


def save_session_record(token_hash: str, user_id: int, created_at: str, expires_at: str) -> None:
    initialize_database()
    with connection_scope() as connection:
        connection.execute(
            """
            INSERT OR REPLACE INTO sessions (token_hash, user_id, created_at, expires_at)
            VALUES (?, ?, ?, ?)
            """,
            (token_hash, user_id, created_at, expires_at),
        )
        connection.commit()


def get_session_user(token_hash: str) -> dict | None:
    initialize_database()
    with connection_scope() as connection:
        row = connection.execute(
            """
            SELECT users.*, sessions.expires_at
            FROM sessions
            JOIN users ON users.id = sessions.user_id
            WHERE sessions.token_hash = ?
            """,
            (token_hash,),
        ).fetchone()
    return dict(row) if row else None


def delete_session(token_hash: str) -> None:
    initialize_database()
    with connection_scope() as connection:
        connection.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
        connection.commit()
