import unittest
from types import SimpleNamespace
from unittest.mock import patch

from backend.app.models.bills import HospitalBill
from backend.app.services.adjudicator import adjudicate
from backend.app.services.engine import reconcile_claim
from backend.app.services.parser import build_global_context_document, verify_chunk_metadata
from backend.app.services.policy_query_service import answer_policy_question_for_user
from backend.app.services.retrieval import reciprocal_rank_fusion
from backend.app.services.user_store import (
    authenticate_user,
    create_session,
    create_user,
    get_user_for_token,
    reset_database,
)


class FakeVectorStore:
    def __init__(self, docs):
        self.docs = docs

    def similarity_search(self, query, k=5):
        return self.docs[:k]


class AdjudicatorTests(unittest.TestCase):
    def test_exclusion_rule_accepts_dict_input(self):
        result = adjudicate({"cost": 100, "quantity": 1}, {"type": "EXCLUSION"})
        self.assertEqual(result["decision"], "REJECTED")
        self.assertEqual(result["approved_amount"], 0.0)
        self.assertEqual(result["rejected_amount"], 100.0)

    def test_limit_rule_returns_partial_when_amount_exceeds_cap(self):
        result = adjudicate(
            SimpleNamespace(cost=100, quantity=2),
            {"type": "LIMIT", "limit_value": 150},
        )
        self.assertEqual(result["decision"], "PARTIAL")
        self.assertEqual(result["approved_amount"], 150.0)
        self.assertEqual(result["rejected_amount"], 50.0)


class EngineIntegrationTests(unittest.TestCase):
    @patch("backend.app.services.retrieval.list_policy_clause_records_for_user")
    @patch("backend.app.services.retrieval.get_vector_db")
    def test_reconcile_claim_uses_deterministic_limit_rule(self, mock_get_vector_db, mock_list_rows):
        docs = [
            SimpleNamespace(
                page_content="ICU room charges are covered up to INR 5000 per day under this plan.",
                metadata={
                    "rule_id": "POLICY-P12-PARA3",
                    "page_number": 12,
                    "paragraph_number": 3,
                    "rule_type": "LIMIT",
                    "limit_value": 5000,
                },
            )
        ]
        mock_get_vector_db.return_value = FakeVectorStore(docs)
        mock_list_rows.return_value = [
            {
                "document_id": 1,
                "user_id": 7,
                "rule_id": "POLICY-P12-PARA3",
                "source_file": "policy.pdf",
                "section_header": "Room Rent",
                "page_number": 12,
                "paragraph_number": 3,
                "chunk_index": 1,
                "chunk_type": "CLAUSE",
                "rule_type": "LIMIT",
                "clause_text": "ICU room charges are covered up to INR 5000 per day under this plan.",
                "limit_value": 5000,
                "benefit_name": "ICU Room Charges",
                "coverage_scope": "INPATIENT",
                "waiting_period": "",
                "keyword_blob": "icu room charges covered 5000 day",
                "vector_id": "7:POLICY-P12-PARA3",
            }
        ]

        bill = HospitalBill(
            patient_name="Jane Doe",
            hospital_name="City Hospital",
            bill_date="2026-04-03",
            items=[
                {
                    "service_description": "ICU room charges",
                    "service_code": "",
                    "cost": 7000,
                    "quantity": 1,
                }
            ],
            total_amount=7000,
        )

        results = reconcile_claim(bill, collection_name="user_7_policies", user_id=7)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].decision, "PARTIAL")
        self.assertEqual(results[0].approved_amount, 5000.0)
        self.assertEqual(results[0].rejected_amount, 2000.0)
        self.assertEqual(results[0].evidence.page, 12)
        self.assertEqual(results[0].evidence.paragraph, 3)
        self.assertFalse(results[0].requires_manual_review)

    @patch("backend.app.services.retrieval.list_policy_clause_records_for_user")
    @patch("backend.app.services.retrieval.get_vector_db")
    def test_reconcile_claim_flags_manual_review_when_no_policy_match(self, mock_get_vector_db, mock_list_rows):
        docs = [
            SimpleNamespace(
                page_content="Dental cosmetic procedures are excluded from coverage.",
                metadata={
                    "rule_id": "POLICY-P8-PARA2",
                    "page_number": 8,
                    "paragraph_number": 2,
                },
            )
        ]
        mock_get_vector_db.return_value = FakeVectorStore(docs)
        mock_list_rows.return_value = []

        bill = HospitalBill(
            patient_name="John Doe",
            hospital_name="City Hospital",
            bill_date="2026-04-03",
            items=[
                {
                    "service_description": "Knee replacement implant",
                    "service_code": "",
                    "cost": 12000,
                    "quantity": 1,
                }
            ],
            total_amount=12000,
        )

        results = reconcile_claim(bill, collection_name="user_8_policies", user_id=8)

        self.assertEqual(results[0].decision, "PENDING")
        self.assertTrue(results[0].requires_manual_review)


class UserStoreTests(unittest.TestCase):
    def setUp(self):
        reset_database()

    def test_register_login_and_session_lookup(self):
        user = create_user("person@example.com", "strongpass123", "Policy Holder")
        self.assertEqual(user["email"], "person@example.com")

        authenticated = authenticate_user("person@example.com", "strongpass123")
        self.assertIsNotNone(authenticated)
        self.assertEqual(authenticated["id"], user["id"])

        token = create_session(user["id"])
        current_user = get_user_for_token(token)
        self.assertIsNotNone(current_user)
        self.assertEqual(current_user["email"], "person@example.com")


class PolicyQuestionTests(unittest.TestCase):
    @patch("backend.app.services.retrieval.list_policy_clause_records_for_user")
    @patch("backend.app.services.retrieval.get_vector_db")
    def test_policy_question_uses_user_scoped_retrieval(self, mock_get_vector_db, mock_list_rows):
        docs = [
            SimpleNamespace(
                page_content="Knee replacement surgery is covered up to INR 150000 after the waiting period.",
                metadata={
                    "rule_id": "POLICY-P4-PARA2",
                    "page_number": 4,
                    "paragraph_number": 2,
                    "rule_type": "LIMIT",
                    "limit_value": 150000,
                },
            )
        ]
        mock_get_vector_db.return_value = FakeVectorStore(docs)
        mock_list_rows.return_value = [
            {
                "document_id": 2,
                "user_id": 12,
                "rule_id": "POLICY-P4-PARA2",
                "source_file": "policy.pdf",
                "section_header": "Orthopedic Surgery",
                "page_number": 4,
                "paragraph_number": 2,
                "chunk_index": 2,
                "chunk_type": "CLAUSE",
                "rule_type": "LIMIT",
                "clause_text": "Knee replacement surgery is covered up to INR 150000 after the waiting period.",
                "limit_value": 150000,
                "benefit_name": "Knee Replacement Surgery",
                "coverage_scope": "INPATIENT",
                "waiting_period": "24 months",
                "keyword_blob": "knee replacement surgery covered waiting period 150000",
                "vector_id": "12:POLICY-P4-PARA2",
            },
            {
                "document_id": 2,
                "user_id": 12,
                "rule_id": "POLICY-GLOBAL-CONTEXT",
                "source_file": "policy.pdf",
                "section_header": "Global Context Summary",
                "page_number": 0,
                "paragraph_number": 0,
                "chunk_index": 99,
                "chunk_type": "GLOBAL_CONTEXT",
                "rule_type": "GLOBAL_CONTEXT",
                "clause_text": "General exclusions and overriding policy conditions. [Page 48] General Exclusions: Cosmetic and non-medically necessary procedures are not covered.",
                "limit_value": None,
                "benefit_name": "General Exclusions and Conditions",
                "coverage_scope": "",
                "waiting_period": "",
                "keyword_blob": "general exclusions cosmetic procedures",
                "vector_id": "12:POLICY-GLOBAL-CONTEXT",
            },
        ]

        response = answer_policy_question_for_user(12, "Is knee replacement surgery covered?")

        self.assertIn("150000", response["answer"])
        self.assertIn("global exclusions", response["answer"].lower())
        self.assertEqual(len(response["citations"]), 1)
        self.assertEqual(response["citations"][0].page, 4)
        self.assertTrue(response["requires_manual_review"])
        mock_get_vector_db.assert_called_once_with(collection_name="user_12_policies")


class RetrievalUtilityTests(unittest.TestCase):
    def test_reciprocal_rank_fusion_merges_duplicate_rule_ids(self):
        doc_a_structured = SimpleNamespace(page_content="a", metadata={"rule_id": "RULE-1"})
        doc_a_vector = SimpleNamespace(page_content="a2", metadata={"rule_id": "RULE-1"})
        doc_b_vector = SimpleNamespace(page_content="b", metadata={"rule_id": "RULE-2"})

        fused = reciprocal_rank_fusion([[doc_a_structured], [doc_a_vector, doc_b_vector]])

        self.assertEqual(len(fused), 2)
        self.assertEqual(fused[0].metadata["rule_id"], "RULE-1")
        self.assertIn("rrf_score", fused[0].metadata)

    def test_verify_chunk_metadata_drops_invalid_limit(self):
        metadata = verify_chunk_metadata(
            {
                "rule_id": "RULE-1",
                "section_header": "Coverage",
                "rule_type": "LIMIT",
                "limit_value": "",
                "chunk_type": "CLAUSE",
            },
            "Room rent is covered subject to policy terms.",
        )

        self.assertEqual(metadata["rule_type"], "UNKNOWN")
        self.assertIsNone(metadata["limit_value"])

    def test_build_global_context_document_creates_summary_chunk(self):
        docs = [
            SimpleNamespace(
                page_content="Cosmetic and non-medically necessary procedures are not covered.",
                metadata={
                    "rule_id": "RULE-EX-1",
                    "section_header": "General Exclusions",
                    "rule_type": "EXCLUSION",
                    "page_number": 48,
                    "paragraph_number": 1,
                    "chunk_index": 1,
                },
            )
        ]

        global_doc = build_global_context_document(docs, "sample_policy.pdf")

        self.assertIsNotNone(global_doc)
        self.assertEqual(global_doc.metadata["chunk_type"], "GLOBAL_CONTEXT")
        self.assertIn("General exclusions", global_doc.page_content)


class AppStructureTests(unittest.TestCase):
    def test_app_factory_registers_modular_routes(self):
        try:
            from backend.app.main import create_app
        except ModuleNotFoundError as exc:
            if exc.name == "fastapi":
                self.skipTest("fastapi is not installed in the current virtual environment")
            raise

        app = create_app()
        route_paths = {route.path for route in app.routes}

        self.assertIn("/auth/register", route_paths)
        self.assertIn("/auth/login", route_paths)
        self.assertIn("/policies/upload", route_paths)
        self.assertIn("/claims/audit", route_paths)


if __name__ == "__main__":
    unittest.main()
