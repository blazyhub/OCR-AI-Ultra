from paddleocr import PaddleOCR
try:
    ocr = PaddleOCR(lang='fr')
    print("fr SUCCESS")
except Exception as e:
    print("fr FAILED", e)
try:
    ocr = PaddleOCR(lang='korea')
    print("korea SUCCESS")
except Exception as e:
    print("korea FAILED", e)
try:
    ocr = PaddleOCR(lang='korean')
    print("korean SUCCESS")
except Exception as e:
    print("korean FAILED", e)
try:
    ocr = PaddleOCR(lang='es')
    print("es SUCCESS")
except Exception as e:
    print("es FAILED", e)
try:
    ocr = PaddleOCR(lang='ru')
    print("ru SUCCESS")
except Exception as e:
    print("ru FAILED", e)
