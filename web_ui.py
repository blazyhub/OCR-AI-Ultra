import os
import sys

# Windows / Python 3.13 / PaddlePaddle 3.x Fixes - MUST BE AT TOP
os.environ['FLAGS_use_mkldnn'] = '0'
os.environ['FLAGS_enable_onednn'] = '0'
os.environ['FLAGS_enable_pir_api'] = '0'
os.environ['FLAGS_enable_new_ir_api'] = '0'
os.environ['FLAGS_enable_new_executor'] = '0'
os.environ['PADDLE_DISABLE_PIR'] = '1'
os.environ['PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK'] = 'True'

import os
from pathlib import Path
from dotenv import load_dotenv

# Absolute path to .env in the script's directory
env_path = Path(__file__).resolve().parent / '.env'
load_dotenv(dotenv_path=env_path)

# Store key as a module-level constant - available in ALL threads and closures
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")
client = None  # Global SDK Client

if GOOGLE_API_KEY:
    os.environ["GOOGLE_API_KEY"] = GOOGLE_API_KEY   # ensure it's in env for LangChain
    import google.generativeai as genai_legacy
    genai_legacy.configure(api_key=GOOGLE_API_KEY)
    
    from google import genai
    client = genai.Client(api_key=GOOGLE_API_KEY)
    print(f"Gemini API SDK (Modern & Legacy) Initialized (Key: {GOOGLE_API_KEY[:5]}...{GOOGLE_API_KEY[-3:]})")
    try:
        models = client.models.list()
        print("Available Models:", [m.name for m in models])
    except Exception as e:
        print(f"Could not list models: {e}")
else:
    print(f"CRITICAL: GOOGLE_API_KEY not found in {env_path}")

# LangChain Compatibility Shim for PaddleX/PaddleOCR
import sys
import types
try:
    import langchain_classic as langchain
    from langchain_core.documents import Document
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    
    # Ensure langchain is a package
    if not hasattr(langchain, '__path__'):
        langchain.__path__ = []

    # 1. docstore hierarchy
    if 'langchain.docstore' not in sys.modules:
        docstore = types.ModuleType('langchain.docstore')
        docstore.__path__ = []
        sys.modules['langchain.docstore'] = docstore
        langchain.docstore = docstore
        
        document = types.ModuleType('langchain.docstore.document')
        document.Document = Document
        sys.modules['langchain.docstore.document'] = document
        docstore.document = document

    # 2. text_splitter
    if 'langchain.text_splitter' not in sys.modules:
        text_splitter = types.ModuleType('langchain.text_splitter')
        text_splitter.RecursiveCharacterTextSplitter = RecursiveCharacterTextSplitter
        sys.modules['langchain.text_splitter'] = text_splitter
        langchain.text_splitter = text_splitter

    # 3. schema
    if 'langchain.schema' not in sys.modules:
        schema = types.ModuleType('langchain.schema')
        schema.Document = Document
        sys.modules['langchain.schema'] = schema
        langchain.schema = schema
    
    print("LangChain compatibility shim (v3) applied for PaddleX.")
except ImportError as e:
    print(f"Warning: LangChain shim failed to initialize: {e}")

import tempfile
from flask import Flask, render_template, request, jsonify, Response, stream_with_context
import json
import io

try:
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A4
except ImportError as e:
    print(f"Warning: Missing reportlab ({e}).")
    canvas = None

try:
    import numpy as np
    import cv2
except ImportError as e:
    print(f"Warning: Missing numpy/cv2 ({e}).")
    np = None
    cv2 = None

try:
    from paddleocr import PaddleOCR
except ImportError as e:
    print(f"Warning: Missing paddleocr ({e}).")
    PaddleOCR = None

try:
    import easyocr
except ImportError as e:
    print(f"Warning: Missing easyocr ({e}).")
    easyocr = None
from concurrent.futures import ThreadPoolExecutor

# LangChain and ChatPDF imports
import fitz
try:
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    from langchain_community.vectorstores import FAISS
    from langchain_google_genai import GoogleGenerativeAIEmbeddings, ChatGoogleGenerativeAI
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_classic.chains.combine_documents import create_stuff_documents_chain
    from langchain_classic.chains import create_retrieval_chain
except ImportError:
    print("Warning: Some LangChain components failed to load.")
from dotenv import load_dotenv

# Env was setup at top
import requests

app = Flask(__name__)

# Supported Languages for PaddleOCR
LANG_MAP = {
    'ch': 'Chinese & English',
    'en': 'English only',
    'korea': 'Korean',
    'japan': 'Japanese',
    'fr': 'French',
    'german': 'German',
    'ru': 'Russian',
    'it': 'Italian',
    'es': 'Spanish'
}

# Simple cache for OCR engines to avoid re-initializing
ocr_engines = {}
if PaddleOCR is not None:
    try:
        ocr_engines['ch'] = PaddleOCR(use_angle_cls=True, lang='ch', ocr_version='PP-OCRv4')
    except Exception as e:
        print(f"Failed to load PaddleOCR model: {e}")

# ChatPDF Globals
vector_store = None
_embeddings = None  # lazy singleton

def get_embeddings():
    """Lazy singleton: creates embeddings only when first needed, with fresh API key."""
    global _embeddings
    if not GOOGLE_API_KEY:
        raise ValueError("GOOGLE_API_KEY environment variable is not set.")
    # Always recreate if key changes, otherwise reuse
    if _embeddings is None:
        _embeddings = GoogleGenerativeAIEmbeddings(
            model="models/gemini-embedding-001", # Verified compatible model
            google_api_key=GOOGLE_API_KEY
        )
    return _embeddings

def get_text_chunks(text):
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    chunks = text_splitter.split_text(text)
    return chunks

def update_vector_store(text_chunks):
    global vector_store
    print(f"DEBUG: update_vector_store called with {len(text_chunks)} chunks.")
    try:
        emb = get_embeddings()  # Lazy-loaded with fresh key
        if vector_store is None:
            print("DEBUG: Initializing new FAISS vector store with Google embeddings...")
            vector_store = FAISS.from_texts(text_chunks, embedding=emb)
            print("DEBUG: Vector store initialized successfully.")
        else:
            print(f"DEBUG: Adding {len(text_chunks)} texts to existing vector store...")
            vector_store.add_texts(text_chunks)
            print("DEBUG: Texts added successfully.")
            
        print(f"DEBUG: First chunk preview: {text_chunks[0][:100]}...")
    except Exception as e:
        print(f"DEBUG: ERROR in update_vector_store: {str(e)}")
        import traceback
        traceback.print_exc()
        raise e

def get_conversational_chain(model_name="gemini-2.0-flash"):
    prompt_template = """
    You are a professional AI Document Assistant. Your primary goal is to answer questions based strictly on the provided document context.
    
    <CONTEXT>
    {context}
    </CONTEXT>

    CRITICAL INSTRUCTIONS:
    1. **Context Focus**: If the user asks a question, look for the answer in the <CONTEXT> above first.
    2. **Citation Requirement**: Whenever you provide information from the context, you MUST append the exact source page number where you found it using the format `[Page X]`. This allows the user to jump directly to the source page. E.g. "The invoice total is $500 [Page 2]."
    3. **Ambiguity Handling**: If the user asks for a 'location', they are looking for an address, city, or place mentioned in the document.
    4. **Tone**: Be professional, helpful, and concise.
    5. **Formatting**: Use Markdown (bold, lists) for clarity.

    USER QUESTION: {input}
    
    YOUR ANSWER:
    """
    key = GOOGLE_API_KEY
    print(f"DEBUG: Initializing LLM with model: {model_name}, key present: {bool(key)}")
    llm = ChatGoogleGenerativeAI(
        model=model_name,
        temperature=0.2,
        google_api_key=key
    )
    prompt = ChatPromptTemplate.from_template(prompt_template)
    chain = create_stuff_documents_chain(llm, prompt)
    return chain

def get_ocr_engine(lang):
    if PaddleOCR is None:
        return None
        
    # Map frontend lang to PaddleOCR lang
    paddle_lang = lang
    if lang == 'korea':
        paddle_lang = 'korean'
        
    if paddle_lang not in ocr_engines:
        print(f"Initializing PaddleOCR for {paddle_lang}...")
        try:
            ocr_engines[paddle_lang] = PaddleOCR(use_angle_cls=True, lang=paddle_lang, ocr_version='PP-OCRv4')
        except Exception as e:
            print(f"Failed to initialize PaddleOCR: {e}")
            return None
    return ocr_engines.get(paddle_lang)

print("Initializing EasyOCR...")
easy_ocr_engines = {}

def get_easyocr_engine(lang):
    if easyocr is None:
        return None
        
    # Map from frontend lang key to EasyOCR lang codes
    lang_map = {
        'ch': ['ch_sim', 'en'],
        'en': ['en'],
        'korea': ['ko', 'en'],
        'japan': ['ja', 'en'],
        'fr': ['fr', 'en'],
        'german': ['de', 'en'],
        'ru': ['ru', 'en'],
        'it': ['it', 'en'],
        'es': ['es', 'en']
    }
    
    easy_langs = lang_map.get(lang, ['en'])
    
    cache_key = '_'.join(easy_langs)
    if cache_key not in easy_ocr_engines:
        print(f"Initializing EasyOCR for {easy_langs}...")
        try:
            easy_ocr_engines[cache_key] = easyocr.Reader(easy_langs)
        except Exception as e:
            print(f"Failed to load EasyOCR model for {easy_langs}: {e}")
            return None
    return easy_ocr_engines.get(cache_key)

# --- Advanced Document Intelligence Helpers ---

def classify_document(image_path):
    """Detect document type using Gemini Vision."""
    try:
        if client is None: return 'general'
        
        import PIL.Image
        with PIL.Image.open(image_path) as img:
            prompt = """
            Analyze this document and categorize it into exactly ONE of the following types:
            - receipt (for store receipts, invoices, bills)
            - id_card (for identity documents, licenses, passports)
            - table (for documents primarily composed of data tables)
            - general (for anything else like letters, book pages, etc.)
            
            Return ONLY the category name.
            """
            response = client.models.generate_content(
                model='gemini-2.0-flash',
                contents=[prompt, img]
            )
            category = response.text.strip().lower()
            # Validation
            if category not in ['receipt', 'id_card', 'table', 'general']:
                return 'general'
            return category
    except Exception as e:
        print(f"Classification error: {e}")
        return 'general'

def create_searchable_pdf(image_path, ocr_results):
    """Overlay OCR text on original image to make it searchable."""
    if canvas is None:
        return None
    
    try:
        from PIL import Image
        with Image.open(image_path) as img:
            img_width, img_height = img.size
            
            # We'll use the image size for the PDF page size
            packet = io.BytesIO()
            can = canvas.Canvas(packet, pagesize=(img_width, img_height))
        
        # 1. Draw the image as background
        can.drawImage(image_path, 0, 0, width=img_width, height=img_height)
        
        # 2. Draw invisible text on top (or semi-transparent for debugging)
        # Note: Standard PaddleOCR results don't always provide accurate bboxes in this simple script version,
        # but if we have them, we use them. For now, we'll place text roughly.
        # If results have bbox info, use it. Otherwise, use linear placement.
        y_pos = img_height - 20
        can.setFont("Helvetica", 10)
        
        for res in ocr_results:
            text = res.get('text', '')
            if not text: continue
            
            # Simple linear fallback if no bbox coords
            # (Better version would use res['bbox'] if PaddleOCR returned it)
            can.setFillColorRGB(0, 0, 0, alpha=0.01) # Near invisible
            can.drawString(10, y_pos, text)
            y_pos -= 15
            if y_pos < 10: break
            
        can.save()
        packet.seek(0)
        return packet.getvalue()
    except Exception as e:
        print(f"PDF creation error: {e}")
        return None

# --- End Helpers ---

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/code')
def code_platform():
    return render_template('code.html')

@app.route('/predict', methods=['POST'])
def predict():
    print(f"DEBUG /predict: Content-Type={request.content_type}")
    print(f"DEBUG /predict: request.files keys={list(request.files.keys())}")
    print(f"DEBUG /predict: request.form keys={list(request.form.keys())}")
    if 'file' not in request.files:
        print("DEBUG /predict: ERROR - 'file' key missing from request.files")
        return jsonify({'error': 'No file uploaded'}), 400
    
    file = request.files['file']
    print(f"DEBUG /predict: file.filename='{file.filename}', file.content_type='{file.content_type}'")
    
    # Handle case where filename is empty (e.g. cropped blob sent without a name)
    if file.filename == '' or file.filename is None:
        # Try to guess extension from content_type
        ct = file.content_type or ''
        ext_map = {'image/jpeg': '.jpg', 'image/jpg': '.jpg', 'image/png': '.png',
                   'image/gif': '.gif', 'image/webp': '.webp', 'image/bmp': '.bmp',
                   'image/tiff': '.tiff', 'application/pdf': '.pdf'}
        guessed_ext = ext_map.get(ct.split(';')[0].strip(), '.png')
        file.filename = f'upload{guessed_ext}'
        print(f"DEBUG /predict: Empty filename fixed to '{file.filename}' based on content_type '{ct}'")


    suffix = os.path.splitext(file.filename)[1].lower()
    auto_classify = request.form.get('auto_classify') == 'true'
    
    try:
        lang = request.form.get('lang', 'ch')
        template = request.form.get('template', 'general')
        
        # Save to temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            file.save(tmp.name)
            tmp_path = tmp.name

        # AUTO-CLASSIFICATION (only for images, not PDFs)
        detected_type = None
        if auto_classify and suffix != '.pdf':
            detected_type = classify_document(tmp_path)
            print(f"Auto-Classification: Detected {detected_type}")
            template = detected_type

        try:
            results = []
            raw_text_list = []
            
            p_engine = get_ocr_engine(lang)
            e_engine = get_easyocr_engine(lang)

            if suffix == '.pdf':
                print(f"Processing PDF {tmp_path} with Parallel Batch strategy...")
                doc = fitz.open(tmp_path)
                num_pages = len(doc)
                
                page_results = [None] * num_pages
                pages_to_ocr = []

                # 1. Quick pass for Direct Text Extraction
                for i in range(num_pages):
                    page = doc.load_page(i)
                    page_text = page.get_text().strip()
                    
                    if len(page_text) > 10:
                        print(f"Page {i}: Direct text found ({len(page_text)} chars).")
                        lines = [line.strip() for line in page_text.split('\n') if line.strip()]
                        page_results[i] = {'type': 'digital', 'lines': lines}
                    else:
                        print(f"Page {i}: Needs OCR.")
                        pages_to_ocr.append(i)

                # 2. Parallel Page Rendering for OCR pages
                if pages_to_ocr:
                    if p_engine is None and e_engine is None:
                        # Fallback to Gemini - use raw bytes (compatible with google-genai 1.x+)
                        print("OCR is disabled. Using Gemini Vision Fallback for PDF pages (bytes mode).")
                        try:
                            if client is None: raise ValueError("Client not initialized")
                            from google.genai import types as genai_types
                            
                            for idx in pages_to_ocr:
                                page = doc.load_page(idx)
                                zoom = 200 / 72
                                mat = fitz.Matrix(zoom, zoom)
                                pix = page.get_pixmap(matrix=mat)
                                img_path = f"{tmp_path}_page_{idx}.png"
                                pix.save(img_path)
                                
                                try:
                                    with open(img_path, 'rb') as img_f:
                                        img_bytes = img_f.read()
                                    response = client.models.generate_content(
                                        model='gemini-2.0-flash',
                                        contents=[
                                            "Extract all the text from this image exactly as written. Return only the extracted text. If no text, return empty string.",
                                            genai_types.Part.from_bytes(data=img_bytes, mime_type='image/png')
                                        ]
                                    )
                                    text_val = response.text.strip()
                                    texts_out = []
                                    if text_val:
                                        for line in text_val.split('\n'):
                                            if line.strip():
                                                texts_out.append({'text': line.strip(), 'score': 1.0})
                                    page_results[idx] = {'type': 'ocr', 'content': texts_out}
                                except Exception as e:
                                    print(f"Gemini API error on page {idx}: {e}")
                                
                                if os.path.exists(img_path):
                                    os.remove(img_path)
                        except Exception as e:
                            print(f"Gemini Init Error: {e}")
                    else:
                        def render_page(idx):
                            page = doc.load_page(idx)
                            zoom = 200 / 72
                            mat = fitz.Matrix(zoom, zoom)
                            pix = page.get_pixmap(matrix=mat)
                            img_path = f"{tmp_path}_page_{idx}.png"
                            pix.save(img_path)
                            return idx, img_path

                        print(f"Rendering {len(pages_to_ocr)} pages in parallel...")
                        with ThreadPoolExecutor() as executor:
                            render_jobs = list(executor.map(render_page, pages_to_ocr))
                        
                        # 3. Batch OCR Processing
                        ocr_img_paths = [path for idx, path in render_jobs]
                        print(f"Running Batch OCR on {len(ocr_img_paths)} images...")
                        
                        batch_res = p_engine.predict(input=ocr_img_paths)
                        
                        for (idx, img_path), ocr_result in zip(render_jobs, batch_res):
                            texts_out = []
                            res_data = ocr_result.get('res', {})
                            texts = res_data.get('rec_texts', [])
                            scores = res_data.get('rec_scores', [])
                            for t, s in zip(texts, scores):
                                text_val = str(t).strip()
                                if text_val:
                                    texts_out.append({'text': text_val, 'score': float(s)})
                            
                            page_results[idx] = {'type': 'ocr', 'content': texts_out}
                            
                            # Cleanup
                            if os.path.exists(img_path):
                                os.remove(img_path)

                # 4. Construct Final Results list in order
                for i, res in enumerate(page_results):
                    if not res: continue
                    
                    results.append({
                        'text': f"--- Page {i+1} {'(OCR)' if res['type'] == 'ocr' else ''} ---",
                        'score': 1.0,
                        'engine': 'System'
                    })
                    
                    if res['type'] == 'digital':
                        for line in res['lines']:
                            results.append({'text': line, 'score': 1.0, 'engine': 'Digital'})
                            raw_text_list.append(line)
                    else:
                        for item in res['content']:
                            results.append({'text': item['text'], 'score': item['score'], 'engine': 'Paddle'})
                            raw_text_list.append(item['text'])

                doc.close()
            else:
                # Standard Image Processing
                
                # 1. Try OCR.space API first
                ocr_space_success = False
                print(f"Running OCR.space on image {tmp_path}...")
                try:
                    
                    # Language mapping from Paddle OCR lang to OCR space lang
                    # eng is default
                    ocr_space_lang = 'eng'
                    if lang == 'ch': ocr_space_lang = 'chs'
                    elif lang == 'korea': ocr_space_lang = 'kor'
                    elif lang == 'japan': ocr_space_lang = 'jpn'
                    elif lang == 'fr': ocr_space_lang = 'fre'
                    elif lang == 'german': ocr_space_lang = 'ger'
                    elif lang == 'ru': ocr_space_lang = 'rus'
                    elif lang == 'it': ocr_space_lang = 'ita'
                    elif lang == 'es': ocr_space_lang = 'spa'
                    
                    with open('ocr-key.txt', 'r') as key_file:
                        ocr_key = key_file.read().strip()
                except Exception:
                    ocr_key = 'K86601982188957' # Fallback to provided key
                    
                try:
                    payload = {'apikey': ocr_key, 'language': ocr_space_lang, 'OCREngine': '2'}
                    with open(tmp_path, 'rb') as f:
                        r = requests.post('https://api.ocr.space/parse/image', files={tmp_path: f}, data=payload)
                        ocr_space_res = r.json()
                        
                        if not ocr_space_res.get('IsErroredOnProcessing', True):
                            for parsed_result in ocr_space_res.get('ParsedResults', []):
                                text_val = parsed_result.get('ParsedText', '').strip()
                                if text_val:
                                    ocr_space_success = True
                                    for line in text_val.split('\n'):
                                        line = line.strip()
                                        if line and line not in raw_text_list:
                                            results.append({'text': line, 'score': 1.0, 'engine': 'OCR.space'})
                                            raw_text_list.append(line)
                            if ocr_space_success:
                                print("Successfully completed OCR with OCR.space.")
                        else:
                            print(f"OCR.space error message: {ocr_space_res.get('ErrorMessage')}")
                except Exception as e:
                    print(f"OCR.space request exception: {e}")
                    
                # 2. Proceed to existing OCR options if OCR.space failed
                if not ocr_space_success:
                    if p_engine is None and e_engine is None:
                        print(f"Running Gemini Vision Fallback OCR on image {tmp_path} (bytes mode)...")
                        try:
                            if client is None: raise ValueError("Client not initialized")
                            from google.genai import types as genai_types
                            
                            # Determine MIME type from extension
                            ext = suffix.lstrip('.').lower() if suffix else 'png'
                            mime_map = {'jpg': 'image/jpeg', 'jpeg': 'image/jpeg',
                                        'png': 'image/png', 'bmp': 'image/bmp',
                                        'gif': 'image/gif', 'webp': 'image/webp',
                                        'tiff': 'image/tiff', 'tif': 'image/tiff'}
                            mime_type = mime_map.get(ext, 'image/png')
                            
                            with open(tmp_path, 'rb') as img_f:
                                img_bytes = img_f.read()
                            
                            response = client.models.generate_content(
                                model='gemini-2.0-flash',
                                contents=[
                                    "Extract all the text from this image exactly as written. Return only the extracted text without any markdown or formatting. If there is no text, return an empty string.",
                                    genai_types.Part.from_bytes(data=img_bytes, mime_type=mime_type)
                                ]
                            )
                            text_val = response.text.strip()
                            if text_val:
                                for line in text_val.split('\n'):
                                    line = line.strip()
                                    if line:
                                        results.append({'text': line, 'score': 1.0, 'engine': 'Gemini API'})
                                        raw_text_list.append(line)
                            print(f"Gemini Vision: extracted {len(raw_text_list)} lines.")
                        except Exception as e:
                            print(f"Gemini Vision fallback error: {e}")
                            import traceback; traceback.print_exc()
                            # Don't abort — return empty results so the user sees the error in UI
                            results.append({'text': f'[Gemini OCR error: {str(e)}]', 'score': 0.0, 'engine': 'Error'})
                    else:
                        print(f"Running Dual-Engine OCR on image {tmp_path} ({lang})...")
                    
                    # PaddleOCR
                    if p_engine is not None:
                        paddle_res = p_engine.predict(input=tmp_path)
                        for page_res in paddle_res:
                            res_data = page_res.get('res', {})
                            texts = res_data.get('rec_texts', [])
                            scores = res_data.get('rec_scores', [])
                            for t, s in zip(texts, scores):
                                text_val = str(t).strip()
                                if text_val:
                                    results.append({'text': text_val, 'score': float(s), 'engine': 'Paddle'})
                                    raw_text_list.append(text_val)
                                    
                    # EasyOCR fallback (only for images)
                    if e_engine is not None:
                        try:
                            easy_res = e_engine.readtext(tmp_path)
                            for (bbox, text, prob) in easy_res:
                                text_val = str(text).strip()
                                if text_val and text_val not in raw_text_list:
                                    results.append({'text': text_val, 'score': float(prob), 'engine': 'EasyOCR'})
                                    raw_text_list.append(text_val)
                        except Exception as e:
                            print(f"EasyOCR error: {e}")
            return jsonify({
                'success': True,
                'results': results,
                'raw_text': "\n".join(raw_text_list),
                'detected_type': detected_type
            })

        finally:
            # Index text for Chat if results were found
            if results:
                try:
                    chunks_to_add = []
                    current_page = 1
                    current_page_text = []
                    
                    for r in results:
                        text_val = r.get('text', '')
                        if text_val.startswith("--- Page ") and "---" in text_val[9:]:
                            if current_page_text:
                                text_to_chunk = "\n".join(current_page_text)
                                chunks = get_text_chunks(text_to_chunk)
                                chunks_to_add.extend([f"[Page {current_page}] {c}" for c in chunks])
                                current_page_text = []
                            try:
                                current_page = int(text_val.split("Page ")[1].split(" ")[0])
                            except:
                                current_page += 1
                        else:
                            current_page_text.append(text_val)
                            
                    if current_page_text:
                        text_to_chunk = "\n".join(current_page_text)
                        chunks = get_text_chunks(text_to_chunk)
                        chunks_to_add.extend([f"[Page {current_page}] {c}" for c in chunks])
                        
                    print(f"DEBUG: Total raw text length for indexing chunks: {len(chunks_to_add)}")
                    if chunks_to_add:
                        update_vector_store(chunks_to_add)
                        print(f"Indexed {len(chunks_to_add)} chunks into vector store.")
                    else:
                        print("DEBUG: No chunks generated from text.")
                except Exception as e:
                    print(f"Vector indexing error: {e}")
                    import traceback
                    traceback.print_exc()

            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/refine', methods=['POST'])
def refine():
    data = request.json
    text = data.get('text', '')
    template = data.get('template', 'general') # general, receipt, id_card, table
    
    if not text:
        return jsonify({'error': 'No text provided'}), 400

    try:
        if client is None: return jsonify({'error': 'Gemini Client not initialized'}), 500
        
        model_name = 'gemini-2.0-flash'
        
        templates = {
            'general': "clean it up, fix potential OCR errors, and structure it into a clear, professional Markdown summary.",
            'receipt': "structure this as a professional receipt summary. Identify Store Name, Date, Items with Prices, Subtotal, Tax, and Total. Use a Markdown table for items.",
            'id_card': "extract and verify information from this identity document. List Full Name, ID Number, DOB, Expiry, and Address clearly.",
            'table': "reconstruct this text as an organized Markdown table. Ensure columns are correctly aligned based on the content."
        }

        instructions = templates.get(template, templates['general'])
        
        if template == 'table':
            prompt = f"""
            Analyze the following raw OCR text which represents a table. 
            Reconstruct it as a clean, comma-separated CSV format. 
            Ensure each row is on a new line and columns are properly aligned.
            Return ONLY the CSV data without any markdown code blocks or additional text.
            
            Raw Text: {text}
            """
        else:
            prompt = f"""
            Below is raw text extracted from an image via Dual-Engine OCR (Paddle + EasyOCR). 
            Please {instructions}
            
            Raw Text: {text}
            
            Summary:
            """
        
        response = client.models.generate_content(model=model_name, contents=prompt)
        
        if not response or not response.text:
             return jsonify({'error': 'Empty response from Gemini'}), 500

        return jsonify({
            'success': True,
            'refined_text': response.text,
            'model_used': model_name
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/translate', methods=['POST'])
def translate():
    data = request.json
    text = data.get('text', '')
    target_lang = data.get('target_lang', 'English')
    
    if not text:
        return jsonify({'error': 'No text provided'}), 400

    try:
        lang_map = {
            'English': 'en',
            'Hindi': 'hi',
            'French': 'fr',
            'Spanish': 'es',
            'German': 'de'
        }
        target_code = lang_map.get(target_lang, 'en')
        
        try:
            from deep_translator import GoogleTranslator
            # Google Translator 5000 character limit workaround
            if len(text) > 4950:
                text = text[:4950] + "..."
            
            translated = GoogleTranslator(source='auto', target=target_code).translate(text)
            return jsonify({
                'success': True,
                'translated_text': translated
            })
        except Exception as dt_e:
            print(f"deep-translator error: {dt_e}, falling back to Gemini REST API...")
            api_key = GOOGLE_API_KEY
            if not api_key: return jsonify({'error': 'Free translation failed and GOOGLE_API_KEY not initialized. Error: ' + str(dt_e)}), 500
            
            prompt = f"Translate the following text into {target_lang}. Preserve the original formatting and structure as much as possible. Return only the translated text.\n\nText: {text}"
            
            headers = {'Content-Type': 'application/json', 'X-goog-api-key': api_key}
            payload = {"contents": [{"parts": [{"text": prompt}]}]}
            url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent"
            
            try:
                response = requests.post(url, headers=headers, json=payload)
                response_data = response.json()
                if 'error' in response_data:
                    return jsonify({'error': f"Gemini API Error: {response_data['error'].get('message', 'Unknown Error')}"}), 500
                
                translated = ""
                candidates = response_data.get('candidates', [])
                if candidates and candidates[0].get('content', {}).get('parts', []):
                    translated = candidates[0]['content']['parts'][0].get('text', '')
                
                return jsonify({
                    'success': True,
                    'translated_text': translated.strip()
                })
            except Exception as gemini_e:
                return jsonify({'error': f'Translation failed. Error: {str(gemini_e)}'}), 500
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/chat', methods=['POST'])
def chat():
    global vector_store
    data = request.json
    user_question = data.get('question', '')
    model_name = data.get('model', 'gemini-2.0-flash')
    
    print(f"DEBUG: Received chat request - Question: '{user_question}', Model: '{model_name}'")

    if not user_question:
        return jsonify({'error': 'No question provided'}), 400
    
    if vector_store is None:
        # Fallback to general chat if no document is indexed
        def generate():
            try:
                if client is None: yield f"data: {json.dumps({'error': 'Client not initialized'})}\n\n"; return
                
                prompt = f"You are a helpful AI assistant integrated into PaddleOCR AI Ultra, an advanced OCR and document analysis tool. Be concise and professional.\n\nUser: {user_question}\n\nAssistant:"
                for chunk in client.models.generate_content_stream(
                    model=model_name,
                    contents=prompt,
                    config={'temperature': 0.7}
                ):
                    if chunk.text:
                        yield f"data: {json.dumps({'chunk': chunk.text})}\n\n"
            except Exception as e:
                yield f"data: {json.dumps({'error': str(e)})}\n\n"
        return Response(stream_with_context(generate()), mimetype='text/event-stream')

    try:
        retriever = vector_store.as_retriever()
        chain = get_conversational_chain(model_name)
        retrieval_chain = create_retrieval_chain(retriever, chain)
        
        print(f"DEBUG: Invoking retrieval chain for: '{user_question}'")
        
        def generate():
            try:
                for chunk in retrieval_chain.stream({'input': user_question}):
                    if 'answer' in chunk:
                        yield f"data: {json.dumps({'chunk': chunk['answer']})}\n\n"
            except Exception as e:
                import traceback
                traceback.print_exc()
                yield f"data: {json.dumps({'error': str(e)})}\n\n"
                
        return Response(stream_with_context(generate()), mimetype='text/event-stream')
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/export_pdf', methods=['POST'])
def export_pdf():
    data = request.json
    results = data.get('results', [])
    # Since we don't store the file on the server between requests in this simple app,
    # we'd need to re-upload it or store it in a cache. 
    # For a "premium" experience, let's assume we can generate a basic text PDF 
    # if image is not accessible, or better, we'd need the image path.
    # To keep it simple but functional, we'll return a basic text PDF if no image.
    
    if not results:
        return jsonify({'error': 'No results to export'}), 400

    try:
        packet = io.BytesIO()
        can = canvas.Canvas(packet, pagesize=A4)
        width, height = A4
        y = height - 50
        can.setFont("Helvetica-Bold", 16)
        can.drawString(50, y, "OCR Extraction Results")
        can.setFont("Helvetica", 10)
        y -= 30
        
        for res in results:
            if not res: continue
            text = res if isinstance(res, str) else res.get('text', '')
            if not text: continue
            
            # Limit characters per line to avoid crashing
            text = text[:100]
            try:
                can.drawString(50, y, text)
                y -= 15
            except Exception:
                # Skip characters that reportlab can't handle
                continue
                
            if y < 50:
                can.showPage()
                y = height - 50
                
        can.save()
        packet.seek(0)
        
        return Response(
            packet.getvalue(),
            mimetype="application/pdf",
            headers={"Content-Disposition": "attachment;filename=ocr_result.pdf"}
        )
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/export_handwritten', methods=['POST'])
def export_handwritten():
    data = request.json
    results = data.get('results', [])
    
    if not results:
        return jsonify({'error': 'No results to export'}), 400

    try:
        import io
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        
        # segoesc.ttf is a built-in cursive handwritten font on Windows
        font_path = r'C:\Windows\Fonts\segoesc.ttf'
        if os.path.exists(font_path):
            pdfmetrics.registerFont(TTFont('SegoeScript', font_path))
            font_name = 'SegoeScript'
        else:
            font_name = 'Helvetica' # Fallback
        
        packet = io.BytesIO()
        can = canvas.Canvas(packet, pagesize=A4)
        width, height = A4
        y = height - 50
        can.setFont("Helvetica-Bold", 16)
        can.drawString(50, y, "Handwritten OCR Export")
        y -= 40
        
        can.setFont(font_name, 14)
        
        for res in results:
            if not res: continue
            raw_text = res if isinstance(res, str) else res.get('text', '')
            if not raw_text: continue
            
            for line in raw_text.split('\n'):
                line = line.strip()
                if not line: continue
                # Limit characters per line to avoid crashing
                while len(line) > 0:
                    chunk = line[:80]
                    line = line[80:]
                    try:
                        can.drawString(50, y, chunk)
                        y -= 25 # wider line spacing for handwriting
                    except Exception:
                        pass
                        
                    if y < 50:
                        can.showPage()
                        can.setFont(font_name, 14)
                        y = height - 50
                
        can.save()
        packet.seek(0)
        
        return Response(
            packet.getvalue(),
            mimetype="application/pdf",
            headers={"Content-Disposition": "attachment;filename=handwritten_export.pdf"}
        )
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/reset_chat', methods=['POST'])
def reset_chat():
    global vector_store
    vector_store = None
    return jsonify({'success': True, 'message': 'Chat history and vector store reset.'})

@app.route('/translate_code', methods=['POST'])
def translate_code():
    data = request.json
    code = data.get('code', '')
    source_lang = data.get('source_lang', 'Python')
    target_lang = data.get('target_lang', 'JavaScript')

    if not code:
        return jsonify({'error': 'No source code provided for translation.'})

    api_key = GOOGLE_API_KEY
    if not api_key:
        return jsonify({'error': 'GOOGLE_API_KEY is not configured.'})

    try:
        prompt = f"""
        You are an expert software developer and compiler. Translate the following {source_lang} source code into perfectly functioning idiomatic {target_lang} code.
        
        Requirements:
        1. Only output the translated code.
        2. Do not include markdown blocks (like ```java ).
        3. Do not include conversational text or explanations.
        
        {source_lang} Code to Translate:
        {code}
        """
        
        headers = {'Content-Type': 'application/json', 'X-goog-api-key': api_key}
        payload = {"contents": [{"parts": [{"text": prompt}]}]}
        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent"
        
        response = requests.post(url, headers=headers, json=payload)
        response_data = response.json()
        if 'error' in response_data:
            return jsonify({'error': f"Gemini API Error: {response_data['error'].get('message', 'Unknown Error')}"})
            
        translated_output = ""
        candidates = response_data.get('candidates', [])
        if candidates and candidates[0].get('content', {}).get('parts', []):
            translated_output = candidates[0]['content']['parts'][0].get('text', '')
            
        translated_output = translated_output.strip()
        
        # Remove markdown ticks if Gemini included them despite instructions
        if translated_output.startswith("```"):
            translated_output = translated_output.split("\n", 1)[-1]
            if translated_output.endswith("```"):
                translated_output = translated_output[:-3]
        elif translated_output.endswith("\n```"):
             translated_output = translated_output[:-4]
        
        return jsonify({'translated_code': translated_output.strip()})

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)})

@app.route('/generate_code', methods=['POST'])
def generate_code():
    data = request.json
    prompt_text = data.get('prompt', '')
    language = data.get('language', 'Python')

    if not prompt_text:
        return jsonify({'error': 'No prompt provided.'})

    try:
        api_key = GOOGLE_API_KEY
        if not api_key:
            return jsonify({'error': 'GOOGLE_API_KEY is not configured.'})

        headers = {
            'Content-Type': 'application/json',
            'X-goog-api-key': api_key
        }
        
        full_prompt = f"You are an expert developer. Write the following code in {language}. Provide ONLY the raw code without any markdown formatting or explanations.\n\nDescription: {prompt_text}"
        
        payload = {
            "contents": [
                {
                    "parts": [
                        {
                            "text": full_prompt
                        }
                    ]
                }
            ]
        }
        
        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent"
        response = requests.post(url, headers=headers, json=payload)
        response_data = response.json()
        
        if 'error' in response_data:
            return jsonify({'error': response_data['error'].get('message', 'Unknown API Error')})
            
        generated_code = ""
        candidates = response_data.get('candidates', [])
        if candidates and candidates[0].get('content', {}).get('parts', []):
            generated_code = candidates[0]['content']['parts'][0].get('text', '')
            
        # Clean up markdown ticks if Gemini included them
        generated_code = generated_code.strip()
        if generated_code.startswith("```"):
            generated_code = generated_code.split("\n", 1)[-1]
            if generated_code.endswith("```"):
                generated_code = generated_code[:-3]
        elif generated_code.endswith("\n```"):
             generated_code = generated_code[:-4]
                
        return jsonify({'generated_code': generated_code.strip()})

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)})

@app.route('/detect_ai', methods=['POST'])
def detect_ai():
    data = request.json
    text = data.get('text', '')
    
    if not text:
        return jsonify({'error': 'No text provided'}), 400

    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent?key={GOOGLE_API_KEY}"
        headers = {'Content-Type': 'application/json'}
        
        prompt_content = f"""
        Analyze the following text and determine the probability that it was generated by an AI model.
        Return ONLY a single number between 0 and 100.
        
        Text:
        {text[:3000]}
        """
        
        payload = {
            "contents": [{"parts": [{"text": prompt_content}]}],
            "generationConfig": {"temperature": 0.1}
        }
        
        response = requests.post(url, headers=headers, json=payload)
        res_data = response.json()
        
        if 'error' in res_data:
            return jsonify({'error': res_data['error'].get('message', 'Unknown API Error')}), 500
            
        ai_text = ""
        candidates = res_data.get('candidates', [])
        if candidates and candidates[0].get('content', {}).get('parts', []):
            ai_text = candidates[0]['content']['parts'][0].get('text', '')
            
        import re
        match = re.search(r'\d+', ai_text)
        if match:
            score = int(match.group())
            return jsonify({'success': True, 'ai_percentage': min(100, max(0, score))})
        else:
            return jsonify({'error': 'Could not parse response'}), 500

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/ai_writer', methods=['POST'])
def ai_writer():
    data = request.json
    prompt_text = data.get('prompt', '')
    
    if not prompt_text:
        return jsonify({'error': 'No prompt provided'}), 400

    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent?key={GOOGLE_API_KEY}"
        headers = {'Content-Type': 'application/json'}
        payload = {
            "contents": [{"parts": [{"text": prompt_text}]}],
            "generationConfig": {"temperature": 0.7}
        }
        
        response = requests.post(url, headers=headers, json=payload)
        res_data = response.json()
        
        if 'error' in res_data:
            return jsonify({'error': res_data['error'].get('message', 'Unknown API Error')}), 500
            
        generated_text = ""
        candidates = res_data.get('candidates', [])
        if candidates and candidates[0].get('content', {}).get('parts', []):
            generated_text = candidates[0]['content']['parts'][0].get('text', '')
            
        return jsonify({'success': True, 'generated_text': generated_text})

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/generate_questions', methods=['POST'])
def generate_questions():
    data = request.json
    text = data.get('text', '')
    exclude_list = data.get('exclude', [])
    
    if not text:
        return jsonify({'error': 'No text provided'}), 400

    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent?key={GOOGLE_API_KEY}"
        headers = {'Content-Type': 'application/json'}
        
        exclude_str = ""
        if exclude_list:
            exclude_str = f"\n\nCRITICAL: DO NOT generate any of these existing questions: {json.dumps(exclude_list)}"
        
        prompt = f"""
        Based on the following text extracted from a document, generate 5 interesting and relevant questions that a user might want to ask about this specific content.
        
        Return ONLY a JSON list of strings, nothing else.{exclude_str}
        
        Text:
        {text[:5000]}
        """
        
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.8, "response_mime_type": "application/json"}
        }
        
        response = requests.post(url, headers=headers, json=payload)
        res_data = response.json()
        
        if 'error' in res_data:
            return jsonify({'success': True, 'questions': [
                "Summarize this document",
                "What are the key dates?",
                "Who is involved?",
                "What are the action items?",
                "Tell me more details"
            ]})
            
        questions_text = ""
        candidates = res_data.get('candidates', [])
        if candidates and candidates[0].get('content', {}).get('parts', []):
            questions_text = candidates[0]['content']['parts'][0].get('text', '')
            
        try:
            questions = json.loads(questions_text)
            # Extra filter just in case
            filtered_questions = [q for q in questions if q not in exclude_list]
            return jsonify({'success': True, 'questions': filtered_questions})
        except:
            return jsonify({'success': True, 'questions': ["Summarize key points", "List important details"]})

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/extract_text', methods=['POST'])
def extract_text():
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    suffix = os.path.splitext(file.filename)[1].lower()
    
    try:
        if suffix == '.txt':
            text = file.read().decode('utf-8', errors='ignore')
            return jsonify({'success': True, 'text': text})
        elif suffix == '.pdf':
            with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as tmp:
                file.save(tmp.name)
                tmp_path = tmp.name
            
            try:
                doc = fitz.open(tmp_path)
                full_text = ""
                for page in doc:
                    full_text += page.get_text() + "\n"
                doc.close()
                return jsonify({'success': True, 'text': full_text.strip()})
            finally:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
        else:
            return jsonify({'error': 'Unsupported file type. Please upload a .txt or .pdf file.'}), 400
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    os.makedirs('templates', exist_ok=True)
    os.makedirs('static/css', exist_ok=True)
    os.makedirs('static/js', exist_ok=True)
    
    print("Starting Multi-Engine OCR Web UI...")
    app.run(debug=False, port=5000)
