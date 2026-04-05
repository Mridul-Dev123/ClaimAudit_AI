from pydantic import BaseModel, Field
from typing import List

class BillItem(BaseModel):
    service_description: str = Field(description="Name of the medical service or procedure")
    service_code: str = Field(
        default="",
        description="CPT or ICD-10 medical code if present, otherwise an empty string",
    )
    cost: float = Field(description="The cost of this specific item")
    quantity: int = Field(default=1)

class HospitalBill(BaseModel):
    patient_name: str
    hospital_name: str
    bill_date: str
    items: List[BillItem]
    total_amount: float
