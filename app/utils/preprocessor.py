import cv2
import numpy as np
from PIL import Image

def preprocess_for_ocr(image_path: str):
    """
    Standardizes and cleans Aadhar images for better Tesseract accuracy.
    """
    # 1. Load Image
    img = cv2.imread(image_path)
    if img is None:
        return None

    # 2. Scaling (Upscaling helps Tesseract read small text like DOB)
    # We double the size to improve character definition.
    img = cv2.resize(img, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)

    # 3. Grayscale conversion (Reduces 3 channels to 1 for faster processing)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # 4. Noise Removal (Median Blur removes 'salt and pepper' noise from photos)
    denoised = cv2.medianBlur(gray, 3)

    # 5. Adaptive Thresholding (Handles uneven lighting in mobile clicks)
    # Unlike global thresholding, this calculates values locally.
    thresh = cv2.adaptiveThreshold(
        denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
        cv2.THRESH_BINARY, 21, 5
    )

    # 6. Dilation/Erosion (Optional: use to thicken or thin fonts if they are blurred)
    kernel = np.ones((1, 1), np.uint8)
    processed_img = cv2.dilate(thresh, kernel, iterations=1)
    processed_img = cv2.erode(processed_img, kernel, iterations=1)

    return processed_img

def deskew(image):
    """
    Corrects the tilt (skew) of the Aadhar card.
    """
    coords = np.column_stack(np.where(image > 0))
    angle = cv2.minAreaRect(coords)[-1]
    
    if angle < -45:
        angle = -(90 + angle)
    else:
        angle = -angle
        
    (h, w) = image.shape[:2]
    center = (w // 2, h // 2)
    M = cv2.getRotationMatrix2D(center, angle, 1.0)
    rotated = cv2.warpAffine(image, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    
    return rotated