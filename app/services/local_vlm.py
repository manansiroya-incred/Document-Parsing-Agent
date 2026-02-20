import openvino as ov
import openvino_genai as ov_genai
import numpy as np
from PIL import Image
from openvino import Tensor
import json
import re
from app.utils.model_loader import get_local_model_path

class LocalVLMService:
    def __init__(self):
        model_path = get_local_model_path()
        self.pipe = ov_genai.VLMPipeline(model_path, device="CPU")
        print("✅ Local VLM Service initialized")
        
        # Preprocessing parameters from preprocessor_config.json
        self.image_mean = np.array([0.48145466, 0.4578275, 0.40821073])
        self.image_std = np.array([0.26862954, 0.26130258, 0.27577711])
        self.rescale_factor = 0.00392156862745098
        self.min_pixels = 3136
        self.max_pixels = 12845056
        self.patch_size = 14

    def _resize_image(self, image: Image.Image) -> Image.Image:
        """
        Resize image according to min_pixels and max_pixels constraints.
        Maintains aspect ratio.
        """
        width, height = image.size
        num_pixels = width * height
        
        # If within range, return as is
        if self.min_pixels <= num_pixels <= self.max_pixels:
            return image
        
        # Calculate scaling factor
        if num_pixels < self.min_pixels:
            scale = np.sqrt(self.min_pixels / num_pixels)
        else:
            scale = np.sqrt(self.max_pixels / num_pixels)
        
        new_width = int(width * scale)
        new_height = int(height * scale)
        
        # Ensure divisible by patch_size (14)
        new_width = (new_width // self.patch_size) * self.patch_size
        new_height = (new_height // self.patch_size) * self.patch_size
        
        print(f"Resizing image from {width}x{height} to {new_width}x{new_height}")
        return image.resize((new_width, new_height), Image.LANCZOS)

    def _preprocess_image(self, image: Image.Image) -> np.ndarray:
        """
        Preprocess image according to Qwen2.5-VL requirements:
        1. Ensure RGB
        2. Resize
        3. Rescale pixel values
        4. Normalize
        """
        # Step 1: Convert to RGB
        if image.mode != 'RGB':
            image = image.convert('RGB')
        
        # Step 2: Resize
        image = self._resize_image(image)
        
        # Step 3: Convert to numpy array (uint8: 0-255)
        image_data = np.array(image, dtype=np.float32)
        
        # Step 4: Rescale (convert from 0-255 to 0-1)
        image_data = image_data * self.rescale_factor
        
        # Step 5: Normalize using ImageNet statistics
        image_data = (image_data - self.image_mean) / self.image_std
        
        # Step 6: Convert to NCHW format if needed (C, H, W)
        # OpenVINO Qwen expects (H, W, C) or (C, H, W) - we'll try (H, W, C)
        image_data = np.ascontiguousarray(image_data, dtype=np.float32)
        
        print(f"Preprocessed shape: {image_data.shape}, dtype: {image_data.dtype}")
        print(f"Value range: [{image_data.min():.3f}, {image_data.max():.3f}]")
        
        return image_data

    def _read_image(self, path: str) -> Tensor:
        """Load and preprocess image for OpenVINO VLM"""
        image = Image.open(path).convert("RGB")
        preprocessed = self._preprocess_image(image)
        tensor = Tensor(preprocessed)
        
        print(f"Final Tensor Shape: {tensor.shape}")
        print(f"Final Tensor Type: {tensor.element_type}")
        
        return tensor

    def extract_aadhar_data(self, image_path: str):
        image_tensor = self._read_image(image_path)
        
        prompt = """
        You are an expert Indian document verification specialist. 
        Carefully extract the following fields from this Aadhar card image:
        1. 'name': The person's full name. If present in both Hindi and English, use English.
        2. 'dob': Date of Birth. Convert to DD/MM/YYYY format. If only the Year is present, use --/--/YYYY.
        3. 'id_number': The 12-digit Aadhar number. Format as a single string of 12 digits (remove spaces).

        Return ONLY a clean JSON object.
        """

        config = ov_genai.GenerationConfig()
        config.max_new_tokens = 256

        result = self.pipe.generate(
            prompt,
            images=[image_tensor],
            generation_config=config
        )
        
        raw_output = result.texts[0]

        try:
            clean_json = re.sub(r'```json|```', '', raw_output).strip()
            data = json.loads(clean_json)
            return {
                "name": data.get("name"),
                "dob": data.get("dob"),
                "id_number": data.get("id_number"),
                "method": "local-qwen-vl",
                "confidence_score": None
            }
        except Exception as e:
            print(f"Error parsing response: {e}")
            return {"name": None, "dob": None, "id_number": None, "method": "local-qwen-vl"}