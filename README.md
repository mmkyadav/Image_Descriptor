# 🔮 Visionary AI: Intelligent Image Describer & Evaluator

Visionary AI is a comprehensive, production-grade application suite designed to generate and evaluate high-quality, professional, objective, and culturally aware image summaries. 

The project features a **multi-interface architecture** comprising an interactive web dashboard, a fast REST API backend, and robust CLI utilities for batch processing and automated evaluation.

---

## 🚀 What This Project Solves

1. **Multimodal Summarization at Scale**: Leverages Google's `gemini-2.5-flash` model via the Google GenAI SDK to generate concise, single-paragraph (exactly 3-5 sentences) image descriptions that identify subjects, visual compositions, styles, and pop culture references/famous entities.
2. **Resilience to Rate Limits (429s)**: Implements robust error handling and exponential backoff. The application intercepts `ResourceExhausted` errors, extracts recommended sleep times directly from the API response headers/error messages, and applies a safety buffer before retrying.
3. **Automated LLM Evaluation**: Compares AI-generated descriptions against human ground truth. It leverages OpenRouter models (such as `google/gemini-2.5-flash` or Llama-3) to perform semantic analysis and rate summaries on a scale of 1-10 with structured JSON reasoning.
4. **Fuzzy Document Linking**: The evaluation engine dynamically matches generated output filenames (which contain metadata like `[Filename] - [Uploader]`) against arbitrary columns in a human-maintained ground truth spreadsheet using token intersection and fuzzy keyword match algorithms.
5. **Windows UTF-8 Safety**: Includes safety guards that reconfigure standard output and error streams to UTF-8 on Windows environments, preventing execution crashes due to emoji rendering or special character encodings (`charmap` errors).

---

## 🛠️ Technology Stack

* **Frontend Dashboard**:
  * **Streamlit**: For the interactive web application shell.
  * **HTML/CSS/JS Injectors**: Used to override font defaults (using Google Font `Outfit`), establish modern UI components (glassmorphic control cards, status pills), and inject script blockers to disable browser auto-translators that break Streamlit layouts.
* **Backend REST API**:
  * **FastAPI**: Lightweight, asynchronous web framework exposing high-performance endpoints.
  * **Uvicorn**: Asynchronous Server Gateway Interface (ASGI) server.
  * **Pydantic**: Data validation and response schema definition.
* **CLI & Automation Tools**:
  * **Pandas & OpenPyXL**: For reading, processing, and exporting Excel spreadsheets.
  * **Requests & Python-multipart**: For communicating with local services and third-party APIs.
* **Core APIs & Models**:
  * **Google Gemini API**: `gemini-2.5-flash` for vision analysis.
  * **OpenRouter API**: For grading and JSON-formatted semantic evaluations.

---

## 📂 Project Architecture

```
e:\Image Describer\
├── .streamlit/
│   └── config.toml          # Custom dark mode visual configurations
├── main.py                  # FastAPI REST API entry point
├── streamlit_app.py         # Streamlit web interface
├── utils.py                 # Core AI functions, rate limiting, and evaluation logic
├── batch_runner.py          # CLI tool for folder-wide batch summarization
├── evaluator.py             # CLI tool to fuzzy-match and evaluate descriptions
├── requirements.txt         # Project dependencies
├── .env                     # Local environment variables (API keys)
└── README.md                # Comprehensive documentation
```

---

## ⚙️ Setup & Installation

### 1. Clone & Initialize Environment
```bash
# Navigate to project directory
cd "e:\Image Describer"

# Create a virtual environment
python -m venv .venv

# Activate virtual environment
# On Windows (PowerShell):
.venv\Scripts\Activate.ps1
# On macOS/Linux:
source .venv/bin/activate

# Install required dependencies
pip install -r requirements.txt
```

### 2. Configure Environment Variables
Create a file named `.env` in the root directory and define the following variables:
```env
GEMINI_API_KEY=your_google_gemini_api_key
OPENROUTER_API_KEY=your_openrouter_api_key
GEMINI_MODEL=gemini-2.5-flash
OPENROUTER_MODEL=google/gemini-2.5-flash
PORT=8001
```

---

## 运行与使用指南 (How to Run)

### 1. Run the FastAPI Backend
The backend must be running to handle summarization and evaluation requests.
```bash
python main.py
```
* The backend runs on `http://127.0.0.1:8001`.
* Swagger documentation is automatically available at `http://127.0.0.1:8001/docs`.

### 2. Run the Streamlit Frontend Web App
Launch the web interface in a separate terminal:
```bash
streamlit run streamlit_app.py
```
* Access the dashboard in your browser at `http://localhost:8501`.
* **Features**: Upload single images, customize prompts, monitor API connection health, test evaluation, and inspect generated text.

### 3. Run the CLI Batch Summarizer
To summarize multiple images in a folder sequentially without overloading the API:
```bash
python batch_runner.py --folder_path "C:\path\to\your\images"
```
* **Output**: Writes progress in real-time to `image_descriptions.csv` and compiles a styled `image_descriptions.xlsx` at the end.
* Respects free-tier rate limits with a controlled sleep interval between calls.

### 4. Run the CLI Evaluator
To compare generated descriptions against a ground-truth sheet and score them:
```bash
python evaluator.py --ground_truth "path/to/ground_truth.xlsx" --generated "path/to/generated_descriptions.xlsx" --output "evaluation_report.xlsx"
```
* **Output**: Generates `evaluation_report.xlsx` containing the matched images, descriptions, scores (1-10), and the LLM's explanation of differences.
