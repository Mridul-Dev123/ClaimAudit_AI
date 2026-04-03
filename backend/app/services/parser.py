from langchain_docling import DoclingLoader
from langchain_docling.loader import ExportType

def load_policy_document(file_path: str):
    """
    Uses Docling to parse PDF and split into chunks while preserving 
    page numbers and section headers in metadata.
    """
    # DOC_CHUNKS mode automatically handles semantic chunking for you
    loader = DoclingLoader(
        file_path=file_path,
        export_type=ExportType.DOC_CHUNKS 
    )
    
    docs = loader.load()
    print(f"Successfully parsed {len(docs)} chunks from {file_path}")
    return docs