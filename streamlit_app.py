import streamlit as st
import requests
import io
import time
import sys
import os
import re
import pandas as pd
from PIL import Image

# Ensure stdout and stderr use UTF-8 encoding on Windows to prevent 'charmap' errors
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

# Config Page
st.set_page_config(
    page_title="Visionary - LLM Image Describer",
    page_icon="🔮",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Backend URL configuration
BACKEND_URL = "http://127.0.0.1:8001"

# Inject Custom CSS for High Contrast Dark Theme (Crisp White Text on Dark Background)
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&display=swap');

/* Main Container Font & Background Override (High Contrast Dark Background) */
html, body, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
    font-family: 'Outfit', sans-serif;
    background-color: #0E0F12 !important;
    color: #FFFFFF !important;
}

/* Header Container */
.title-card {
    background-color: #16181D;
    border: 1px solid #2D3139;
    border-radius: 12px;
    padding: 2rem;
    margin-bottom: 2rem;
    box-shadow: 0 4px 20px rgba(0, 0, 0, 0.4);
    text-align: center;
}

.title-text {
    color: #FFFFFF;
    font-weight: 800;
    font-size: 2.75rem;
    margin-bottom: 0.5rem;
    letter-spacing: -0.5px;
}

.subtitle {
    color: #A0AEC0;
    font-size: 1.15rem;
    font-weight: 400;
}

/* Sidebar Custom Styling */
[data-testid="stSidebar"] {
    background-color: #0A0B0D !important;
    border-right: 1px solid #2D3139;
}

/* Sidebar labels and text */
[data-testid="stSidebar"] .stMarkdown, [data-testid="stSidebar"] p, [data-testid="stSidebar"] h3 {
    color: #FFFFFF !important;
}

/* Card Styling for Results (High Legibility white text on solid dark card) */
.report-card {
    background-color: #16181D;
    border: 1px solid #2D3139;
    border-radius: 10px;
    padding: 1.75rem;
    margin-top: 1rem;
    color: #FFFFFF !important;
    font-size: 1.15rem;
    line-height: 1.6;
}

/* Custom Status Indicator */
.status-pill {
    padding: 0.3rem 0.8rem;
    border-radius: 9999px;
    font-weight: 600;
    font-size: 0.85rem;
    display: inline-block;
}
.status-online {
    background-color: rgba(16, 185, 129, 0.15);
    color: #10B981;
    border: 1px solid #10B981;
}
.status-offline {
    background-color: rgba(239, 68, 68, 0.15);
    color: #EF4444;
    border: 1px solid #EF4444;
}

/* Input elements high contrast labels */
.stMarkdown h3, label {
    color: #FFFFFF !important;
}

/* Custom Button & Download Button Styling to prevent hidden text */
div[data-testid="stButton"] button, div[data-testid="stDownloadButton"] button {
    background-color: #1E293B !important;
    color: #FFFFFF !important;
    border: 1px solid #3B82F6 !important;
    border-radius: 8px !important;
    padding: 0.5rem 1rem !important;
    font-weight: 600 !important;
    transition: all 0.3s ease !important;
}

div[data-testid="stButton"] button:hover, div[data-testid="stDownloadButton"] button:hover {
    background-color: #3B82F6 !important;
    color: #FFFFFF !important;
    border-color: #60A5FA !important;
}

/* Force inner text/paragraph color to white */
div[data-testid="stButton"] button p, div[data-testid="stDownloadButton"] button p {
    color: #FFFFFF !important;
}
</style>
""", unsafe_allow_html=True)

# Title Container
st.markdown("""
<div class="title-card">
    <h1 class="title-text">🔮 Visionary AI</h1>
    <p class="subtitle">Get a comprehensive 3-5 sentence summary describing your image</p>
</div>
""", unsafe_allow_html=True)

# Helper function to check Backend Status
def check_backend_health():
    try:
        response = requests.get(f"{BACKEND_URL}/health", timeout=3)
        if response.status_code == 200:
            return response.json()
    except requests.exceptions.RequestException:
        pass
    return None

backend_status = check_backend_health()

# Sidebar Configuration
with st.sidebar:
    st.markdown("### ⚙️ System Control")
    
    # Connection Status
    if backend_status:
        st.markdown(
            f'<div class="status-pill status-online">● Backend Online</div>', 
            unsafe_allow_html=True
        )
        api_configured = backend_status.get("gemini_configured", False)
        if api_configured:
            st.success("Gemini API Key configured")
        else:
            st.warning("API Key missing in .env")
    else:
        st.markdown(
            f'<div class="status-pill status-offline">● Backend Offline</div>', 
            unsafe_allow_html=True
        )
        st.error("Cannot connect to FastAPI backend on http://127.0.0.1:8000")
        st.info("Start the backend server using:\n`python main.py` or `uvicorn main:app --reload`")
        
    selected_model = ""  # Default backend model will be used
    
    st.markdown("---")
    st.markdown("### 📖 About Visionary")
    st.write(
        "Visionary analyzes images and creates a concise 3-5 sentence summary "
        "covering the subjects, actions, colors, style, and text."
    )

# Main Application Layout
if not backend_status:
    st.warning("⚠️ The FastAPI backend is currently unreachable. Please make sure the backend is running before trying to analyze images.")

# Helper functions for matching ground truth with generated summaries
def find_ground_cols(df):
    uploader_col = None
    desc_col = None
    link_col = None
    for col in df.columns:
        col_lower = str(col).lower().strip()
        if "uploader" in col_lower or "name" in col_lower or "person" in col_lower or "who" in col_lower:
            uploader_col = col
        elif "desc" in col_lower or "summary" in col_lower or "truth" in col_lower:
            desc_col = col
        elif "link" in col_lower or "drive" in col_lower or "url" in col_lower or "image" in col_lower:
            link_col = col
    if uploader_col is None:
        uploader_col = df.columns[1] if len(df.columns) > 1 else df.columns[0]
    if desc_col is None:
        desc_col = df.columns[2] if len(df.columns) > 2 else df.columns[-1]
    if link_col is None:
        link_col = df.columns[0]
    return uploader_col, desc_col, link_col

def find_gen_cols(df):
    image_col = None
    desc_col = None
    for col in df.columns:
        col_lower = str(col).lower().strip()
        if "image" in col_lower or "file" in col_lower or "name" in col_lower:
            image_col = col
        elif "desc" in col_lower or "summary" in col_lower:
            desc_col = col
    if image_col is None:
        image_col = df.columns[0]
    if desc_col is None:
        desc_col = df.columns[1] if len(df.columns) > 1 else df.columns[0]
    return image_col, desc_col

def find_matching_ground_truth(image_name, df_g, u_col, d_col):
    base_name = os.path.splitext(image_name)[0]
    parts = base_name.split(" - ")
    if len(parts) >= 2:
        original_name = parts[0].strip()
        uploader_in_file = parts[1].strip()
    else:
        parts = base_name.split("-")
        if len(parts) >= 2:
            original_name = parts[0].strip()
            uploader_in_file = parts[1].strip()
        else:
            original_name = base_name.strip()
            uploader_in_file = ""

    def clean_str(s):
        return re.sub(r'[^a-z0-9]', '', str(s).lower())

    clean_uploader_in_file = clean_str(uploader_in_file)
    
    best_row = None
    best_score = -1
    
    for _, row in df_g.iterrows():
        uploader_name = str(row[u_col]).strip()
        description = str(row[d_col]).strip()
        
        score = 0
        clean_uploader_name = clean_str(uploader_name)
        if clean_uploader_in_file and clean_uploader_name:
            if clean_uploader_name in clean_uploader_in_file or clean_uploader_in_file in clean_uploader_name:
                score += 10
            else:
                words_file = set(w for w in re.findall(r'\w+', uploader_in_file.lower()) if len(w) > 2)
                words_db = set(w for w in re.findall(r'\w+', uploader_name.lower()) if len(w) > 2)
                if words_file.intersection(words_db):
                    score += 5
        
        name_words = set(w for w in re.findall(r'\w+', original_name.lower()) if len(w) > 2)
        desc_words = set(w for w in re.findall(r'\w+', description.lower()) if len(w) > 2)
        overlap = len(name_words.intersection(desc_words))
        score += overlap * 2
        
        if score > best_score:
            best_score = score
            best_row = row
            
    if best_score > 0 and best_row is not None:
        return best_row
    return None

# Create tabs
tab1, tab2, tab3 = st.tabs(["🖼️ Single Image Mode", "📂 Batch Processing Mode", "📊 Describer Evaluator"])

with tab1:
    # File Uploader
    uploaded_file = st.file_uploader(
        "Drag and drop or browse an image file",
        type=["png", "jpg", "jpeg", "webp"],
        help="Supported formats: PNG, JPG, JPEG, WEBP",
        key="single_uploader"
    )

    if uploaded_file is not None:
        try:
            image = Image.open(uploaded_file)
            col1, col2 = st.columns([1, 1], gap="large")
            
            with col1:
                st.markdown("### 🖼️ Uploaded Image")
                st.image(image, use_container_width=True, caption=uploaded_file.name)
                
            with col2:
                st.markdown("### ⚡ Generation")
                st.write("Click below to generate a descriptive summary.")
                analyze_button = st.button("Generate", use_container_width=True, key="single_generate_btn")
                
                if analyze_button:
                    if not backend_status:
                        st.error("Cannot perform request: Backend server is offline.")
                    elif not backend_status.get("gemini_configured", False):
                        st.error("Gemini API Key is not set in the backend .env file. Please add your key.")
                    else:
                        uploaded_file.seek(0)
                        file_bytes = uploaded_file.read()
                        
                        files = {
                            "file": (uploaded_file.name, file_bytes, uploaded_file.type)
                        }
                        data = {
                            "prompt": "",
                            "model_override": selected_model
                        }
                        
                        with st.spinner("🔮 Generating summary..."):
                            try:
                                response = requests.post(
                                    f"{BACKEND_URL}/describe",
                                    files=files,
                                    data=data,
                                    timeout=60
                                )
                                
                                if response.status_code == 200:
                                    result = response.json()
                                    description = result.get("description", "")
                                    
                                    st.markdown("### 📝 Summary")
                                    st.markdown(f'<div class="report-card">{description}</div>', unsafe_allow_html=True)
                                    
                                    st.download_button(
                                        label="📥 Download Summary (.txt)",
                                        data=description,
                                        file_name=f"{uploaded_file.name.split('.')[0]}_summary.txt",
                                        mime="text/plain",
                                        use_container_width=True,
                                        key="single_download_btn"
                                    )
                                else:
                                    error_msg = response.json().get("detail", "Unknown server error")
                                    st.error(f"Backend analysis failed: {error_msg}")
                                    
                            except requests.exceptions.RequestException as req_err:
                                st.error(f"Failed to communicate with API server: {str(req_err)}")
                                
        except Exception as img_err:
            st.error(f"Failed to load image file: {str(img_err)}")
    else:
        st.info("💡 Upload an image in the file uploader above to begin.")

with tab2:
    st.markdown("### 📂 Batch Processing Mode")
    st.write("Upload multiple images and generate descriptions sequentially to avoid API confusion or congestion.")
    
    uploaded_files = st.file_uploader(
        "Upload multiple images for batch processing",
        type=["png", "jpg", "jpeg", "webp"],
        accept_multiple_files=True,
        help="Supported formats: PNG, JPG, JPEG, WEBP",
        key="batch_uploader"
    )
    
    if uploaded_files:
        st.markdown(f"**📁 {len(uploaded_files)} images selected for processing.**")
        
        # Batch Action Button
        start_batch_btn = st.button("Start Batch Processing", use_container_width=True, key="start_batch_btn")
        
        if start_batch_btn:
            if not backend_status:
                st.error("Cannot perform request: Backend server is offline.")
            elif not backend_status.get("gemini_configured", False):
                st.error("Gemini API Key is not set in the backend .env file. Please add your key.")
            else:
                # Initialize variables in session state
                st.session_state.batch_results = []
                
                # Visual components
                status_text = st.empty()
                progress_bar = st.progress(0.0)
                
                # Display area for active image & generated summary
                st.markdown("### 🔄 Active Process")
                active_col1, active_col2 = st.columns([1, 1], gap="large")
                
                with active_col1:
                    st.write("**Active Image:**")
                    active_img_placeholder = st.empty()
                with active_col2:
                    st.write("**Generated Description:**")
                    active_summary_placeholder = st.empty()
                
                st.markdown("---")
                st.markdown("### 📊 Batch Summaries Table")
                table_placeholder = st.empty()
                
                total_files = len(uploaded_files)
                success_count = 0
                
                for idx, file_obj in enumerate(uploaded_files, 1):
                    filename = file_obj.name
                    mime_type = file_obj.type
                    
                    success = False
                    rate_limit_attempts = 0
                    max_rate_limit_retries = 5
                    
                    # Display active image
                    file_obj.seek(0)
                    image_bytes = file_obj.read()
                    image = Image.open(io.BytesIO(image_bytes))
                    active_img_placeholder.image(image, use_container_width=True, caption=filename)
                    
                    while not success and rate_limit_attempts < max_rate_limit_retries:
                        retry_suffix = f" (Retry {rate_limit_attempts})" if rate_limit_attempts > 0 else ""
                        status_text.write(f"🔄 Processing image [{idx}/{total_files}]: **{filename}**{retry_suffix}...")
                        progress_bar.progress(idx / total_files)
                        active_summary_placeholder.markdown("*(Analyzing...)*")
                        
                        try:
                            # Prepare payload
                            files = {
                                "file": (filename, image_bytes, mime_type)
                            }
                            data = {
                                "prompt": "",
                                "model_override": selected_model
                            }
                            
                            # Call API
                            response = requests.post(
                                f"{BACKEND_URL}/describe",
                                files=files,
                                data=data,
                                timeout=60
                            )
                            
                            if response.status_code == 200:
                                result = response.json()
                                summary = result.get("description", "").strip()
                                active_summary_placeholder.markdown(f'<div class="report-card">{summary}</div>', unsafe_allow_html=True)
                                
                                # Append to session results
                                st.session_state.batch_results.append({
                                    "Image Name": filename,
                                    "Description": summary
                                })
                                success_count += 1
                                success = True
                            else:
                                err_msg = response.json().get("detail", "Server error")
                                
                                # Check if it is a 429 rate limit error
                                is_rate_limit = response.status_code == 502 and ("429" in err_msg or "rate limit" in err_msg.lower() or "ResourceExhausted" in err_msg)
                                
                                if is_rate_limit:
                                    rate_limit_attempts += 1
                                    status_text.warning(f"⚠️ Rate limit hit. Halting for 60 seconds (Attempt {rate_limit_attempts}/{max_rate_limit_retries})...")
                                    time.sleep(60.0)
                                else:
                                    active_summary_placeholder.error(f"Failed: {err_msg}")
                                    st.session_state.batch_results.append({
                                        "Image Name": filename,
                                        "Description": f"ERROR: {err_msg}"
                                    })
                                    success = True # Stop retrying since it's a different error
                                
                        except Exception as e:
                            active_summary_placeholder.error(f"Failed: {str(e)}")
                            st.session_state.batch_results.append({
                                "Image Name": filename,
                                "Description": f"ERROR: {str(e)}"
                            })
                            success = True # Stop retrying
                            
                    # Update active results table
                    df_results = pd.DataFrame(st.session_state.batch_results)
                    table_placeholder.dataframe(df_results, use_container_width=True)
                    
                    # Introduce a rate-limiting delay between files to respect the 5 RPM free tier limit
                    if idx < total_files and success:
                        time.sleep(12.0)
                
                status_text.success(f"🎉 Batch processing complete! {success_count}/{total_files} processed successfully.")
                
                # Conversion to Excel and CSV buffers
                if st.session_state.batch_results:
                    final_df = pd.DataFrame(st.session_state.batch_results)
                    
                    # CSV Buffer
                    csv_data = final_df.to_csv(index=False).encode('utf-8')
                    
                    # Excel Buffer using standard pandas ExcelWriter with openpyxl
                    excel_buffer = io.BytesIO()
                    with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
                        final_df.to_excel(writer, index=False, sheet_name='Descriptions')
                    excel_data = excel_buffer.getvalue()
                    
                    # Download Buttons Side-by-Side
                    st.markdown("### 📥 Download Results")
                    dl_col1, dl_col2 = st.columns(2)
                    with dl_col1:
                        st.download_button(
                            label="📥 Download CSV (.csv)",
                            data=csv_data,
                            file_name="batch_descriptions.csv",
                            mime="text/csv",
                            use_container_width=True,
                            key="batch_download_csv"
                        )
                    with dl_col2:
                        st.download_button(
                            label="📥 Download Excel (.xlsx)",
                            data=excel_data,
                            file_name="batch_descriptions.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            use_container_width=True,
                            key="batch_download_excel"
                        )
    else:
        st.info("💡 Upload multiple images in the file uploader above to begin batch processing.")

with tab3:
    st.markdown("## 📊 AI Description Evaluator")
    st.write(
        "Upload your human-curated ground truth sheet and the generated description sheet. "
        "The evaluator will match them and rate each summary dynamically using a separate Free-tier model (Gemini 1.5 Flash)."
    )
    
    col_u1, col_u2 = st.columns(2, gap="medium")
    with col_u1:
        ground_file = st.file_uploader(
            "📂 Upload Ground Truth Excel File",
            type=["xlsx", "xls"],
            key="eval_ground_uploader",
            help="Excel sheet from Google Forms with imagelink, uploader name, and description."
        )
    with col_u2:
        gen_file = st.file_uploader(
            "📂 Upload Generated Descriptions Excel File",
            type=["xlsx", "xls"],
            key="eval_gen_uploader",
            help="The output Excel sheet downloaded from the Batch describer."
        )
        
    if ground_file is not None and gen_file is not None:
        st.success("✅ Both files uploaded successfully!")
        
        # Load sheets
        try:
            df_ground = pd.read_excel(ground_file)
            df_gen = pd.read_excel(gen_file)
        except Exception as e:
            st.error(f"Failed to read uploaded files: {str(e)}")
            st.stop()
            
        g_uploader_col, g_desc_col, g_link_col = find_ground_cols(df_ground)
        gen_img_col, gen_desc_col = find_gen_cols(df_gen)
        
        st.markdown("### 🔍 Mapped Columns")
        col_m1, col_m2 = st.columns(2)
        with col_m1:
            st.markdown(f"**Ground Truth:**")
            st.write(f"- Uploader Name: `{g_uploader_col}`")
            st.write(f"- Description: `{g_desc_col}`")
            st.write(f"- Link/Drive: `{g_link_col}`")
        with col_m2:
            st.markdown(f"**Generated Descriptions:**")
            st.write(f"- Image Filename: `{gen_img_col}`")
            st.write(f"- Description: `{gen_desc_col}`")
            
        # Match preview
        merged_rows = []
        for idx, gen_row in df_gen.iterrows():
            gen_img = gen_row[gen_img_col]
            gen_desc = gen_row[gen_desc_col]
            
            match_row = find_matching_ground_truth(gen_img, df_ground, g_uploader_col, g_desc_col)
            if match_row is not None:
                merged_rows.append({
                    "Image Name": gen_img,
                    "Uploader Name": match_row[g_uploader_col],
                    "Ground Truth Link": match_row[g_link_col],
                    "Ground Truth Description": match_row[g_desc_col],
                    "Generated Description": gen_desc
                })
            else:
                merged_rows.append({
                    "Image Name": gen_img,
                    "Uploader Name": "UNKNOWN (No match)",
                    "Ground Truth Link": "N/A",
                    "Ground Truth Description": "N/A (No match found in response sheet)",
                    "Generated Description": gen_desc
                })
                
        df_preview = pd.DataFrame(merged_rows)
        
        st.markdown(f"### 📋 Matches Preview ({len(df_preview)} images matched)")
        st.dataframe(df_preview[["Image Name", "Uploader Name", "Ground Truth Description", "Generated Description"]], use_container_width=True)
        
        # Start button
        start_eval_btn = st.button("🚀 Start Evaluation", use_container_width=True, key="start_eval_btn")
        
        if start_eval_btn:
            st.session_state.eval_results = []
            
            # Progress bar and logs
            status_text_eval = st.empty()
            progress_bar_eval = st.empty()
            active_card = st.empty()
            st.markdown("---")
            st.markdown("### 📊 Active Evaluation Scores Table")
            table_placeholder_eval = st.empty()
            
            total_eval = len(df_preview)
            
            for idx, row in df_preview.iterrows():
                img_name = row["Image Name"]
                ground_truth = row["Ground Truth Description"]
                generated = row["Generated Description"]
                uploader = row["Uploader Name"]
                
                status_text_eval.write(f"🔄 Evaluating item [{idx + 1}/{total_eval}]: **{img_name}**...")
                progress_bar_eval.progress((idx + 1) / total_eval)
                
                # Active item detail cards
                active_card.markdown(
                    f'''
                    <div class="report-card">
                        <strong>🖼️ Image:</strong> {img_name}<br>
                        <strong>👤 Uploader:</strong> {uploader}<br><br>
                        <strong>📝 Ground Truth:</strong><br><em>{ground_truth}</em><br><br>
                        <strong>⚡ Generated Description:</strong><br><em>{generated}</em>
                    </div>
                    ''', 
                    unsafe_allow_html=True
                )
                
                if ground_truth == "N/A (No match found in response sheet)":
                    st.session_state.eval_results.append({
                        "Image Name": img_name,
                        "Uploader Name": uploader,
                        "Ground Truth Description": ground_truth,
                        "Generated Description": generated,
                        "Score": 0,
                        "Reasoning": "Skipped: Could not find matching ground truth row."
                    })
                    continue
                    
                # Call endpoint with retries
                success_eval = False
                rate_limit_attempts_eval = 0
                max_rate_limit_retries_eval = 5
                
                while not success_eval and rate_limit_attempts_eval < max_rate_limit_retries_eval:
                    try:
                        payload = {
                            "ground_truth": ground_truth,
                            "generated": generated,
                            "model_override": None
                        }
                        
                        response = requests.post(
                            f"{BACKEND_URL}/evaluate",
                            json=payload,
                            timeout=60
                        )
                        
                        if response.status_code == 200:
                            res_json = response.json()
                            score = res_json.get("score", 1)
                            reasoning = res_json.get("reasoning", "Success").strip()
                            
                            st.session_state.eval_results.append({
                                "Image Name": img_name,
                                "Uploader Name": uploader,
                                "Ground Truth Description": ground_truth,
                                "Generated Description": generated,
                                "Score": score,
                                "Reasoning": reasoning
                            })
                            success_eval = True
                        else:
                            err_msg = response.json().get("detail", "Server error")
                            is_rate_limit = response.status_code == 502 and ("429" in err_msg or "rate limit" in err_msg.lower() or "ResourceExhausted" in err_msg)
                            
                            if is_rate_limit:
                                rate_limit_attempts_eval += 1
                                status_text_eval.warning(f"⚠️ Rate limit hit. Halting for 60 seconds (Attempt {rate_limit_attempts_eval}/{max_rate_limit_retries_eval})...")
                                time.sleep(60.0)
                            else:
                                st.session_state.eval_results.append({
                                    "Image Name": img_name,
                                    "Uploader Name": uploader,
                                    "Ground Truth Description": ground_truth,
                                    "Generated Description": generated,
                                    "Score": 1,
                                    "Reasoning": f"Failed: {err_msg}"
                                })
                                success_eval = True
                                
                    except Exception as e:
                        st.session_state.eval_results.append({
                            "Image Name": img_name,
                            "Uploader Name": uploader,
                            "Ground Truth Description": ground_truth,
                            "Generated Description": generated,
                            "Score": 1,
                            "Reasoning": f"Error: {str(e)}"
                        })
                        success_eval = True
                        
                # Update dynamic results table
                df_results_eval = pd.DataFrame(st.session_state.eval_results)
                table_placeholder_eval.dataframe(df_results_eval, use_container_width=True)
                
                # Spacing delay to respect the 5 RPM free tier limit
                if idx + 1 < total_eval and success_eval:
                    time.sleep(12.0)
                    
            status_text_eval.success("🎉 Evaluation complete!")
            active_card.empty()
            
    # Display final results if they exist in state
    if "eval_results" in st.session_state and st.session_state.eval_results:
        final_df_eval = pd.DataFrame(st.session_state.eval_results)
        
        # Calculate overall score excluding N/A matches
        valid_scores_df = final_df_eval[final_df_eval["Ground Truth Description"] != "N/A (No match found in response sheet)"]
        if not valid_scores_df.empty:
            avg_score = valid_scores_df["Score"].mean()
            
            # Show metric summary with custom metric styling
            st.markdown("### 📊 Evaluation Report Summary")
            col_sc1, col_sc2 = st.columns(2)
            with col_sc1:
                st.metric("📈 Overall Average Score", f"{avg_score:.2f} / 10")
            with col_sc2:
                st.metric("📦 Valid Evaluated Items", f"{len(valid_scores_df)} / {len(final_df_eval)}")
        else:
            st.warning("No valid items were successfully evaluated.")
            
        # Conversion to Excel and CSV buffers
        csv_data_eval = final_df_eval.to_csv(index=False).encode('utf-8')
        excel_buffer_eval = io.BytesIO()
        with pd.ExcelWriter(excel_buffer_eval, engine='openpyxl') as writer:
            final_df_eval.to_excel(writer, index=False, sheet_name='Evaluation')
        excel_data_eval = excel_buffer_eval.getvalue()
        
        # Download buttons
        st.markdown("### 📥 Download Report")
        dl_col1, dl_col2 = st.columns(2)
        with dl_col1:
            st.download_button(
                label="📥 Download CSV Report (.csv)",
                data=csv_data_eval,
                file_name="evaluation_report.csv",
                mime="text/csv",
                use_container_width=True,
                key="eval_download_csv"
            )
        with dl_col2:
            st.download_button(
                label="📥 Download Excel Report (.xlsx)",
                data=excel_data_eval,
                file_name="evaluation_report.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
                key="eval_download_excel"
            )
