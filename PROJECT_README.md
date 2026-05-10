# 🔍 PaddleOCR AI Ultra — Multi-Engine OCR Web Application

> An advanced, AI-powered OCR (Optical Character Recognition) web application with document intelligence, PDF chat, code sandbox, and multi-language support.

---

## 🚀 Features

| Feature | Description |
|---|---|
| 🖼️ **Multi-Engine OCR** | Dual-engine OCR using **PaddleOCR** + **EasyOCR** with OCR.space API as primary engine |
| 📄 **PDF Processing** | Extracts text from both digital PDFs and scanned PDFs using parallel batch OCR |
| 🤖 **AI Document Chat** | Chat with your uploaded documents powered by **Google Gemini** + **FAISS vector search** |
| ✨ **AI Text Refinement** | Cleans up OCR results, formats receipts, tables, and ID cards using Gemini AI |
| 🌐 **Multi-Language Translation** | Translates OCR text using **deep-translator** + Gemini fallback |
| 🏷️ **Auto Document Classification** | Automatically classifies documents (receipt, ID card, table, general) via Gemini Vision |
| 💻 **AI Code Sandbox** | Built-in coding environment powered by Ace Editor with Gemini code generation |
| 📑 **Searchable PDF Export** | Exports OCR results as searchable PDFs or handwritten-style PDFs |
| 🔤 **9 Languages Supported** | Chinese, English, Korean, Japanese, French, German, Russian, Italian, Spanish |

---

## 🧰 Technologies & Tools Used

### Backend

| Technology | Version / Notes | Purpose |
|---|---|---|
| **Python** | 3.x (tested on 3.13/3.14) | Core runtime language |
| **Flask** | Latest | Web framework and REST API server |
| **PaddleOCR** | PP-OCRv4 | Primary OCR engine (multi-language) |
| **EasyOCR** | Latest | Secondary OCR engine (Chinese + English fallback) |
| **PyMuPDF (fitz)** | Latest | PDF reading, page rendering, and text extraction |
| **OpenCV (cv2)** | Latest | Image preprocessing |
| **NumPy** | Latest | Numerical computing for image arrays |
| **Pillow (PIL)** | Latest | Image I/O and manipulation |
| **ReportLab** | Latest | PDF generation and export |
| **python-dotenv** | Latest | `.env` configuration loading |
| **requests** | Latest | HTTP calls to OCR.space API |
| **deep-translator** | Latest | Free Google Translate wrapper |
| **concurrent.futures** | Built-in | Parallel page rendering for large PDFs |

### AI & LLM Stack

| Technology | Notes | Purpose |
|---|---|---|
| **Google Gemini API** | `gemini-2.0-flash`, `gemini-2.5-flash`, etc. | Text generation, OCR fallback, vision classification |
| **google-genai (Modern SDK)** | `google.genai` | Primary Gemini client |
| **google-generativeai (Legacy SDK)** | Deprecated but included for compatibility | LangChain bridge |
| **LangChain** | `langchain-classic`, `langchain-core`, `langchain-community` | RAG (Retrieval Augmented Generation) pipeline |
| **LangChain Google GenAI** | `langchain-google-genai` | Gemini embeddings + chat model integration |
| **FAISS (faiss-cpu)** | CPU build | Vector store for semantic document search |
| **Google Embeddings** | `models/gemini-embedding-001` | Text embedding for vector indexing |
| **OCR.space API** | Free-tier API | Cloud OCR for image files |

### Frontend

| Technology | Notes | Purpose |
|---|---|---|
| **HTML5** | Semantic markup | Page structure |
| **Vanilla CSS3** | Custom animations, glassmorphism, dark UI | Styling and design |
| **JavaScript (ES6+)** | Vanilla JS | Interactivity, API calls, streaming responses |
| **Ace Editor** | CDN-loaded | In-browser code editor with syntax highlighting |
| **Marked.js** | CDN-loaded | Markdown rendering for AI responses |
| **Server-Sent Events (SSE)** | Native browser API | Streaming AI chat responses |

### Dev & Config Tools

| Tool | Purpose |
|---|---|
| `.env` file | Store `GOOGLE_API_KEY` securely |
| `ocr-key.txt` | Store OCR.space API key (optional) |
| `python-dotenv` | Load `.env` at runtime |

---

## 📋 Prerequisites

Before running the project, make sure you have the following installed:

- **Python 3.8+** (Python 3.10–3.13 recommended)
- **pip** (Python package manager)
- A valid **Google Gemini API Key** → [Get one here](https://aistudio.google.com/app/apikey)

---

## ⚙️ Setup & Installation

### 1. Clone or Navigate to the Project

```bash
cd "c:\Users\BLAZY\OneDrive\Desktop\ocr\PaddleOCR-main"
```

### 2. Install Dependencies

Install all required Python packages:

```bash
pip install flask paddleocr easyocr opencv-python pillow reportlab pymupdf \
    python-dotenv requests deep-translator faiss-cpu \
    langchain langchain-community langchain-google-genai langchain-core \
    langchain-classic langchain-text-splitters google-generativeai google-genai \
    numpy shapely pyclipper lmdb tqdm rapidfuzz
```

Or use the provided `requirements.txt`:

```bash
pip install -r requirements.txt
```

> **Note:** PaddleOCR also requires `paddlepaddle`. Install it from [PaddlePaddle's official site](https://www.paddlepaddle.org.cn/en) based on your OS and CUDA version.

### 3. Configure API Keys

Create (or edit) the `.env` file in the project root:

```env
GOOGLE_API_KEY=your_google_gemini_api_key_here
```

*(Optional)* If you have an OCR.space API key, create `ocr-key.txt`:

```
your_ocr_space_api_key_here
```

---

## ▶️ How to Run

### Start the Application

```bash
python web_ui.py
```

You should see:

```
Gemini API SDK (Modern & Legacy) Initialized
LangChain compatibility shim applied.
Starting Multi-Engine OCR Web UI...
 * Running on http://127.0.0.1:5000
```

### Open in Browser

Open your browser and go to:

```
http://127.0.0.1:5000
```

---

## 🗺️ Application Routes

| Route | Method | Description |
|---|---|---|
| `/` | GET | Main OCR interface |
| `/code` | GET | AI Code Sandbox (Ace Editor + Gemini) |
| `/predict` | POST | Upload image/PDF → Run OCR → Return results |
| `/refine` | POST | Refine OCR text using Gemini AI |
| `/translate` | POST | Translate extracted text |
| `/chat` | POST | Chat with uploaded document (SSE streaming) |
| `/export_pdf` | POST | Export OCR text as a searchable PDF |
| `/export_handwriting_pdf` | POST | Export OCR text as a handwritten-style PDF |
| `/generate_code` | POST | Generate code using Gemini AI |
| `/upload_doc` | POST | Upload a document for AI chat context |

---

## 📁 Project Structure

```
PaddleOCR-main/
├── web_ui.py               # 🔧 Main Flask application (entry point)
├── .env                    # 🔑 API keys (GOOGLE_API_KEY)
├── ocr-key.txt             # 🔑 OCR.space API key (optional)
├── requirements.txt        # 📦 Python dependencies
├── templates/
│   ├── index.html          # 🏠 Main OCR page
│   └── code.html           # 💻 Code sandbox page
├── static/
│   ├── css/
│   │   └── style.css       # 🎨 Application styles
│   └── js/
│       ├── main.js         # ⚡ Main page JS logic
│       └── code.js         # ⚡ Code sandbox JS logic
├── test_api.py             # 🧪 API test script
├── test_ocr.py             # 🧪 OCR test script
├── test_doc.pdf            # 📄 Sample test document
└── README.md               # 📖 PaddleOCR framework docs
```

---

## 🛠️ OCR Engine Fallback Chain

The app tries OCR engines in this order for **images**:

```
1. OCR.space API (Cloud OCR, fastest)
      ↓ (if fails)
2. PaddleOCR PP-OCRv4 (local, multi-language)
      ↓ (runs in parallel)
3. EasyOCR (local, Chinese + English fallback)
      ↓ (if all local engines missing)
4. Gemini Vision API (AI-powered fallback)
```

For **PDF files**, the app uses:
```
1. Direct text extraction (digital PDFs via PyMuPDF)
      ↓ (for scanned pages)
2. Parallel page rendering → Batch PaddleOCR
      ↓ (if PaddleOCR missing)
3. Gemini Vision API per-page
```

---

## 🔑 API Keys Required

| Key | Required | Where to Get |
|---|---|---|
| **Google Gemini API Key** | ✅ Yes | [Google AI Studio](https://aistudio.google.com/app/apikey) |
| **OCR.space API Key** | ❌ Optional (has fallback) | [OCR.space](https://ocr.space/ocrapi) |

---

## ⚠️ Known Issues & Notes

- **PaddleOCR on Python 3.13+**: Several environment flags are set at startup to disable incompatible features (`FLAGS_use_mkldnn=0`, `PADDLE_DISABLE_PIR=1`, etc.)
- **LangChain Compatibility**: A custom shim is applied at startup to bridge `langchain-classic` with older PaddleX expectations.
- **`google.generativeai` Deprecation Warning**: The legacy SDK is still imported for LangChain compatibility but the modern `google.genai` SDK is used for all direct API calls.
- **First Run**: PaddleOCR and EasyOCR will download models (~100–500 MB) on first use.

---

## 📜 License

This project is based on the [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) framework, licensed under the **Apache 2.0 License**.

---

*Built with ❤️ using PaddleOCR, Google Gemini, Flask, and LangChain.*
