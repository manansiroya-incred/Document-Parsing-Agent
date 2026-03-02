import os
import shutil
import uuid
from pathlib import Path

from typing import List

from fastapi import FastAPI, File, HTTPException, UploadFile
from dotenv import load_dotenv

from kyc_agent.api.models import BenchmarkResponse, ParseResponse
from kyc_agent.pipeline.agent import KYCAgent
from kyc_agent.pipeline.logging import log_parse_result
from kyc_agent.pipeline.schemas import kyc_document_to_public_fields
from kyc_agent.pipeline.storage import ResultStore, StorageConfig


load_dotenv()

app = FastAPI(title="KYC Document Parsing Agent")

RESULTS_DIR = Path(os.getenv("KYC_AGENT_RESULTS_DIR", "data/results"))
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

TEMP_DIR = Path("data/raw")
TEMP_DIR.mkdir(parents=True, exist_ok=True)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/parse", response_model=ParseResponse)
async def parse(file: UploadFile = File(..., description="Single image or PDF")):
    """
    Primary KYC parse endpoint.

    For now we accept a single uploaded file (image/PDF). Multi-image
    front+back merging is handled at a higher level by making multiple
    calls if needed.
    """
    request_id = str(uuid.uuid4())

    extension = Path(file.filename).suffix.lower()
    safe_filename = f"{request_id}{extension or ''}"
    temp_path = TEMP_DIR / safe_filename

    try:
        with temp_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        agent = KYCAgent()
        internal = agent.parse(str(temp_path), original_filename=file.filename, request_id=request_id)
        result = kyc_document_to_public_fields(internal)
        store = ResultStore(StorageConfig(results_dir=RESULTS_DIR))
        store.write_jsonl(internal)
        log_parse_result(internal)
        return ParseResponse(request_id=request_id, result=result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        try:
            if temp_path.exists():
                temp_path.unlink()
        except PermissionError:
            pass


@app.post("/benchmark", response_model=BenchmarkResponse)
@app.post("/extract-all", response_model=BenchmarkResponse)  # legacy alias
async def benchmark(file: UploadFile = File(...)):
    """
    Legacy benchmarking endpoint kept for regression comparison.
    Runs multiple extractors and (optionally) evaluates against `data/ground_truth.json` if present.

    Note: this endpoint is not PII-safe by itself; treat outputs as sensitive.
    """
    extension = Path(file.filename).suffix.lower()
    safe_filename = f"benchmark_upload{extension or ''}"
    temp_path = TEMP_DIR / safe_filename

    try:
        with temp_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # Import legacy extractors (kept in /app)
        from app.services.tesseract import extract_with_tesseract
        from app.services.pyPDF import extract_with_pypdf
        from app.services.groq import extract_with_groq
        from app.utils.evaluator import evaluate_results

        results = []
        results.append(extract_with_tesseract(str(temp_path), use_preprocessing=False).model_dump())
        results.append(extract_with_tesseract(str(temp_path), use_preprocessing=True).model_dump())
        results.append(extract_with_pypdf(str(temp_path)).model_dump())
        results.append(extract_with_groq(str(temp_path)).model_dump())

        evaluation = []
        gt_path = Path("data/ground_truth.json")
        if gt_path.exists():
            # evaluator expects list[KYCExtractedData]; we re-run using typed objects for compatibility
            typed = [
                extract_with_tesseract(str(temp_path), use_preprocessing=False),
                extract_with_tesseract(str(temp_path), use_preprocessing=True),
                extract_with_pypdf(str(temp_path)),
                extract_with_groq(str(temp_path)),
            ]
            evaluation = evaluate_results(typed, str(gt_path), filename=file.filename)

        return BenchmarkResponse(filename=file.filename, results=results, evaluation=evaluation)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        try:
            if temp_path.exists():
                temp_path.unlink()
        except PermissionError:
            pass

