from pydantic import BaseModel, Field
from typing import Optional, List, Any

class KYCExtractedData(BaseModel):
    name: Optional[str] = Field(None, description="Full name as printed on the ID")
    dob: Optional[str] = Field(None, description="Date of Birth in DD/MM/YYYY format")
    id_number: Optional[str] = Field(None, description="Unique ID number (Aadhar/PAN/Passport)")
    
    # We add this to track which method produced the result
    method: str = Field(..., description="The tool used: 'tesseract', 'pypdf', etc.")
    confidence_score: Optional[float] = Field(None, description="Confidence (if provided by tool)")

class ComparisonResponse(BaseModel):
    """The final response structure for the API."""
    filename: str
    results: list[KYCExtractedData]
    evaluation: Optional[List[Any]] = []