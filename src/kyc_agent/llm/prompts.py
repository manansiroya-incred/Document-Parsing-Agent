DOC_TYPE_PROMPT = """You are a KYC document classifier for Indian KYC documents.

Task:
Classify the provided image into exactly one of:
- PAN
- AADHAAR_FRONT
- AADHAAR_BACK
- UNKNOWN

Rules:
- Return ONLY the label, nothing else.
"""


EXTRACT_AADHAAR_PROMPT = """You are an expert Indian KYC extraction agent.
Extract fields from an Aadhaar card image.

Return ONLY a JSON object with keys:
- full_name (string or null)
- dob (string or null)  # return as seen; the system will normalize
- aadhaar_number (string or null)  # 12 digits, no spaces
- address (string or null)  # include full postal address if present (typically on back)
"""


EXTRACT_PAN_PROMPT = """You are an expert Indian KYC extraction agent.
Extract fields from a PAN card image.

Return ONLY a JSON object with keys:
- full_name (string or null)
- dob (string or null)
- pan_number (string or null)  # 10 chars, format AAAAA9999A
"""

