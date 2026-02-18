import os
import base64
from groq import Groq
from app.schemas import KYCExtractedData
from dotenv import load_dotenv
import re

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

def encode_image(image_path):
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode('utf-8')

def extract_with_groq(image_path: str) -> KYCExtractedData:
    base64_image = encode_image(image_path)
    
    # Updated model ID to Llama 4 Scout (Current for 2026)
    MODEL_ID = "meta-llama/llama-4-scout-17b-16e-instruct"

    prompt = """
    Identify and extract these fields from the Aadhar card image:
    - Name: Full name
    - DOB: Format DD/MM/YYYY (use --/--/YYYY if only year of birth is given)
    - ID: 12-digit Aadhar number
    
    Response format:
    Name: [value]
    DOB: [value]
    ID: [value]
    """

    try:
        response = client.chat.completions.create(
            model=MODEL_ID,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}
                        },
                    ],
                }
            ],
        )
        
        raw_text = response.choices[0].message.content
        
        # Improved extraction regex
        name_val = re.search(r"Name:\s*(.*)", raw_text, re.I)
        dob_val = re.search(r"DOB:\s*([\d/-]+)", raw_text, re.I)
        id_val = re.search(r"ID:\s*(\d{4}\s?\d{4}\s?\d{4})", raw_text, re.I)

        return KYCExtractedData(
            name=name_val.group(1).strip() if name_val else None,
            dob=dob_val.group(1).strip() if dob_val else None,
            id_number=id_val.group(1).replace(" ", "") if id_val else None,
            method="groq-llama-4"
        )
    except Exception as e:
        return KYCExtractedData(name=None, dob=None, id_number=None, method=f"groq_error: {str(e)}")