from paddleocr import PaddleOCR
import os

# Disable model source check to speed up
os.environ['PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK'] = 'True'
os.environ['FLAGS_use_mkldnn'] = '0'
os.environ['FLAGS_enable_onednn'] = '0'
os.environ['FLAGS_enable_pir_api'] = '0'
os.environ['FLAGS_enable_new_ir_api'] = '0'
os.environ['FLAGS_enable_new_executor'] = '0'
os.environ['PADDLE_DISABLE_PIR'] = '1'

import paddle
print(f"Paddle Version: {paddle.__version__}")
try:
    x = paddle.to_tensor([1.0, 2.0])
    y = paddle.to_tensor([3.0, 4.0])
    z = x + y
    print(f"Basic Paddle Test (Add) Result: {z.numpy()}")
except Exception as e:
    print(f"Basic Paddle Test Failed: {e}")

try:
    ocr = PaddleOCR(use_angle_cls=True, lang='ch', ocr_version='PP-OCRv4')


    img_path = 'https://paddle-model-ecology.bj.bcebos.com/paddlex/imgs/demo_image/general_ocr_002.png'
    # Try without some complex flags first
    result = ocr.predict(input=img_path)
    for res in result:
        res.print()
except Exception as e:
    print(f"Error occurred: {e}")
    import traceback
    traceback.print_exc()
