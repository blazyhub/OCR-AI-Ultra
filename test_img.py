import requests
from PIL import Image
import io

# Create a dummy image
img = Image.new('RGB', (100, 30), color = (73, 109, 137))
img_byte_arr = io.BytesIO()
img.save(img_byte_arr, format='PNG')
img_byte_arr.seek(0)

# Send request
url = 'http://127.0.0.1:5000/predict'
files = {'file': ('dummy.png', img_byte_arr, 'image/png')}
response = requests.post(url, files=files)
print("Status Code:", response.status_code)
print("Response:", response.text)
