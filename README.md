# 🔮 Visionary AI: Intelligent Image Describer & Evaluation Framework

Visionary AI is a production-grade application suite designed to generate high-quality, professional, objective, and culturally aware image summaries, and automatically evaluate their performance against human-written ground truth descriptions.

---

## 🎯 Purpose of the Project

This project was built primarily as a practical exploration of **LLM and AI Agent Evaluation Systems**. 

Evaluating generative AI models is a major challenge in modern software development. The main objectives solved by building this project are:
* **LLM-as-a-Judge**: Learning how to use a secondary Large Language Model (specifically **Meta Llama 3** via OpenRouter) to objectively evaluate and score the output of a primary multimodal vision model (**Google Gemini 2.5 Flash**).
* **Ground Truth Benchmarking**: Setting up a structured pipeline to measure the accuracy, style alignment, and completeness of generated descriptions against human-curated ground truths.
* **Automating LLM Metrics**: Engineering prompts that return deterministic, parsable metrics (such as a structured JSON object containing a `score` from 1 to 10 and a `reasoning` string) to replace subjective human validation.
* **Fuzzy Record Linking**: Handling real-world data mismatch issues when merging differently formatted filenames and spreadsheets using text overlap and uploader fuzzy match heuristics.

---

## 🛠️ Technology Stack & Models Used

* **Multimodal Vision Model**: **Google Gemini 2.5 Flash** (`gemini-2.5-flash`) via the `google-generativeai` SDK. This model handles the raw image analysis, object detection, and visual summarizing.
* **Evaluation Model**: **Meta Llama 3 8B Instruct** (`meta-llama/llama-3-8b-instruct:free` or similar) queried via the **OpenRouter API**. It serves as the automated judge, comparing generated summaries with human ground truths.
* **Frontend Dashboard**: Built with **Streamlit** using custom CSS overrides (Outfit typography, dark slate color palette, glassmorphism status components) and injected JavaScript to block browser-level automatic translators that cause Streamlit layouts to glitch.
* **REST Backend**: Built with **FastAPI** and served using **Uvicorn** for asynchronous API endpoints.
* **Data Processing & Utilities**: **Pandas** and **OpenPyXL** for reading and exporting structured datasets (CSV and Excel spreadsheets).

---

## 🧩 Deep Dive: Project Components & File Explanations

### 1. [`utils.py`](file:///e:/Image%20Describer/utils.py) - The Core AI Utility Hub
This module contains the logic that integrates the Google GenAI SDK and OpenRouter API:
* **Image Description (`describe_image`)**: Configures the Gemini API client and sends the image bytes along with a highly descriptive system prompt. It enforces a strict guideline for the output: **exactly one paragraph of 3 to 5 sentences**, focusing on main subjects, setting, style, and identifying any pop culture references.
* **Rate-Limit Handler**: Implements retry loops for handling rate-limiting (HTTP 429) errors. It intercepts `ResourceExhausted` exceptions, extracts the recommended wait duration from the API error message, sleeps with a small safety buffer, and retries.
* **Evaluator Bridge (`evaluate_description`)**: Builds a payload with a specialized evaluator prompt instructing the LLM to grade the similarity and accuracy. It forces the OpenRouter endpoint to return a raw JSON format containing `"score"` and `"reasoning"`.

### 2. [`evaluator.py`](file:///e:/Image%20Describer/evaluator.py) - Automated Metric Evaluator
The command-line tool that acts as the core of the evaluation framework:
* **Fuzzy Filename Mapping**: Often, generated images are named differently from how they are listed in spreadsheets (e.g., `OriginalName - UploaderName.png` vs a database entry). This script parses out filenames, splits names and uploaders, calculates keyword intersections, and maps each image to the correct human ground truth description in a reference Excel file.
* **Batch Evaluation**: It loops through matched rows, calls `evaluate_description` from `utils.py` for each pair, extracts the score, and generates a formatted Excel file (`evaluation_report.xlsx`) summarizing the scores and reasoning.

### 3. [`streamlit_app.py`](file:///e:/Image%20Describer/streamlit_app.py) - Interactive Web Interface
A responsive, modern web UI allowing users to interact with the application:
* **System Control Sidebar**: Monitors connection status with the FastAPI backend, verifying if the Gemini API key is configured.
* **Single Image Analysis**: Allows uploading a picture, supplying custom prompts, generating the summary in real-time, and copying the output with one click.
* **Inline Testing**: Allows users to paste in custom ground truths to test the OpenRouter evaluation engine directly on the UI.

### 4. [`main.py`](file:///e:/Image%20Describer/main.py) - Backend REST API
Exposes the core AI capabilities as REST endpoints so that external services, scripts, or frontend dashboards can access them:
* `/describe`: Accepts image uploads and optional custom prompts.
* `/evaluate`: Accepts generated and ground truth text and performs grading.
* `/health`: Checks environment variables to confirm credentials are correct.

### 5. [`batch_runner.py`](file:///e:/Image%20Describer/batch_runner.py) - CLI Batch Summarizer
A high-throughput CLI utility designed to process folders containing dozens of images:
* Scans a target directory for common formats (PNG, JPG, JPEG, WEBP).
* Sends files sequentially to the `/describe` endpoint of the FastAPI backend.
* Writes results in real-time to a CSV to prevent data loss in case of power loss or API failures, and compiles them into a final `.xlsx` file upon completion.

---

## 📂 Directory Layout

```
e:\Image Describer\
├── .streamlit/
│   └── config.toml          # Streamlit theme preferences (slate dark mode)
├── main.py                  # FastAPI REST API implementation
├── streamlit_app.py         # Streamlit web user interface
├── utils.py                 # Core API connectors (Gemini SDK & OpenRouter Llama API)
├── batch_runner.py          # Sequential batch processor for directories
├── evaluator.py             # Fuzzy matcher and LLM metric grader
├── requirements.txt         # Project dependencies
├── .env                     # App configuration (API Keys - git-ignored)
└── README.md                # Project documentation (You are here)
```

---

## ⚙️ How to Run

### 1. Initialize Environment & Dependencies
```bash
# Navigate to the project directory
cd "e:\Image Describer"

# Create and activate virtual environment
python -m venv .venv
.venv\Scripts\Activate.ps1   # On Windows (PowerShell)
source .venv/bin/activate    # On macOS/Linux

# Install requirements
pip install -r requirements.txt
```

### 2. Configure Credentials
Create a `.env` file in the root folder:
```env
GEMINI_API_KEY=your_gemini_api_key
OPENROUTER_API_KEY=your_openrouter_api_key
PORT=8001
```

### 3. Start the Services
Run the backend server first:
```bash
python main.py
```
In a new terminal window (with the virtual environment activated), start the web interface:
```bash
streamlit run streamlit_app.py
```
Open your browser at `http://localhost:8501`.

### 4. Run CLI Tools
* **Batch Summarize a Folder**:
  ```bash
  python batch_runner.py --folder_path "C:\path\to\images"
  ```
* **Run LLM Evaluation**:
  ```bash
  python evaluator.py --ground_truth "path/to/ground_truth.xlsx" --generated "path/to/generated_descriptions.xlsx" --output "evaluation_report.xlsx"
  ```
