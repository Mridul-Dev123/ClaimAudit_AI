import os
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_chroma import Chroma
from dotenv import load_dotenv

load_dotenv()

CHROMA_PATH = "data/chroma_db"

def get_vector_db():
    embeddings = GoogleGenerativeAIEmbeddings(model="models/text-embedding-004")
    
    return Chroma(
        persist_directory=CHROMA_PATH,
        embedding_function=embeddings,
        collection_name="health_policies"
    )