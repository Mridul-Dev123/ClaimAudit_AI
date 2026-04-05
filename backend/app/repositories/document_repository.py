from backend.app.db.state import connection_scope, initialize_database


def create_policy_document_record(
    user_id: int,
    original_filename: str,
    stored_path: str,
    collection_name: str,
    uploaded_at: str,
) -> dict:
    initialize_database()
    with connection_scope() as connection:
        cursor = connection.execute(
            """
            INSERT INTO policy_documents (user_id, original_filename, stored_path, collection_name, uploaded_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, original_filename, stored_path, collection_name, uploaded_at),
        )
        connection.commit()
        return {
            "document_id": cursor.lastrowid,
            "original_filename": original_filename,
            "stored_path": stored_path,
            "collection_name": collection_name,
            "uploaded_at": uploaded_at,
        }


def list_policy_documents_for_user(user_id: int) -> list[dict]:
    initialize_database()
    with connection_scope() as connection:
        rows = connection.execute(
            """
            SELECT id, original_filename, stored_path, uploaded_at
            FROM policy_documents
            WHERE user_id = ?
            ORDER BY id DESC
            """,
            (user_id,),
        ).fetchall()
    return [
        {
            "document_id": row["id"],
            "original_filename": row["original_filename"],
            "stored_path": row["stored_path"],
            "uploaded_at": row["uploaded_at"],
        }
        for row in rows
    ]


def create_bill_upload_record(
    user_id: int,
    original_filename: str,
    stored_path: str,
    uploaded_at: str,
) -> int:
    initialize_database()
    with connection_scope() as connection:
        cursor = connection.execute(
            """
            INSERT INTO bill_uploads (user_id, original_filename, stored_path, uploaded_at)
            VALUES (?, ?, ?, ?)
            """,
            (user_id, original_filename, stored_path, uploaded_at),
        )
        connection.commit()
        return int(cursor.lastrowid)


def replace_policy_clause_records(document_id: int, user_id: int, clauses: list[dict]) -> None:
    initialize_database()
    with connection_scope() as connection:
        connection.execute(
            "DELETE FROM policy_clauses WHERE document_id = ? OR (user_id = ? AND document_id = ?)",
            (document_id, user_id, document_id),
        )
        if clauses:
            connection.executemany(
                """
                INSERT OR REPLACE INTO policy_clauses (
                    document_id,
                    user_id,
                    rule_id,
                    source_file,
                    section_header,
                    page_number,
                    paragraph_number,
                    chunk_index,
                    chunk_type,
                    rule_type,
                    clause_text,
                    limit_value,
                    benefit_name,
                    coverage_scope,
                    waiting_period,
                    keyword_blob,
                    vector_id,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        document_id,
                        user_id,
                        clause["rule_id"],
                        clause["source_file"],
                        clause["section_header"],
                        clause["page_number"],
                        clause["paragraph_number"],
                        clause["chunk_index"],
                        clause["chunk_type"],
                        clause["rule_type"],
                        clause["clause_text"],
                        clause["limit_value"],
                        clause["benefit_name"],
                        clause["coverage_scope"],
                        clause["waiting_period"],
                        clause["keyword_blob"],
                        clause["vector_id"],
                        clause["created_at"],
                    )
                    for clause in clauses
                ],
            )
        connection.commit()


def list_policy_clause_records_for_user(user_id: int) -> list[dict]:
    initialize_database()
    with connection_scope() as connection:
        rows = connection.execute(
            """
            SELECT
                document_id,
                user_id,
                rule_id,
                source_file,
                section_header,
                page_number,
                paragraph_number,
                chunk_index,
                chunk_type,
                rule_type,
                clause_text,
                limit_value,
                benefit_name,
                coverage_scope,
                waiting_period,
                keyword_blob,
                vector_id
            FROM policy_clauses
            WHERE user_id = ?
            ORDER BY page_number ASC, paragraph_number ASC, chunk_index ASC
            """,
            (user_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def list_policy_clause_vector_ids_for_document(document_id: int, user_id: int) -> list[str]:
    initialize_database()
    with connection_scope() as connection:
        rows = connection.execute(
            """
            SELECT vector_id
            FROM policy_clauses
            WHERE document_id = ? AND user_id = ? AND vector_id != ''
            ORDER BY id ASC
            """,
            (document_id, user_id),
        ).fetchall()
    return [str(row["vector_id"]) for row in rows]


def create_question_log_record(user_id: int, question: str, answer: str, created_at: str) -> None:
    initialize_database()
    with connection_scope() as connection:
        connection.execute(
            """
            INSERT INTO question_logs (user_id, question, answer, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (user_id, question, answer, created_at),
        )
        connection.commit()


def get_policy_document_record(document_id: int, user_id: int) -> dict | None:
    initialize_database()
    with connection_scope() as connection:
        row = connection.execute(
            """
            SELECT id, user_id, original_filename, stored_path, collection_name, uploaded_at
            FROM policy_documents
            WHERE id = ? AND user_id = ?
            """,
            (document_id, user_id),
        ).fetchone()
    return dict(row) if row else None


def delete_policy_document_record(document_id: int, user_id: int) -> bool:
    initialize_database()
    with connection_scope() as connection:
        # Delete associated clauses first
        connection.execute(
            "DELETE FROM policy_clauses WHERE document_id = ? AND user_id = ?",
            (document_id, user_id),
        )
        # Delete the document record
        cursor = connection.execute(
            "DELETE FROM policy_documents WHERE id = ? AND user_id = ?",
            (document_id, user_id),
        )
        connection.commit()
        return cursor.rowcount > 0
