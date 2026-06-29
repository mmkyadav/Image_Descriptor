import os
import sys
import argparse
import time
import re
import json
import pandas as pd
import google.generativeai as genai
from google.api_core import exceptions
from dotenv import load_dotenv

# Ensure stdout and stderr use UTF-8 encoding on Windows to prevent 'charmap' errors
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

# Load environment variables
load_dotenv()

from utils import evaluate_description

def run_evaluator(ground_truth_path: str, generated_path: str, output_path: str = "evaluation_report.xlsx"):
    """
    Compares two Excel files containing image descriptions, computes scores, and outputs a report.
    """
    print(f"\n[INFO] Loading Ground Truth file: {ground_truth_path}")
    df_ground = pd.read_excel(ground_truth_path)

    print(f"[INFO] Loading Generated Descriptions file: {generated_path}")
    df_gen = pd.read_excel(generated_path)

    # Identify columns in Ground Truth Excel sheet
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
        
        # Fallbacks by index if not found
        if uploader_col is None:
            uploader_col = df.columns[1] if len(df.columns) > 1 else df.columns[0]
        if desc_col is None:
            desc_col = df.columns[2] if len(df.columns) > 2 else df.columns[-1]
        if link_col is None:
            link_col = df.columns[0]
        return uploader_col, desc_col, link_col

    # Identify columns in Generated Excel sheet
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

    g_uploader_col, g_desc_col, g_link_col = find_ground_cols(df_ground)
    gen_img_col, gen_desc_col = find_gen_cols(df_gen)

    print(f"[INFO] Ground truth mappings: Uploader='{g_uploader_col}', Link/Drive='{g_link_col}', Description='{g_desc_col}'")
    print(f"[INFO] Generated mappings: Image='{gen_img_col}', Description='{gen_desc_col}'")

    # Reconstruct clean matching records using fuzzy keyword and uploader matching
    def find_matching_ground_truth(image_name, df_g, u_col, d_col):
        # Strip extension
        base_name = os.path.splitext(image_name)[0]
        
        # Try to split by " - " (Original Filename - Uploader Name)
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

        # Normalization helper
        def clean_str(s):
            return re.sub(r'[^a-z0-9]', '', str(s).lower())

        clean_uploader_in_file = clean_str(uploader_in_file)
        
        best_row = None
        best_score = -1
        
        for _, row in df_g.iterrows():
            uploader_name = str(row[u_col]).strip()
            description = str(row[d_col]).strip()
            
            score = 0
            
            # 1. Match uploader name
            clean_uploader_name = clean_str(uploader_name)
            if clean_uploader_in_file and clean_uploader_name:
                if clean_uploader_name in clean_uploader_in_file or clean_uploader_in_file in clean_uploader_name:
                    score += 10
                else:
                    # Word-level intersection for names
                    words_file = set(w for w in re.findall(r'\w+', uploader_in_file.lower()) if len(w) > 2)
                    words_db = set(w for w in re.findall(r'\w+', uploader_name.lower()) if len(w) > 2)
                    if words_file.intersection(words_db):
                        score += 5
            
            # 2. Match filename keywords in the description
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

    # Merge matching rows
    merged_rows = []
    print("[INFO] Matching generated images with ground truth entries...")
    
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
            # Fallback if no matching record could be found
            merged_rows.append({
                "Image Name": gen_img,
                "Uploader Name": "UNKNOWN (No match)",
                "Ground Truth Link": "N/A",
                "Ground Truth Description": "N/A (No match found in response sheet)",
                "Generated Description": gen_desc
            })

    merged_df = pd.DataFrame(merged_rows)
    print(f"[INFO] Merged data shape: {merged_df.shape}")
    print("-" * 60)

    scores = []
    reasonings = []
    total_files = len(merged_df)

    for index, row in merged_df.iterrows():
        img_name = row["Image Name"]
        ground_truth = row["Ground Truth Description"]
        generated = row["Generated Description"]

        print(f"[{index + 1}/{total_files}] Evaluating '{img_name}'...", end="", flush=True)

        if ground_truth == "N/A (No match found in response sheet)":
            print(" [SKIPPED (No match)]")
            scores.append(0)
            reasonings.append("Skipped: Could not find matching ground truth row.")
            continue

        # Call the API using gemini-1.5-flash
        eval_result = evaluate_description(ground_truth, generated, model_name="gemini-1.5-flash")
        
        score = eval_result.get("score", 1)
        reasoning = eval_result.get("reasoning", "Failed to evaluate.")
        
        scores.append(score)
        reasonings.append(reasoning)

        print(f" [SCORE: {score}/10]")

        # Spacing delay to stay below the 5 RPM rate limit
        if index + 1 < total_files:
            time.sleep(12.0)

    merged_df["Evaluator Score"] = scores
    merged_df["Reasoning"] = reasonings

    # Compute overall average score for valid evaluations
    valid_scores = [s for s, gt in zip(scores, merged_df["Ground Truth Description"]) if gt != "N/A (No match found in response sheet)"]
    if valid_scores:
        average_score = sum(valid_scores) / len(valid_scores)
        print("-" * 60)
        print(f"[SUCCESS] Evaluation complete!")
        print(f"📈 Overall Average Score: {average_score:.2f} / 10")
    else:
        print("-" * 60)
        print("[WARNING] Evaluation complete, but no valid matches were evaluated.")

    # Save detailed evaluation report
    merged_df.to_excel(output_path, index=False)
    print(f"[INFO] Detailed evaluation report saved to: {os.path.abspath(output_path)}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate image descriptions using gemini-1.5-flash.")
    parser.add_argument("--ground", type=str, help="Path to Ground Truth Excel file.")
    parser.add_argument("--gen", type=str, help="Path to Generated Descriptions Excel file.")
    parser.add_argument("--out", type=str, default="evaluation_report.xlsx", help="Path to save evaluation report Excel.")
    args = parser.parse_args()

    ground_file = args.ground
    gen_file = args.gen

    if not ground_file:
        ground_file = input("Enter path to Ground Truth Excel file: ").strip()
    if not gen_file:
        gen_file = input("Enter path to Generated Descriptions Excel file: ").strip()

    run_evaluator(ground_file, gen_file, args.out)
