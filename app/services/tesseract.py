from app.utils.preprocessor import preprocess_for_ocr
import pytesseract
import re
import cv2
from PIL import Image, ImageOps, ImageFilter
from app.schemas import KYCExtractedData
import pandas as pd 
import numpy as np

def get_tesseract_conf(img_to_ocr):
    data = pytesseract.image_to_data(img_to_ocr, output_type=pytesseract.Output.DICT)
    
    confidences = [int(conf) for i, conf in enumerate(data['conf']) if int(conf) != -1]
    return np.mean(confidences) if confidences else 0

pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

def extract_with_tesseract(image_path: str, use_preprocessing: bool = True) -> KYCExtractedData:
    """
    Modular Tesseract engine. 
    If use_preprocessing is True, it uses your OpenCV utility.
    If False, it opens the raw image using Pillow (Tesseract's default).
    """
    try:
        if use_preprocessing:
            # Method A: Processed Image (OpenCV -> NumPy -> PIL)
            processed_img_array = preprocess_for_ocr(image_path)
            img_to_ocr = Image.fromarray(processed_img_array)
            method_label = "tesseract_with_preprocessor"
        else:
            # Method B: Raw Image (Direct Pillow Load)
            img_to_ocr = Image.open(image_path)
            method_label = "tesseract_raw"

        # 3. OCR Execution - Indented under try
        # We use the config you already established
        raw_text = pytesseract.image_to_string(img_to_ocr, config='--psm 3')

        # --- KEEP YOUR EXISTING REGEX LOGIC BELOW UNCHANGED ---
        # All of this must be indented to stay within the try block scope
        dob_pattern = r'(\d{2})[./\\| ](\d{2})[./\\| ](\d{4})'
        dob_match = re.search(dob_pattern, raw_text)

        formatted_dob = None
        if dob_match:
            formatted_dob = f"{dob_match.group(1)}/{dob_match.group(2)}/{dob_match.group(3)}"
        else:
            # Fallback for Year only
            yob_match = re.search(r'(\d{4})', raw_text)
            if yob_match and 1900 < int(yob_match.group(1)) < 2026:
                formatted_dob = f"--/--/{yob_match.group(1)}"

        # 2. Loose Aadhar Regex: Just find any 12 digits in a row (with spaces)
        # We look for 3 blocks of 4 digits
        aadhar_pattern = r'(\d{4})\s?(\d{4})\s?(\d{4})'
        aadhar_match = re.search(aadhar_pattern, raw_text)
        clean_aadhar = "".join(aadhar_match.groups()) if aadhar_match else None

        # 5. Name Heuristic (Improved)
        lines = [line.strip() for line in raw_text.split('\n') if line.strip()]
        extracted_name = None
        
        # Common headers to ignore
        headers = ["government", "india", "unique", "identification", "authority"]
        
        for line in lines:
            # A line of text (2-4 words) near the top, ignoring headers
            if re.match(r'^[a-zA-Z\s]+$', line) and 1 < len(line.split()) < 5:
                if not any(h in line.lower() for h in headers):
                    extracted_name = line
                    break

        return KYCExtractedData(
            name=extracted_name,
            dob=formatted_dob,
            id_number=clean_aadhar,
            method=method_label
        )

    except Exception as e:
        # Default label if error happens before method_label is set
        label = method_label if 'method_label' in locals() else "tesseract_unknown"
        return KYCExtractedData(
            name=None, 
            dob=None, 
            id_number=None, 
            method=f"{label}_error: {str(e)}"
        )