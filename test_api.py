import requests
import time

base_url = "http://127.0.0.1:5000"

print("1. Uploading test_doc.pdf for OCR...")
with open("test_doc.pdf", "rb") as f:
    files = {"file": ("test_doc.pdf", f, "application/pdf")}
    data = {"lang": "en"}
    response = requests.post(f"{base_url}/predict", files=files, data=data)

print(f"Predict Status Code: {response.status_code}")
if response.status_code == 200:
    res_data = response.json()
    print("Predict Success:", res_data.get("success"))
    print("Extracted Text Length:", len(res_data.get("raw_text", "")))
else:
    print("Predict Error:", response.text)

print("\nWaiting 2 seconds before chat...")
time.sleep(2)

print("2. Testing AI Chat...")
chat_payload = {
    "question": "What is the revenue?",
    "model": "gemini-1.5-flash"
}
chat_response = requests.post(f"{base_url}/chat", json=chat_payload)

print(f"Chat Status Code: {chat_response.status_code}")
if chat_response.status_code == 200:
    print("Chat Response:", chat_response.json())
else:
    print("Chat Error:", chat_response.text)
