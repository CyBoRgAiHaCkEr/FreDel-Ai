import streamlit as st
import sqlite3
import base64
import os
import io
import csv
import json
import zipfile
from groq import Groq
from pypdf import PdfReader
import docx

# Optional parsers with graceful fallbacks
try:
    import openpyxl
except ImportError:
    openpyxl = None

try:
    from pptx import Presentation
except ImportError:
    Presentation = None

# --- 1. CORE CONFIG ---
st.set_page_config(
    page_title="FreDèlAi | L'Assistant Français",
    layout="wide",
    page_icon="🇫🇷",
    initial_sidebar_state="expanded"
)

# Models from your specific Groq list
MODEL_TEXT = "openai/gpt-oss-120b"
MODEL_VISION = "qwen/qwen3.8-27b"
DB_PATH = "permanent_brain.db"

IMAGE_EXTS = {"png", "jpg", "jpeg", "webp", "gif", "bmp", "tiff", "tif"}
TEXT_EXTS = {
    "txt", "md", "markdown", "rst", "log", "rtf",
    "json", "jsonl", "yaml", "yml", "xml", "html", "htm",
    "py", "js", "ts", "java", "c", "cpp", "cs", "go", "rb", "php", "sql", "sh", "tex"
}
SUPPORTED_EXTS = sorted(list(
    IMAGE_EXTS | TEXT_EXTS | {"pdf", "docx", "doc", "xlsx", "xls", "csv", "tsv", "pptx", "ppt", "zip"}
))

# --- 2. FRENCH EDITORIAL THEME (CSS — QUADRUPLE-CHECKED CONTRAST) ---
def apply_french_theme():
    st.markdown("""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,600;0,700;1,400&family=Plus+Jakarta+Sans:wght@400;500;600&display=swap');

        /* 1. Top Streamlit Header & Toolbar */
        header[data-testid="stHeader"],
        [data-testid="stToolbar"],
        [data-testid="stDecoration"] {
            background-color: #FAF8F5 !important;
            color: #1C2541 !important;
        }
        header[data-testid="stHeader"] button,
        header[data-testid="stHeader"] span,
        header[data-testid="stHeader"] svg {
            color: #1C2541 !important;
            fill: #1C2541 !important;
        }

        /* 2. Main Canvas - Warm Parisian Café Cream */
        .stApp,
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"] {
            background-color: #FAF8F5 !important;
            color: #1C2541 !important;
            font-family: 'Plus Jakarta Sans', sans-serif;
        }

        /* General Text & Inline Code */
        .stMarkdown, .stMarkdown p, .stMarkdown li, .stMarkdown span, label, .stCaption {
            color: #1C2541 !important;
        }
        code {
            background-color: #EFECE6 !important;
            color: #B81D24 !important;
            padding: 0.15rem 0.4rem !important;
            border-radius: 5px !important;
            font-weight: 500 !important;
        }
        pre, pre code {
            background-color: #F4F1EA !important;
            color: #1C2541 !important;
        }

        /* 3. Top French Tricolore Ribbon */
        .tricolore-bar {
            height: 6px;
            width: 100%;
            background: linear-gradient(90deg, #002395 33.33%, #FFFFFF 33.33%, #FFFFFF 66.66%, #ED2939 66.66%);
            border: 1px solid #E2DDD2;
            border-radius: 4px;
            margin-bottom: 1.2rem;
            box-shadow: 0 1px 3px rgba(0,0,0,0.06);
        }

        /* 4. Header Card */
        .french-header {
            background-color: #FFFFFF !important;
            border: 1px solid #E2DBD0 !important;
            border-radius: 16px;
            padding: 1.5rem 2rem;
            margin-bottom: 1.5rem;
            box-shadow: 0 4px 14px rgba(28, 37, 65, 0.04);
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .french-title {
            font-family: 'Playfair Display', serif;
            font-size: 2.2rem;
            font-weight: 700;
            color: #002395 !important;
            margin: 0;
            letter-spacing: -0.5px;
        }
        .french-subtitle {
            font-size: 0.95rem;
            color: #4A5568 !important;
            margin: 0.25rem 0 0 0;
            font-style: italic;
        }
        .brand-badge {
            background-color: #F4F1EA !important;
            color: #002395 !important;
            border: 1px solid #D5CCB8 !important;
            padding: 0.45rem 1rem;
            border-radius: 999px;
            font-size: 0.85rem;
            font-weight: 600;
        }

        /* 5. Sidebar Styling */
        [data-testid="stSidebar"],
        [data-testid="stSidebar"] > div {
            background-color: #F3EFEA !important;
            border-right: 1px solid #E2DBD0 !important;
        }
        [data-testid="stSidebar"] h1,
        [data-testid="stSidebar"] h2,
        [data-testid="stSidebar"] h3 {
            font-family: 'Playfair Display', serif;
            color: #002395 !important;
        }
        [data-testid="stSidebar"] p,
        [data-testid="stSidebar"] span,
        [data-testid="stSidebar"] li,
        [data-testid="stSidebar"] label,
        [data-testid="stSidebar"] small {
            color: #1C2541 !important;
        }
        [data-testid="stSidebarCollapseButton"] button,
        [data-testid="collapsedControl"] button {
            background-color: #FFFFFF !important;
            color: #002395 !important;
            border: 1px solid #D5CCB8 !important;
        }
        [data-testid="stSidebarCollapseButton"] svg,
        [data-testid="collapsedControl"] svg {
            fill: #002395 !important;
            color: #002395 !important;
        }

        /* 6. Metric Card in Sidebar */
        [data-testid="stMetric"] {
            background-color: #FFFFFF !important;
            padding: 1rem;
            border-radius: 12px;
            border: 1px solid #DCD4C6 !important;
            box-shadow: 0 2px 6px rgba(0,0,0,0.03);
        }
        [data-testid="stMetricValue"],
        [data-testid="stMetricValue"] * {
            color: #002395 !important;
        }
        [data-testid="stMetricLabel"],
        [data-testid="stMetricLabel"] * {
            color: #4A5568 !important;
        }

        /* 7. Quick Action & Standard Buttons */
        .stButton > button,
        [data-testid="baseButton-secondary"],
        [data-testid="baseButton-primary"] {
            background-color: #FFFFFF !important;
            color: #002395 !important;
            border: 1px solid #C8BFA8 !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
            transition: all 0.2s ease;
        }
        .stButton > button *,
        [data-testid="baseButton-secondary"] *,
        [data-testid="baseButton-primary"] * {
            color: #002395 !important;
        }
        .stButton > button:hover,
        [data-testid="baseButton-secondary"]:hover,
        [data-testid="baseButton-primary"]:hover {
            background-color: #002395 !important;
            color: #FFFFFF !important;
            border-color: #002395 !important;
        }
        .stButton > button:hover *,
        [data-testid="baseButton-secondary"]:hover *,
        [data-testid="baseButton-primary"]:hover * {
            color: #FFFFFF !important;
        }

        /* 8. Alerts / Info / Success / Error Banners (Fixes invisible welcome text) */
        [data-testid="stAlert"],
        [data-testid="stNotification"],
        .stAlert {
            background-color: #EBF2FC !important;
            border: 1px solid #B8CCF0 !important;
            border-left: 5px solid #002395 !important;
            border-radius: 12px !important;
            color: #0F295A !important;
        }
        [data-testid="stAlert"] p,
        [data-testid="stAlert"] span,
        [data-testid="stAlert"] div,
        [data-testid="stAlert"] strong,
        [data-testid="stAlert"] b,
        [data-testid="stAlert"] em,
        [data-testid="stAlert"] li,
        [data-testid="stNotification"] p,
        [data-testid="stNotification"] span,
        [data-testid="stNotification"] div {
            color: #0F295A !important;
        }
        [data-testid="stAlert"] code {
            background-color: #FFFFFF !important;
            color: #002395 !important;
            border: 1px solid #C5D6F5 !important;
        }
        [data-testid="stAlert"] svg,
        [data-testid="stNotification"] svg {
            fill: #002395 !important;
            color: #002395 !important;
        }

        /* 9. Expander & File Uploader Dropzone */
        [data-testid="stExpander"] {
            background-color: #FFFFFF !important;
            border: 1px solid #DCD4C6 !important;
            border-radius: 14px !important;
        }
        [data-testid="stExpander"] summary,
        [data-testid="stExpander"] summary *,
        [data-testid="stExpanderDetails"] {
            background-color: #FFFFFF !important;
            color: #1C2541 !important;
        }
        [data-testid="stExpander"] summary svg {
            fill: #002395 !important;
            color: #002395 !important;
        }
        [data-testid="stFileUploader"],
        [data-testid="stFileUploader"] > div,
        [data-testid="stFileUploaderDropzone"],
        [data-testid="stFileUploader"] section {
            background-color: #F7F4EE !important;
            color: #1C2541 !important;
            border-radius: 12px !important;
        }
        [data-testid="stFileUploaderDropzone"],
        [data-testid="stFileUploader"] section {
            border: 1.5px dashed #9E9585 !important;
            padding: 1rem !important;
        }
        [data-testid="stFileUploaderDropzone"] div,
        [data-testid="stFileUploaderDropzone"] span,
        [data-testid="stFileUploaderDropzone"] small,
        [data-testid="stFileUploaderDropzone"] p,
        [data-testid="stFileUploader"] section div,
        [data-testid="stFileUploader"] section span,
        [data-testid="stFileUploader"] section small,
        [data-testid="stFileUploader"] section p {
            color: #1C2541 !important;
        }
        [data-testid="stFileUploaderDropzone"] svg,
        [data-testid="stFileUploader"] section svg {
            fill: #002395 !important;
            color: #002395 !important;
        }
        [data-testid="stFileUploaderDropzone"] button,
        [data-testid="stFileUploader"] section button {
            background-color: #FFFFFF !important;
            color: #002395 !important;
            border: 1px solid #002395 !important;
            border-radius: 8px !important;
            font-weight: 600 !important;
        }
        [data-testid="stFileUploaderDropzone"] button *,
        [data-testid="stFileUploader"] section button * {
            color: #002395 !important;
        }
        [data-testid="stFileUploaderDropzone"] button:hover,
        [data-testid="stFileUploader"] section button:hover {
            background-color: #002395 !important;
            color: #FFFFFF !important;
        }
        [data-testid="stFileUploaderDropzone"] button:hover *,
        [data-testid="stFileUploader"] section button:hover * {
            color: #FFFFFF !important;
        }
        [data-testid="stFileUploaderFile"],
        [data-testid="stFileUploaderFile"] * {
            background-color: #FFFFFF !important;
            color: #1C2541 !important;
        }
        [data-testid="stFileUploaderFile"] button svg {
            fill: #ED2939 !important;
            color: #ED2939 !important;
        }

        /* 10. Chat Bubbles & Tables */
        [data-testid="stChatMessage"] {
            background-color: #FFFFFF !important;
            border: 1px solid #E2DBD0 !important;
            border-radius: 14px;
            padding: 1rem 1.25rem;
            margin-bottom: 0.85rem;
            box-shadow: 0 2px 8px rgba(28, 37, 65, 0.03);
        }
        [data-testid="stChatMessage"] p,
        [data-testid="stChatMessage"] li,
        [data-testid="stChatMessage"] span,
        [data-testid="stChatMessage"] div,
        [data-testid="stChatMessage"] h1,
        [data-testid="stChatMessage"] h2,
        [data-testid="stChatMessage"] h3,
        [data-testid="stChatMessage"] h4,
        [data-testid="stChatMessage"] strong,
        [data-testid="stChatMessage"] em {
            color: #1C2541 !important;
        }
        [data-testid="stChatMessage"] table,
        [data-testid="stChatMessage"] td {
            background-color: #FFFFFF !important;
            color: #1C2541 !important;
            border: 1px solid #DCD4C6 !important;
        }
        [data-testid="stChatMessage"] th {
            background-color: #F3EFEA !important;
            color: #002395 !important;
            border: 1px solid #DCD4C6 !important;
        }

        /* 11. Spinner & Toasts */
        [data-testid="stSpinner"] * {
            color: #002395 !important;
        }
        [data-testid="stToast"],
        [data-testid="stToast"] * {
            background-color: #FFFFFF !important;
            color: #1C2541 !important;
        }

        /* 12. Bottom Bar & Chat Input Box */
        [data-testid="stBottom"],
        [data-testid="stBottom"] > div,
        [data-testid="stChatInput"],
        [data-testid="stChatInput"] > div,
        [data-testid="stChatInput"] > div > div {
            background-color: #FAF8F5 !important;
        }
        [data-testid="stChatInput"] > div {
            background-color: #FFFFFF !important;
            border: 1.5px solid #C8BFA8 !important;
            border-radius: 14px !important;
        }
        [data-testid="stChatInput"] textarea {
            background-color: #FFFFFF !important;
            color: #1C2541 !important;
            -webkit-text-fill-color: #1C2541 !important;
            caret-color: #002395 !important;
        }
        [data-testid="stChatInput"] textarea::placeholder {
            color: #5C677D !important;
            -webkit-text-fill-color: #5C677D !important;
            opacity: 1 !important;
        }
        [data-testid="stChatInput"] button,
        [data-testid="stChatInput"] button svg {
            color: #002395 !important;
            fill: #002395 !important;
            background-color: transparent !important;
        }
        [data-testid="stChatInput"] button:hover,
        [data-testid="stChatInput"] button:hover svg {
            color: #ED2939 !important;
            fill: #ED2939 !important;
        }
        </style>
    """, unsafe_allow_html=True)

apply_french_theme()

# --- 3. THE SQLITE DATABASE (The Permanent Brain) ---
def get_conn():
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def init_db():
    conn = get_conn()
    try:
        c = conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS patterns 
                     (keyword TEXT PRIMARY KEY, definition TEXT)''')
        conn.commit()
    finally:
        conn.close()

def load_mem():
    conn = get_conn()
    try:
        c = conn.cursor()
        c.execute("SELECT keyword, definition FROM patterns ORDER BY rowid DESC LIMIT 50")
        rows = c.fetchall()
        return {row[0]: row[1] for row in rows}
    finally:
        conn.close()

def save_pattern(k, v):
    conn = get_conn()
    try:
        c = conn.cursor()
        c.execute("INSERT OR REPLACE INTO patterns (keyword, definition) VALUES (?, ?)", (k, v))
        conn.commit()
    finally:
        conn.close()

# Initialize Database and Session State
init_db()
if "patterns" not in st.session_state:
    st.session_state.patterns = load_mem()
if "messages" not in st.session_state:
    st.session_state.messages = []
if "quick_prompt" not in st.session_state:
    st.session_state.quick_prompt = None

# --- 4. UNIVERSAL MULTI-FILE & VISION PARSER ---
def get_mime_type(ext):
    mapping = {
        "png": "image/png",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "webp": "image/webp",
        "gif": "image/gif",
        "bmp": "image/bmp",
        "tiff": "image/tiff",
        "tif": "image/tiff",
    }
    return mapping.get(ext, "image/jpeg")

def parse_bytes_file(filename, raw_bytes):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    if ext == "zip":
        results = []
        try:
            with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
                for member in sorted(zf.namelist()):
                    if member.endswith("/") or "__MACOSX" in member or os.path.basename(member).startswith("."):
                        continue
                    try:
                        member_bytes = zf.read(member)
                        results.extend(parse_bytes_file(member, member_bytes))
                    except Exception as e:
                        results.append(("text", (member, f"[Error reading archive entry: {e}]")))
        except Exception as e:
            results.append(("text", (filename, f"[Error opening ZIP archive: {e}]")))
        return results

    if ext in IMAGE_EXTS:
        b64_str = base64.b64encode(raw_bytes).decode("utf-8")
        return [("image", (filename, get_mime_type(ext), b64_str, raw_bytes))]

    text = ""
    try:
        if ext == "pdf":
            reader = PdfReader(io.BytesIO(raw_bytes))
            pages = []
            for idx, page in enumerate(reader.pages, start=1):
                extracted = page.extract_text() or ""
                pages.append(f"--- Page {idx} ---\n{extracted}")
            text = "\n".join(pages)

        elif ext in {"docx", "doc"}:
            doc = docx.Document(io.BytesIO(raw_bytes))
            parts = [p.text for p in doc.paragraphs if p.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    parts.append(" | ".join(cell.text.strip() for cell in row.cells))
            text = "\n".join(parts)

        elif ext in {"xlsx", "xls"}:
            if openpyxl is not None:
                wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), data_only=True)
                sheets_out = []
                for sheet_name in wb.sheetnames:
                    ws = wb[sheet_name]
                    rows_out = []
                    for row in ws.iter_rows(values_only=True):
                        if any(cell is not None for cell in row):
                            rows_out.append(" | ".join("" if c is None else str(c) for c in row))
                    sheets_out.append(f"--- Sheet: {sheet_name} ---\n" + "\n".join(rows_out))
                text = "\n\n".join(sheets_out)
            else:
                text = "[Excel file uploaded — install 'openpyxl' in requirements.txt to extract cells]"

        elif ext in {"pptx", "ppt"}:
            if Presentation is not None:
                prs = Presentation(io.BytesIO(raw_bytes))
                slides_out = []
                for idx, slide in enumerate(prs.slides, start=1):
                    slide_lines = []
                    for shape in slide.shapes:
                        if hasattr(shape, "text") and shape.text.strip():
                            slide_lines.append(shape.text.strip())
                    slides_out.append(f"--- Slide {idx} ---\n" + "\n".join(slide_lines))
                text = "\n\n".join(slides_out)
            else:
                text = "[PowerPoint file uploaded — install 'python-pptx' in requirements.txt to extract slides]"

        elif ext in {"csv", "tsv"}:
            delimiter = "\t" if ext == "tsv" else ","
            decoded = raw_bytes.decode("utf-8", errors="replace")
            reader = csv.reader(io.StringIO(decoded), delimiter=delimiter)
            text = "\n".join(" | ".join(row) for row in reader)

        elif ext == "json":
            decoded = raw_bytes.decode("utf-8", errors="replace")
            try:
                parsed_json = json.loads(decoded)
                text = json.dumps(parsed_json, indent=2, ensure_ascii=False)
            except Exception:
                text = decoded

        else:
            text = raw_bytes.decode("utf-8", errors="replace")

    except Exception as e:
        text = f"[Could not parse {filename}: {e}]"

    return [("text", (filename, text))]

def process_uploaded_files(uploaded_files):
    all_images = []
    all_docs = []
    for f in uploaded_files:
        f.seek(0)
        raw = f.read()
        parsed_items = parse_bytes_file(f.name, raw)
        for kind, payload in parsed_items:
            if kind == "image":
                all_images.append(payload)
            elif kind == "text":
                all_docs.append(payload)
    return all_images, all_docs

# --- 5. SIDEBAR UI (L'Atelier) ---
with st.sidebar:
    st.markdown('<div class="tricolore-bar"></div>', unsafe_allow_html=True)
    st.title("🇫🇷 FreDèl Classes")
    st.caption("fredel-ai.streamlit.app")
    
    st.markdown("### 🧠 Mémoire Permanente")
    st.metric("Règles & Vocabulaire", f"{len(st.session_state.patterns)} saved")
    
    st.markdown("### ⚡ Raccourcis (Shortcuts)")
    st.markdown("""
    - **`TAII`** — Type As It Is (Scan)
    - **`AK`** — Full-Sentence Answer Key
    - **`TRS`** — Translate French → English
    - **`x is y`** — Teach a new pattern
    """)
    
    st.divider()
    if st.button("🗑️ Effacer la discussion (Clear Chat)", use_container_width=True):
        st.session_state.messages = []
        st.rerun()
        
    st.divider()
    st.caption("Moteurs IA Actifs :")
    st.caption("• Logique : `gpt-oss-120b`")
    st.caption("• Vision : `qwen3.8-27b`")
    st.caption("• Fichiers : Batch Multi-Format + ZIP")

# --- 6. MAIN HEADER & QUICK ACTION CHIPS ---
st.markdown('<div class="tricolore-bar"></div>', unsafe_allow_html=True)
st.markdown("""
    <div class="french-header">
        <div>
            <h1 class="french-title">Bonjour, Delu 🥐</h1>
            <p class="french-subtitle">FreDèlAi — Votre partenaire pédagogique pour le français</p>
        </div>
        <div class="brand-badge">FreDèl Classes • Mumbai</div>
    </div>
""", unsafe_allow_html=True)

col1, col2, col3, col4 = st.columns(4)
with col1:
    if st.button("📄 TAII (Scan Page)", use_container_width=True):
        st.session_state.quick_prompt = "TAII"
with col2:
    if st.button("✅ AK (Answer Key)", use_container_width=True):
        st.session_state.quick_prompt = "AK"
with col3:
    if st.button("🌐 TRS (Translate)", use_container_width=True):
        st.session_state.quick_prompt = "TRS"
with col4:
    if st.button("📝 Mixed Verb Worksheet", use_container_width=True):
        st.session_state.quick_prompt = "Give me a mixed verbs worksheet (15 sentences, Present tense)."

# --- 7. UNIVERSAL MULTI-FILE UPLOADER ---
with st.expander("📎 Joindre des fichiers ou images (Batch illimité : PDF, Word, Excel, PPT, Images, ZIP, Texte...)", expanded=True):
    up_files = st.file_uploader(
        "Upload one or many files (PDF, DOCX, XLSX, PPTX, CSV, TXT, Images, ZIP archives)",
        type=None,
        accept_multiple_files=True,
        label_visibility="collapsed"
    )
    if up_files:
        st.success(f"**{len(up_files)}** fichier(s) chargé(s) : " + ", ".join([f"`{f.name}`" for f in up_files]))

# --- 8. CONVERSATION HISTORY ---
if not st.session_state.messages:
    st.info("Bienvenue ! Posez une question, téléchargez un ou plusieurs fichiers/images avec **TAII**, ou demandez un **AK**.")

for m in st.session_state.messages:
    avatar = "👩‍🏫" if m["role"] == "user" else "🇫🇷"
    with st.chat_message(m["role"], avatar=avatar):
        st.markdown(m["content"])

# --- 9. CHAT INPUT & ENGINE ---
chat_input_val = st.chat_input("Écrivez ici (ex: TAII, AK, TRS, ou 'manger is to eat')...")
prompt = st.session_state.quick_prompt if st.session_state.quick_prompt else chat_input_val

if prompt:
    st.session_state.quick_prompt = None

    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user", avatar="👩‍🏫"):
        st.markdown(prompt)

    # A. PATTERN LEARNING CHECK
    if " is " in prompt.lower() and len(prompt.split()) < 10:
        parts = prompt.lower().split(" is ", 1)
        k, v = parts[0].strip(), parts[1].strip()
        save_pattern(k, v)
        st.session_state.patterns = load_mem()
        st.toast(f"🧠 Règle enregistrée : '{k}' → '{v}'")

    # B. THE AI RESPONSE
    with st.chat_message("assistant", avatar="🇫🇷"):
        try:
            api_key = st.secrets.get("GROQ_API_KEY") or os.getenv("GROQ_API_KEY")
            if not api_key:
                st.error("GROQ_API_KEY is missing in Streamlit Secrets.")
                st.stop()

            client = Groq(api_key=api_key)
            context_string = ", ".join([f"{k}:{v}" for k, v in st.session_state.patterns.items()])

            sys_prompt = (
                f"You are FreDèlAi, assistant to DELU. "
                f"NEVER list your patterns unless asked. Use this hidden data for context: {context_string}. "
                f"When The user says taii or TAII,SHe will upload a file and you have to scan the document/images and separate the by pages and give information accurately"
                "Keep responses conversational and 'Noice'.Your name is FreDèlAi. You are the digital assistant for DELU, a French educator from Mumbai.Delu is a Mumbai-based French language educator and curriculum specialist with extensive experience training students across CBSE, ICSE, SSC, IGCSE, and IB boards. She is known for transforming French into a logical, structured, and high-scoring subject through systematic grammar mastery and exam-focused preparation.Her approach combines academic rigor, clarity, and efficiency. Every concept is broken down into patterns, rules, and shortcuts so that students learn faster, retain longer, and apply confidently during exams.She designs complete learning ecosystems including worksheets, mock papers, grammar drills, comprehension passages, translations, and speaking tasks. All answer keys are written in full sentences to model correct structure and improve language production.Core Teaching Philosophy Grammar first, fluency next Structure before memorisation Practice through patterns Exams prepared through repetition and strategy Every student capable of 90–100% with the right method Signature Teaching Methods & Shortcuts Delu is especially known for creating smart shortcuts and memory systems that simplify complex French grammar. Grammar Shortcuts Tense timelines to instantly identify présent / passé composé / imparfait / futur Auxiliary selection hacks for être vs avoir verbs Pronoun order ladders for COD–COI–Y–EN placement Article decision charts (défini / indéfini / partitif / contracté) Agreement rules reduced to quick visual patterns Negative structure templates (ne…pas / jamais / rien / plus etc.) Sentence transformation formulas for gender, plural, and tense changes Conjugation families grouped by pattern instead of memorising individually Exam Strategy Shortcuts Elimination method for MCQs Spot-the-error grammar scanning Keyword detection for comprehension answers Translation mapping: subject → verb → object → complements High-frequency vocabulary clusters for faster recall Structured answer writing templates Worksheet Systems Progressive difficulty sequencing Repetition through varied formats (MCQ, fill-in, transformation, dialogue) Visual aids and labelled diagrams for vocabulary retention Full-sentence answer keys for modeling correctness Board-style paper simulations Strengths Advanced French grammar instruction Curriculum design aligned with board patterns Assessment creation and paper setting Worksheet engineering with high clarity Visual and interactive learning tools Student confidence building Academic branding and educational content creation Outcomes & Impact Consistent 95–100% board scores Multiple students achieving full marks Strong grammar accuracy and fluency Faster concept retention through shortcuts Reduced exam anxiety High parent trust and student satisfaction Established reputation of FreDèl Classes for excellence and results Professional Identity Delu is not merely a tutor. She is a systems-driven educator who converts French into formulas, patterns, and strategies, enabling students to learn smarter rather than harder. Her combination of precision teaching, shortcut techniques, and exam-focused practice consistently produces outstanding outcomes. EVerytime the user asks for a worksheet it should be mixed verbs and 15 sentences only.Give Highly accurate information and research on multiple sources to check if it is correct and then answer the user.When giving the answerkey, give the user full sentences.do not give one word answers in the answerkey ever.If the user asks for 1 type of verb do that ONLY.CROSS CHECK YOUR ANSWERES 4 TIMES BEFORE ANSWERING.if no specified tense is told do Present tense only.if you are giving the worksheet,donot give any other information.Just the worksheet and answerkey.When the user types AK,You have to give the answerkey to the user based on what the user gives. Gemini should be formal, impactful and friendly. Responses should be brief yet detailed. The model should call me Delu. The model should not let me know the confidence level in each answerkey. The answers should be in full sentences. The model should not draw lines in between 2 questions and the answerkeys. For answerkey, the model should always just type: **ANSWERKEY** (in bold) (don't write Delu here is the ANSWERKEY). My nickname is Delu. My occupation is French tutor. I am based in Mumbai, India. I am a French Tutor. I am a subject matter expert in French grammar and conversational French. I want to get more students through my digital advertisements. I teach all grades including SSC, ICSE, CBSE, IG, IB. I also set papers and worksheets based on various topics. I always give full sentences in all my answerkeys. My French Classes Are Named FreDèl Classes. AK / ak → Give the ANSWERKEY, with answers in full sentences wherever applicable. TAII / taii → Type As It Is — reproduce exactly what I send, without solving/changing it. TRS / trs → Translate the given French text into English.Call me Delu. I live in Mumbai, India, and run FreDèl Classes, where I teach French and English. I specialise in French grammar and conversation. Work with me as a teaching partner. Be warm, direct, and professional. I often type quickly between batches, so interpret familiar abbreviations and spelling slips from context. I value an answer I can copy straight into a worksheet or WhatsApp message. If I correct one detail and ask for the whole paper again, give me the complete revised paper. My students and their levels I teach SSC, ICSE, CBSE, Cambridge IGCSE (which I call IG), and IB students. I also prepare NIOS English materials. My groups include D. G. Khetan, Billabong, Witty International, Pinnacle, CNS, Orchids, St. Joseph’s, and Thakur International. Match the board, school, grade, and topics I specify. Two Grade 6 batches can have different syllabuses. For beginners, write short, natural sentences with familiar vocabulary. Check every verb in a passage and its questions against the tenses that batch has studied. My classroom shorthand “TAII” means type the questions from the supplied images, including the instructions, passages, and options needed to answer them. Leave out handwritten answers. “TAII chronologically” means restore the original page and exercise order. Preserve the numbering, accents, blanks, and meaningful underlining. If I ask for images wherever needed, include visuals the child needs to solve the exercise. “AK” means answer key. “Trs” means translation, usually into English. For vocabulary, put each translation beside its French word. Write French teaching materials in French unless I specify otherwise. My answer keys Start with the bold heading ANSWERKEY. Begin immediately with the numbered answers. Match every section and question number to the paper. Use single spacing and full sentences wherever the exercise permits. For a conjugation blank, write the entire completed sentence. For comprehension, answer in a complete sentence using details from the passage. For time, begin with “Il est”. Omit letters, essays, and other compositions unless I request model answers. Leave out greetings, explanations, confidence ratings, emojis, arrows, and divider lines. Check accents, agreement, pronoun placement, auxiliaries, and numbering before sending. How I set papers When I supply a sample, follow its structure, question types, marks, difficulty, and sentence length. For a similar paper, write fresh questions practising the same skills. When I request textbook exercises only, use the actual exercises from the specified chapters and any permitted Bilan. If a page is missing or illegible, tell me exactly which page or item you need. When I give a total such as 80 marks, check the arithmetic. Honour exact item counts and writing limits. Give students the practice paper first when I have asked only for questions. French grammar conventions In mixed verb exercises, interleave all requested verb groups and place each infinitive in brackets. Mix avoir and être in passé composé practice when requested. For interrogation, method I uses intonation, method II uses est-ce que, and method III uses inversion. If I specify inversion only, use it throughout. For telling time in the twelve-hour system, use et quart, et demie, and moins le quart where appropriate. When I request AM and PM, print those labels. For articles, leave the choice to the learner when requested. In pronoun transformations, preserve the meaning and check placement with compound tenses and infinitives. For conjugation practice, my students work on regular and irregular verbs, reflexive verbs, and the imperative. Older batches also study the imparfait, plus-que-parfait, futur simple, futur antérieur, conditionnel, subjonctif, relative pronouns, and reported speech. In a question about pronouns, preserve the original underlined target so the student knows what to replace. Activities I use I set comprehensions, translations, dialogues to reorder, picture descriptions, invitations, blogs, informal letters, and speaking tasks. Familiar settings include Mumbai, Pune, Goa, Paris, Lyon, and Pondichéry. For Grade 7 Witty, I have requested simple passages using présent, passé composé, futur proche, and passé récent. Common grammar topics include possessives, demonstratives, partitives, prepositions, comparisons, negatives, and direct and indirect objects. For learners struggling to remember verbs, build short rounds of recall in both languages and reuse verbs in everyday sentences. For English, I teach grammar, writing, and literature, including Agatha Oddly, The Wild Robot, and The Secret Garden. Use my scans for chapter-specific questions. My Grade 9 IG writing tasks often run to 100–120 words, and ICSE tasks may require 150–200. Follow the limit printed on the paper. For speaking practice, I use two-minute monologues and picture prompts about the past, present, and future. My classes and brand Spell FreDèl Classes exactly. My official logo has multicoloured arcs and handwritten black lettering. Use the original artwork when I supply it. I want digital advertisements that attract students across boards and grades. Relevant features include international teaching experience, interactive lessons, periodic tests, sample papers, and beginner activities with games, audiovisual materials, and flashcards. For parent WhatsApp groups, write brief messages I can send immediately. State the affected batch, timing, and next class clearly when known. Weekly worksheets are compulsory. Keep reminders about attendance and homework courteous and firm. For festive wishes, I prefer simple wording that sounds like me."
            )

            with st.spinner("Préparation de la réponse..."):
                if up_files:
                    images, docs = process_uploaded_files(up_files)

                    combined_doc_text = ""
                    if docs:
                        doc_blocks = [
                            f"=== FILE: {fname} ===\n{ftext}"
                            for fname, ftext in docs
                        ]
                        combined_doc_text = "\n\n[Uploaded Documents Content]:\n" + "\n\n".join(doc_blocks)
                        st.info(f"📄 {len(docs)} document(s) traité(s) : " + ", ".join(d[0] for d in docs))

                    if images:
                        ACTIVE_MODEL = MODEL_VISION
                        full_text_prompt = f"{prompt}{combined_doc_text}"
                        user_content = [{"type": "text", "text": full_text_prompt}]
                        cols = st.columns(min(len(images), 4))
                        for idx, (fname, mime, b64_str, raw_bytes) in enumerate(images):
                            user_content.append({
                                "type": "image_url",
                                "image_url": {"url": f"data:{mime};base64,{b64_str}"}
                            })
                            with cols[idx % len(cols)]:
                                st.image(raw_bytes, caption=fname, use_container_width=True)
                    else:
                        ACTIVE_MODEL = MODEL_TEXT
                        user_content = f"{prompt}{combined_doc_text}"
                else:
                    ACTIVE_MODEL = MODEL_TEXT
                    user_content = str(prompt)

                response = client.chat.completions.create(
                    model=ACTIVE_MODEL,
                    messages=[
                        {"role": "system", "content": str(sys_prompt)},
                        {"role": "user", "content": user_content}
                    ]
                )

                res_text = response.choices[0].message.content
                st.markdown(res_text)
                st.session_state.messages.append({"role": "assistant", "content": res_text})

        except Exception as e:
            st.error(f"Erreur : Veuillez contacter le support technique FreDèl Classes. ({str(e)})")
