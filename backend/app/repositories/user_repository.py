from backend.app.db.state import connection_scope, initialize_database


def create_user_record(
    email: str,
    full_name: str,
    password_salt: str,
    password_hash: str,
    created_at: str,
) -> dict:
    initialize_database()
    with connection_scope() as connection:
        cursor = connection.execute(
            """
            INSERT INTO users (email, full_name, password_salt, password_hash, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (email, full_name, password_salt, password_hash, created_at),
        )
        connection.commit()
        return get_user_by_id(cursor.lastrowid)


def get_user_by_email(email: str) -> dict | None:
    initialize_database()
    with connection_scope() as connection:
        row = connection.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    return dict(row) if row else None


def get_user_by_id(user_id: int) -> dict | None:
    initialize_database()
    with connection_scope() as connection:
        row = connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return dict(row) if row else None
