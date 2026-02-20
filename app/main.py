from fastapi import FastAPI, UploadFile, File, HTTPException
from app.schemas import KYCExtractedData, ComparisonResponse
import uvicorn, os, shutil
from app.services.tesseract import extract_with_tesseract
from app.services.pyPDF import extract_with_pypdf
from app.services.groq import extract_with_groq
from app.utils.evaluator import evaluate_results  
# from app.services.local_vlm import LocalVLMService

app = FastAPI(title="KYC Comparative Analysis API")
# local_vlm = LocalVLMService()

TEMP_DIR = "data/raw"
os.makedirs(TEMP_DIR, exist_ok=True)

@app.get("/")
def health_check():
    return {"status": "running", "project": "KYC Benchmarking"}

@app.post("/extract-all", response_model=ComparisonResponse)
async def extract_and_compare(file: UploadFile = File(...)):
    # 1. Standard File Handling (Infrastructure)
    extension = os.path.splitext(file.filename)[1]
    safe_filename = f"temp_upload{extension}" 
    temp_path = os.path.join(TEMP_DIR, safe_filename)

    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    # 2. Independent Result Collection
    # This list will hold results from all different methods for comparison
    comparison_results = []

    try:
        # --- UNIT: TESSERACT ---
        tesseract_out = extract_with_tesseract(temp_path, use_preprocessing=False)
        comparison_results.append(tesseract_out)

        tesseract_out = extract_with_tesseract(temp_path, use_preprocessing=True)
        comparison_results.append(tesseract_out)
        # --- UNIT: PYPDF ---
        pypdf_out = extract_with_pypdf(temp_path)
        comparison_results.append(pypdf_out)
        # --- UNIT: AWS Textract ---
        # aws_out = extract_with_aws(temp_path)
        # comparison_results.append(aws_out)
        # --- UNIT: Groq ---
        groq_out = extract_with_groq(temp_path)
        comparison_results.append(groq_out)

        # --- UNIT: Local VLM - Qwen --- (compatibility issues with Qwen2.5-VL-3B-Instruct-openvino-int4)
        # local_out = local_vlm.extract_aadhar_data(temp_path)
        # comparison_results.append(local_out)

        report = evaluate_results(
            model_results=comparison_results, 
            ground_truth_path="data/ground_truth.json", 
            filename=file.filename
        )
        # 3. Final Comparison Output
        # Returns all independent results in a single list for the final benchmarking
        return ComparisonResponse(
            filename=file.filename,
            results=comparison_results,
            evaluation=report
        )

    except Exception as e:
        # Standard error handling to protect the server state
        raise HTTPException(status_code=500, detail=f"Benchmarking Error: {str(e)}")
    
    finally:
        # 4. Cleanup (Post-Processing)
        try:
            if os.path.exists(temp_path):
                os.remove(temp_path)
        except PermissionError:
            print(f"Warning: Could not delete {temp_path} immediately. It is still locked.")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)