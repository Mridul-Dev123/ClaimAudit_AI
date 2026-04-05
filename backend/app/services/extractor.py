import base64
import mimetypes
import os

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage

from backend.app.core.config import load_environment
from backend.app.models.bills import HospitalBill

load_environment()

def encode_image(image_path):
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode("utf-8")


def _ensure_google_api_key():
    api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
    if api_key:
        os.environ.setdefault("GOOGLE_API_KEY", api_key)

def extract_bill_data(image_path: str):
    _ensure_google_api_key()

    mime_type = mimetypes.guess_type(image_path)[0] or "image/jpeg"
    if not mime_type.startswith("image/"):
        raise ValueError("Only image-based hospital bills are supported for OCR extraction.")

    llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash")
    structured_llm = llm.with_structured_output(HospitalBill)
    
    base64_image = encode_image(image_path)
    
    message = HumanMessage(
        content=[
            {
                "type": "text",
                "text": (
                    "Extract all hospital bill details into the required JSON structure. "
                    "If a service code is missing, return an empty string. "
                    "If quantity is missing, default it to 1."
                ),
            },
            {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{base64_image}"}}
        ]
    )
    
    return structured_llm.invoke([message])
