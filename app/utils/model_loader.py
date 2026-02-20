import os
from huggingface_hub import snapshot_download

MODEL_ID = "turingevo/Qwen2.5-VL-3B-Instruct-openvino-int4"
LOCAL_MODEL_DIR = "models/qwen2.5-vl-int4"

def get_local_model_path():
    
    if not os.path.exists(LOCAL_MODEL_DIR):
        print(f"Downloading {MODEL_ID} to {LOCAL_MODEL_DIR}...")
        # snapshot_download ensures all required OpenVINO IR files (.xml, .bin) are pulled
        snapshot_download(repo_id=MODEL_ID, local_dir=LOCAL_MODEL_DIR)
        print("✅ Model download complete.")
    return LOCAL_MODEL_DIR