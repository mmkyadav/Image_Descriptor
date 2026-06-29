import streamlit as st
import requests
import io
import time
import sys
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
BACKEND_URL = "http://127.0.0.1:8000"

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

# Create tabs
tab1, tab2 = st.tabs(["🖼️ Single Image Mode", "📂 Batch Processing Mode"])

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
