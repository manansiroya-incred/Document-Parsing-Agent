import os
from huggingface_hub import snapshot_download

MODEL_ID = "turingevo/Qwen2.5-VL-3B-Instruct-openvino-int4"
TARGET_DIR = "models/qwen2.5-vl-int4"

def setup():
    """Pre-downloads the model so the server doesn't have to."""
    print(f"Checking for model in {TARGET_DIR}...")
    
    # Create directory if it doesn't exist
    os.makedirs(TARGET_DIR, exist_ok=True)
    
    try:
        # snapshot_download is smart: it won't re-download if files exist
        snapshot_download(
            repo_id=MODEL_ID, 
            local_dir=TARGET_DIR
        )
        print(" Success: Model is ready for local use.")
    except Exception as e:
        print(f" Error during setup: {e}")

if __name__ == "__main__":
    setup()