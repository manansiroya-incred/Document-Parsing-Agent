import re
import os
import img2pdf
from pypdf import PdfReader
from app.schemas import KYCExtractedData

def extract_with_pypdf(image_path: str) -> KYCExtractedData:
    """
    Standalone unit: Converts image to PDF then extracts text.
    Ensures pyPDF results are not doctored by other OCR tools.
    """
    temp_pdf = f"{image_path}_temp.pdf"
    extracted_text = ""
    
    try:
        # 1. Convert Image to PDF (Independent of Tesseract)
        with open(temp_pdf, "wb") as f:
            f.write(img2pdf.convert(image_path))
        
        # 2. Extract text from the newly created PDF
        reader = PdfReader(temp_pdf)
        for page in reader.pages:
            extracted_text += page.extract_text() + "\n"
        
        # 3. Clean up the temp PDF
        if os.path.exists(temp_pdf):
            os.remove(temp_pdf)

        # 4. Standardized Regex Logic (The "Contract")
        # DOB Normalization: Forces --/--/YYYY format
        dob_pattern = r'(\d{2}/\d{2}/\d{4})|Year of Birth\s?:\s?(\d{4})|(\d{4})'
        dob_match = re.search(dob_pattern, extracted_text, re.IGNORECASE)
        
        formatted_dob = None
        if dob_match:
            full_date = dob_match.group(1)
            yob = dob_match.group(2) or dob_match.group(3)
            if full_date:
                formatted_dob = full_date
            elif yob and 1900 < int(yob) < 2026:
                formatted_dob = f"--/--/{yob}"

        # Aadhar Logic: 12 digits
        aadhar_pattern = r'\b[2-9]\d{3}\s?\d{4}\s?\d{4}\b|\b[2-9]\d{11}\b'
        aadhar_match = re.search(aadhar_pattern, extracted_text)
        clean_aadhar = aadhar_match.group(0).replace(" ", "") if aadhar_match else None

        # Name Heuristic
        lines = [line.strip() for line in extracted_text.split('\n') if line.strip()]
        extracted_name = next((l for l in lines if re.match(r'^[a-zA-Z\s]+$', l) and 1 < len(l.split()) < 5), None)

        return KYCExtractedData(
            name=extracted_name,
            dob=formatted_dob,
            id_number=clean_aadhar,
            method="pypdf"
        )
        
    except Exception as e:
        if os.path.exists(temp_pdf): os.remove(temp_pdf)
        return KYCExtractedData(name=None, dob=None, id_number=None, method=f"pypdf_error: {str(e)}")