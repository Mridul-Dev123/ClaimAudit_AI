from PIL import Image
import langdetect

def preprocess_image(file_path):
    # Grayscale, Resizing, and Noise Reduction
    img = Image.open(file_path).convert('L') 
    # Logic to check image quality/blurriness
    return img

def get_ocr_confidence(response):
    # Gemini and Azure provide 'confidence' scores for extracted fields
    # If avg confidence < 0.8, we set manual_review = True
    pass