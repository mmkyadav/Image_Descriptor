import os
import sys
import argparse
import requests
import csv
import time
import pandas as pd

# Ensure stdout and stderr use UTF-8 encoding on Windows to prevent 'charmap' errors
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

# FastAPI backend configuration
BACKEND_URL = "http://127.0.0.1:8001"

def check_backend_connection() -> bool:
    """
    Checks if the FastAPI backend is running and the Gemini API key is configured.
    """
    try:
        response = requests.get(f"{BACKEND_URL}/health", timeout=3)
        if response.status_code == 200:
            status_data = response.json()
            if not status_data.get("gemini_configured"):
                print("\n[ERROR] Gemini API Key is not set in the backend .env file.")
                return False
            return True
    except requests.exceptions.RequestException:
        pass
    print("\n[ERROR] The FastAPI backend is not running at http://127.0.0.1:8001")
    print("[HINT] Please start the backend server first by running: python main.py or uvicorn main:app --port 8001 --reload")
    return False

def get_image_mime_type(filename: str) -> str:
    """
    Determines MIME type of an image file based on extension.
    """
    ext = os.path.splitext(filename)[1].lower()
    if ext == '.png':
        return 'image/png'
    elif ext in ['.jpg', '.jpeg']:
        return 'image/jpeg'
    elif ext == '.webp':
        return 'image/webp'
    return 'application/octet-stream'

def run_batch_summarizer(folder_path: str, output_csv: str = "image_descriptions.csv", output_xlsx: str = "image_descriptions.xlsx"):
    """
    Processes all images inside folder_path one-by-one, saves summaries to a CSV in real-time,
    and converts the final dataset to Excel format at the end.
    """
    if not os.path.isdir(folder_path):
        print(f"[ERROR] Folder '{folder_path}' does not exist.")
        return

    # Scan for common image formats
    valid_extensions = ['.png', '.jpg', '.jpeg', '.webp']
    image_files = [f for f in os.listdir(folder_path) if os.path.splitext(f)[1].lower() in valid_extensions]

    if not image_files:
        print(f"[WARNING] No valid images (PNG, JPG, JPEG, WEBP) found in folder '{folder_path}'.")
        return

    print(f"\n[INFO] Scanning folder: {folder_path}")
    print(f"[INFO] Found {len(image_files)} image files to process.")

    # Check connection to FastAPI backend
    if not check_backend_connection():
        return

    print("\n[START] Starting sequential batch processing (1 image at a time)...")
    print("-" * 60)

    # Initialize CSV file with headers
    with open(output_csv, mode='w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['Image Name', 'Description'])

    success_count = 0

    for index, filename in enumerate(image_files, 1):
        filepath = os.path.join(folder_path, filename)
        mime_type = get_image_mime_type(filename)
        
        success = False
        rate_limit_attempts = 0
        max_rate_limit_retries = 5

        while not success and rate_limit_attempts < max_rate_limit_retries:
            retry_suffix = f" (Retry {rate_limit_attempts})" if rate_limit_attempts > 0 else ""
            print(f"[{index}/{len(image_files)}] Processing '{filename}'{retry_suffix}...", end="", flush=True)

            try:
                with open(filepath, 'rb') as img_data:
                    # Prepare POST multipart request
                    files_payload = {
                        "file": (filename, img_data, mime_type)
                    }
                    data_payload = {
                        "prompt": "" # Keep blank to get standard 3-5 sentence summary
                    }

                    response = requests.post(
                        f"{BACKEND_URL}/describe",
                        files=files_payload,
                        data=data_payload,
                        timeout=60 # Generous timeout for high-resolution images
                    )

                    if response.status_code == 200:
                        result = response.json()
                        summary_text = result.get("description", "").strip()

                        # Save immediately to CSV
                        with open(output_csv, mode='a', newline='', encoding='utf-8') as f_csv:
                            writer = csv.writer(f_csv)
                            writer.writerow([filename, summary_text])

                        print(" [SUCCESS]")
                        success_count += 1
                        success = True
                    else:
                        err_msg = response.json().get("detail", "Server error")
                        
                        # Check if it is a 429 rate limit error
                        is_rate_limit = response.status_code == 502 and ("429" in err_msg or "rate limit" in err_msg.lower() or "ResourceExhausted" in err_msg)
                        
                        if is_rate_limit:
                            rate_limit_attempts += 1
                            print(f"\n[WARNING] Rate limit hit. Halting for 60 seconds (Attempt {rate_limit_attempts}/{max_rate_limit_retries})...")
                            time.sleep(60.0)
                        else:
                            print(f" [FAILED] (Backend Error: {err_msg})")
                            # Log failed status to keep entry
                            with open(output_csv, mode='a', newline='', encoding='utf-8') as f_csv:
                                writer = csv.writer(f_csv)
                                writer.writerow([filename, f"ERROR: Failed to describe image. {err_msg}"])
                            success = True # Stop retrying since it's a different error
            
            except Exception as e:
                print(f" [FAILED] (Connection/Read Error: {str(e)})")
                with open(output_csv, mode='a', newline='', encoding='utf-8') as f_csv:
                    writer = csv.writer(f_csv)
                    writer.writerow([filename, f"ERROR: Connection/Read error. {str(e)}"])
                success = True # Stop retrying

        # Introduce a rate-limiting delay between files to respect the 5 RPM free tier limit
        if index < len(image_files) and success:
            time.sleep(12.0)

    print("-" * 60)
    print(f"[INFO] Batch summary generation complete: {success_count}/{len(image_files)} processed successfully.")

    # Convert the CSV to Excel at the very end
    if os.path.exists(output_csv):
        print("\n[INFO] Converting results to Excel format...")
        try:
            # Read CSV and write to Excel
            df = pd.read_csv(output_csv)
            df.to_excel(output_xlsx, index=False)
            print(f"[SUCCESS] Excel sheet saved to: {os.path.abspath(output_xlsx)}")
            print(f"[INFO] Raw CSV backup available at: {os.path.abspath(output_csv)}")
        except Exception as e:
            print(f"[WARNING] Could not save Excel file: {str(e)}")
            print("The raw CSV file containing all descriptions is still available and safe.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Batch process local image folders and output CSV/Excel results.")
    parser.add_argument("--dir", type=str, help="Path to folder containing images.")
    parser.add_argument("--csv", type=str, default="image_descriptions.csv", help="Path to output CSV.")
    parser.add_argument("--xlsx", type=str, default="image_descriptions.xlsx", help="Path to output Excel.")
    args = parser.parse_args()

    target_dir = args.dir
    if not target_dir:
        target_dir = input("Enter the path to the image folder: ").strip()

    run_batch_summarizer(target_dir, args.csv, args.xlsx)
