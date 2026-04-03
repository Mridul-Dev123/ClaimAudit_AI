from fastapi import FastAPI, UploadFile, File
from services.extractor import extract_bill_data
from services.engine import reconcile_claim
import os

app = FastAPI()

@app.post("/audit")
async def audit_endpoint(file: UploadFile = File(...)):
    # Save file
    file_location = f"data/bills/{file.filename}"
    os.makedirs("data/bills", exist_ok=True)
    with open(file_location, "wb+") as file_object:
        file_object.write(file.file.read())
    
    # 1. Extract JSON from Bill image
    bill_data = extract_bill_data(file_location)
    
    # 2. Reconcile with Vector DB Policy
    analysis = reconcile_claim(bill_data)
    
    return {"bill_summary": bill_data, "audit_results": analysis}