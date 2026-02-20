from jiwer import cer, wer
from app.schemas import KYCExtractedData
import json

def calculate_metrics(predicted: str, reference: str):
    """Calculates CER and WER for a single field."""
    if not reference: return 0.0, 0.0
    if not predicted: return 1.0, 1.0 
    
    p = str(predicted).lower().strip()
    r = str(reference).lower().strip()
    
    # Character Error Rate and Word Error Rate
    char_error = cer(r, p)
    word_error = wer(r, p)
    return round(char_error, 4), round(word_error, 4)

def evaluate_results(model_results: list[KYCExtractedData], ground_truth_path: str, filename: str):
    """
    Compares model outputs against the 'Answer Key' using Key-based lookup.
    """
    with open(ground_truth_path, 'r') as f:
        gt_data = json.load(f)
    
    # Since JSON uses filenames as KEYS, we access it directly.
    gt = gt_data.get(filename)
    
    if not gt:
        # Debug print 
        print(f"DEBUG: Could not find '{filename}' in keys: {list(gt_data.keys())[:2]}...")
        return [] # Return empty list if not found

    evaluation_report = []

    for result in model_results:
        # Compare Name
        name_cer, _ = calculate_metrics(result.name, gt.get("name", ""))
        # Compare ID
        id_cer, _ = calculate_metrics(result.id_number, gt.get("id_number", ""))
        
        name_acc_raw = (1 - name_cer) * 100
        id_acc_raw = (1 - id_cer) * 100

        evaluation_report.append({
            "method": result.method,
            "metrics": {
                "name_accuracy": f"{max(0, round(name_acc_raw, 2))}%",
                "id_accuracy": f"{max(0, round(id_acc_raw, 2))}%",
                "raw_cer": round(name_cer, 4)
            }
        })
    
    return evaluation_report