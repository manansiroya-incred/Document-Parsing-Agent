# KYC Document Parsing Agent (Aadhaar + PAN)

Production-oriented KYC document parsing agent that extracts **structured JSON** from Indian KYC documents (Aadhaar and PAN) with:
- **Strict validation** for identifiers (Aadhaar Verhoeff, PAN regex)
- **Semantic date matching** (normalize to `DD-MM-YYYY`)
- **Address extraction** (Aadhaar back)
- **Rotation/orientation handling**
- **Field-level confidence** computed from OCR + validation + agreement
- **PII-safe logging** (masked IDs; no raw OCR text by default)
- **Duplicate detection** (image hash + extracted-ID tags)

This repository started as a benchmarking sandbox. It now contains a clean `src/` package layout for the agent, while keeping the legacy benchmarking components for regression testing.

## Folder structure

```text
.
├─ src/
│  └─ kyc_agent/
│     ├─ api/            # FastAPI app (parse + benchmark)
│     ├─ pipeline/       # agent orchestration + routing + validation
│     ├─ ocr/            # PaddleOCR (primary) + optional fallbacks
│     ├─ llm/            # Gemini client and prompts
│     └─ eval/           # evaluation harness
├─ data/
│  ├─ raw/               # input dataset (do not commit PII)
│  ├─ ground_truth.json  # GT for benchmarking (no images)
│  ├─ results/           # JSONL outputs (gitignored)
│  └─ artifacts/         # optional debug artifacts (gitignored)
└─ app/                  # legacy benchmarking code (kept for reference)
```

## Prerequisites

- Python 3.10+ recommended (Windows supported)
- A Google Gemini API key (cloud calls are enabled in this project)

## Install

Create a virtual environment and install dependencies:

```bash
python -m venv .venv
.\.venv\Scripts\activate
python -m pip install -U pip setuptools wheel
python -m pip install -r requirements.txt
python -m pip install -e .
```

### Legacy benchmarking dependencies (optional)

If you also want to run the legacy `/benchmark` endpoint (old `app/` extractors), install:

```bash
python -m pip install -r requirements-legacy-benchmark.txt
```

### OCR engine (PaddleOCR)

The agent uses **PaddleOCR** as primary OCR. No separate installer is required; models download automatically on first run.

If `paddlepaddle` installation fails due to wheel availability, use Python 3.10/3.11 (64-bit) and retry.

## Configure

Copy `.env.example` to `.env` and fill in values:

```bash
copy .env.example .env
```

Required:
- `GOOGLE_API_KEY`

Optional:
- `KYC_AGENT_SAVE_ARTIFACTS=true` to save debug images to `data/artifacts/`

## Run the API

```bash
python -m uvicorn kyc_agent.api.main:app --reload --host 127.0.0.1 --port 8000
```

Endpoints:
- `GET /health` basic health check
- `POST /parse` parse a single image/PDF into structured JSON
- `POST /benchmark` run legacy-style benchmarking across multiple extractors (kept for regression)

## Parse a document

Example using curl (Windows PowerShell can use `curl.exe`):

```bash
curl -X POST "http://127.0.0.1:8000/parse" ^
  -F "file=@path\\to\\aadhar_or_pan.jpg"
```

## Parse without running the API (CLI)

Parse a single file:

```bash
python scripts/parse_one.py --input path\\to\\doc.jpg --save_jsonl
```

Batch parse a folder:

```bash
python scripts/parse_folder.py --input_dir data\\raw --glob \"*.jpg\"
```

## Evaluate (Aadhaar test set)

If you have dataset images in `data/raw/` and ground truth in `data/ground_truth.json`:

```bash
python -m kyc_agent.eval.run_eval --images_dir data/raw --ground_truth data/ground_truth.json
```

The evaluator enforces:
- **ID**: strict exact match (after normalization) + validity checks
- **DOB**: semantic exact match after normalization to `DD-MM-YYYY`

## Security / PII

- Do **not** commit PII images to Git.
- Logs mask Aadhaar/PAN by default.
- The pipeline avoids logging raw OCR text by default.

## Capturing PAN ground truth (when you build a dataset)

This repo includes a simple CLI helper to build a future PAN test set:

```bash
python scripts/capture_ground_truth.py --image pan_01.jpg --out data/ground_truth_pan.json
```


