import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.services.parser import load_policy_document
from backend.services.rag_store import get_vector_db

def ingest():
    db = get_vector_db()
    policy_path = "data/policies/sample_policy.pdf" # Place your PDF here
    
    if os.path.exists(policy_path):
        print("Parsing policy with Docling...")
        docs = load_policy_document(policy_path)
        db.add_documents(docs)
        print("Ingestion complete!")
    else:
        print("No policy file found in data/policies/")

if __name__ == "__main__":
    ingest()