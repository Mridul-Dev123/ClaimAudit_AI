from PIL import Image, ImageOps

def preprocess_image(file_path):
    # Grayscale and contrast normalization improve OCR on scanned bills.
    img = Image.open(file_path)
    if img.mode != "L":
        img = ImageOps.grayscale(img)
    img = ImageOps.autocontrast(img)
    return img

def get_ocr_confidence(response):
    # Placeholder until a provider-specific confidence signal is available.
    return None
