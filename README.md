# Document Parsing Agent

## 1. Big-picture Overview
This repository is a KYC (Know Your Customer) document parsing agent specifically designed for Indian Aadhaar and PAN cards. [cite_start]Rather than a simple OCR script, it is structured as a robust pipeline/agent that handles the entire lifecycle of document processing[cite: 1]:

- [cite_start]**Ingestion**: Accepts images or PDF files[cite: 1].
- [cite_start]**Classification**: Automatically identifies the KYC document type[cite: 1].
- [cite_start]**Extraction**: Utilizes Gemini for structured JSON extraction[cite: 1].
- [cite_start]**Validation**: Applies strict deterministic rules for critical fields (e.g., Aadhaar Verhoeff, PAN regex)[cite: 1].
- [cite_start]**Deduplication**: Uses perceptual hashing and duplicate detection[cite: 1].
- [cite_start]**Logging & Storage**: Stores results with PII masking for security[cite: 1].
- [cite_start]**Interfaces**: Provides both an HTTP API (`/parse`) and CLI/evaluation scripts[cite: 1].

---

## 2. Core Technology Stack
- [cite_start]**Language**: Python [cite: 1]
- [cite_start]**API Framework**: FastAPI [cite: 1]
- [cite_start]**Data Modeling**: Pydantic v1 [cite: 1]
- [cite_start]**AI/LLM**: `google.generativeai` (Gemini-2.5-flash) [cite: 1]
- [cite_start]**Image/PDF Processing**: OpenCV, pdf2image [cite: 1]
- [cite_start]**Persistence**: JSONL storage with PII masking [cite: 1]

---

## 3. Project Structure
The project follows a modular package-based architecture:

```text
.
├── data/raw/               # Temporary storage for uploaded files
├── scripts/                # Utility and execution scripts
│   ├── run_api.ps1         # API startup script
│   ├── parse_one.py        # Parse a single document via CLI
│   ├── parse_folder.py     # Batch processing
│   └── capture_ground_truth.py # Interactive tool for eval data
├── src/kyc_agent/          # Main package root
│   ├── api/                # FastAPI layer (main.py, models.py)
│   ├── eval/               # Evaluation harness (scorer.py, run_eval.py)
│   ├── llm/                # Gemini integration and prompts
│   ├── pipeline/           # Core logic (agent.py, schemas.py, storage.py)
│   ├── ocr/                # Legacy OCR modules (inactive)
│   ├── validators.py       # ID and DOB validation logic
│   └── confidence.py       # Confidence score utilities
└── README.md

```

---

## 4. High-Level Architecture

The agent operates through a centralized orchestrator (`KYCAgent`) that manages the following runtime flow for the `/parse` endpoint:

1. 
**Upload**: Client sends an image/PDF; the API saves it to `data/raw/`.


2. 
**Classification**: Gemini identifies the document as `AADHAAR_FRONT`, `AADHAAR_BACK`, or `PAN`.


3. 
**Extraction**: Gemini extracts fields (Name, DOB, ID Number, Address) into JSON.


4. **Validation**:
* 
**Aadhaar**: Verhoeff checksum and 12-digit format validation.


* 
**PAN**: Strict regex (`AAAAA9999A`) matching.


* 
**DOB**: Normalization of various date formats, including year-only handling.




5. 
**Deduplication**: Perceptual hashing checks for duplicate submissions.


6. 
**Response**: Returns a flattened `PublicKYCFields` object to the user.



---

## 5. Setup & Installation

### Prerequisites

* Python 3.10+
* Google Gemini API Key

### Installation

1. Clone the repository.
2. Install dependencies:
```bash
pip install -r requirements.txt

```


3. Configure your environment:
Create a `.env` file in the root directory and add:
```env
GOOGLE_API_KEY=your_gemini_api_key_here

```



---

## 6. Usage

### Running the API

To start the FastAPI server:

```bash
./scripts/run_api.ps1

```

Access the interactive docs at `http://localhost:8000/docs`.

### CLI Parsing

To parse a single file:

```bash
python scripts/parse_one.py --path path/to/document.jpg

```

---

## 7. Performance & Confidence Metrics

The agent is designed to meet a **>95% field-level accuracy** requirement.

### Confidence Policy

* 
**0.98**: Validated ID (Aadhaar/PAN passed checksum/regex).


* 
**0.90**: Strong LLM field extraction (no validation failure).


* 
**0.20**: Failed validation rules.


* 
**0.00**: Missing data.



### Evaluation

Run the evaluation harness to generate performance reports:

```bash
python src/kyc_agent/eval/run_eval.py

```

---

## 8. Security & Compliance

* 
**PII Masking**: Logging and storage modules automatically mask sensitive fields like Aadhaar and PAN numbers in public-facing logs.


* 
**Data Storage**: Full structured results are stored in JSONL format for internal auditing, stamped with timestamps and pipeline versions.



---

## 9. Future Improvements

* Transition from heavy LLM reliance to hybrid OCR strategies.


* Implement caching to reduce API latency and costs.


* Expand supported document types beyond Aadhaar and PAN.


* Expose `parse_multi` (Aadhaar front+back merging) via the API.

```
