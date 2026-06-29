import os
import sys
import time
import re
import google.generativeai as genai
from google.api_core import exceptions
from dotenv import load_dotenv

# Ensure stdout and stderr use UTF-8 encoding on Windows to prevent 'charmap' errors
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

# Load environment variables from .env file
load_dotenv()

# Configure the Gemini API key
api_key = os.getenv("GEMINI_API_KEY")
if api_key:
    genai.configure(api_key=api_key)

# A highly descriptive system prompt to make the LLM act as an elite image summarizer
SYSTEM_PROMPT = """You are a World-Class Multimodal Vision Specialist and Professional Image Summarizer.
Your goal is to analyze the provided image with high precision, objectivity, and aesthetic awareness, producing a single, concise paragraph summary.

Guidelines for your analysis:
1. Length: Your output MUST be exactly one paragraph consisting of 3 to 5 sentences. No more, no less.
2. Content: The summary must describe everything important in the image, including the main subjects, setting, visual style/composition, and any visible text.
3. Objectivity: Describe what you see clearly and factually. Avoid vague or speculative claims.
4. Famous References & Pop Culture: Identify and explicitly name any famous characters, memes, public figures, landmarks, or cultural icons/objects present in the image (e.g., "looks like the famous cartoon cat called Tom" instead of "a cartoon cat").

Your output must only contain the 3 to 5 sentences summary paragraph. Do not include any titles, bullet points, sections, or markdown headers.
"""

def describe_image(image_bytes: bytes, mime_type: str, user_prompt: str = "", model_name: str = None) -> str:
    """
    Sends an image and optional prompt to the Gemini vision model for description.
    Includes built-in rate-limit retries for ResourceExhausted (429) errors.
    
    Args:
        image_bytes (bytes): Raw bytes of the image file.
        mime_type (str): Mime type of the image (e.g., 'image/jpeg', 'image/png').
        user_prompt (str): Optional custom instruction from the user.
        model_name (str): Optional Gemini model name override.
        
    Returns:
        str: Generated Markdown description of the image.
    """
    current_key = os.getenv("GEMINI_API_KEY")
    if not current_key:
        raise ValueError("GEMINI_API_KEY is not set. Please set it in your .env file or environment.")
        
    # Configure on-the-fly to handle dynamic API key changes (e.g. if updated in .env)
    genai.configure(api_key=current_key)
    
    # Get model name from parameter, environment, or default to gemini-2.5-flash
    if not model_name:
        model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        
    max_retries = 4
    base_wait = 12.0
    
    for attempt in range(max_retries):
        try:
            model = genai.GenerativeModel(
                model_name=model_name,
                system_instruction=SYSTEM_PROMPT,
                generation_config={"temperature": 0.3}
            )
            
            # Prepare multimodal request parts
            image_part = {
                "mime_type": mime_type,
                "data": image_bytes
            }
            
            prompt_parts = [image_part]
            
            # Add user instructions if provided, or default instructing request
            if user_prompt.strip():
                prompt_parts.append(user_prompt)
            else:
                prompt_parts.append("Analyze this image according to your system instructions.")
                
            response = model.generate_content(prompt_parts)
            
            if not response.text:
                return "Error: Gemini returned an empty response. Verify if the model was blocked or failed."
                
            return response.text
            
        except exceptions.ResourceExhausted as e:
            if attempt == max_retries - 1:
                raise RuntimeError(f"Gemini API rate limit exceeded after {max_retries} attempts: {str(e)}")
            
            # Parse requested retry time from the message, e.g. "Please retry in 4.975731812s."
            wait_time = base_wait
            match = re.search(r"Please retry in ([\d\.]+)s", str(e))
            if match:
                try:
                    wait_time = float(match.group(1)) + 1.0  # Add 1s safety buffer
                except ValueError:
                    pass
            
            # Print to stdout for backend logging
            print(f"\n[WARNING] Rate limit (429) hit. Waiting {wait_time:.2f}s before retrying (Attempt {attempt + 1}/{max_retries})...")
            time.sleep(wait_time)
            
        except Exception as e:
            raise RuntimeError(f"Gemini API call failed: {str(e)}")

EVALUATOR_SYSTEM_PROMPT = """You are an expert AI evaluator. Your task is to compare an AI-generated description of an image with a human-curated ground truth description.
You must assess how accurate, complete, and aligned the generated description is relative to the ground truth.

Evaluate the generated description on a scale from 1 to 10:
- 10: Flawless description. Perfectly accurate, covers all key elements in the ground truth, and maintains correct context.
- 7-9: Good description. Mostly accurate with minor omissions or slight phrasing differences, but captures the core subject and context correctly.
- 4-6: Mediocre description. Misses several key elements, contains minor inaccuracies, or has incorrect composition details.
- 1-3: Poor description. Completely inaccurate, describes the wrong subjects, or has massive hallucinations.

You must return your evaluation strictly in the following JSON format:
{
  "score": <integer_between_1_and_10>,
  "reasoning": "<concise_one_sentence_reasoning>"
}

Do not include any other text, markdown backticks (like ```json), or introductions in your response. Just return the raw JSON object.
"""

def evaluate_description(ground_truth: str, generated: str, model_name: str = None) -> dict:
    import json
    import requests
    
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise ValueError("OPENROUTER_API_KEY is not set. Please set it in your .env file.")
        
    if not model_name:
        model_name = os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3-8b-instruct:free")
        
    # Map native Gemini model names to OpenRouter identifiers
    if model_name in ["gemini-1.5-flash", "gemini-2.5-flash", "gemini-1.5-flash-image", "gemini-2.5-flash-image"]:
        model_name = "google/gemini-2.5-flash"
    elif model_name in ["gemini-1.5-pro", "gemini-2.5-pro"]:
        model_name = "google/gemini-2.5-pro"
    elif "/" not in model_name and model_name.startswith("gemini-"):
        model_name = f"google/{model_name}"
        
    max_retries = 4
    base_wait = 12.0
    
    prompt = f"Ground Truth Description: {ground_truth}\n\nGenerated Description: {generated}\n\nEvaluate the generated description relative to the ground truth and return the JSON evaluation."
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "http://localhost:8501", 
        "X-Title": "Image Summary Evaluator"
    }
    
    payload = {
        "model": model_name,
        "messages": [
            {"role": "system", "content": EVALUATOR_SYSTEM_PROMPT},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.1,
        "max_tokens": 1000,
        "response_format": {"type": "json_object"}
    }
    
    for attempt in range(max_retries):
        try:
            response = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers=headers,
                json=payload,
                timeout=60
            )
            
            if response.status_code == 200:
                res_json = response.json()
                choices = res_json.get("choices", [])
                if not choices:
                    return {"score": 1, "reasoning": "Error: Empty choices returned from OpenRouter."}
                
                content = choices[0].get("message", {}).get("content", "").strip()
                if not content:
                    return {"score": 1, "reasoning": "Error: Empty content returned from OpenRouter."}
                    
                # Clean markdown backticks if any
                if content.startswith("```"):
                    content = re.sub(r"^```(?:json)?\n", "", content)
                    content = re.sub(r"\n```$", "", content)
                    
                evaluation = json.loads(content)
                return evaluation
                
            elif response.status_code == 429:
                if attempt == max_retries - 1:
                    raise RuntimeError(f"OpenRouter rate limit exceeded after {max_retries} attempts.")
                print(f"\n[WARNING] OpenRouter rate limit (429) hit. Waiting {base_wait}s before retrying (Attempt {attempt + 1}/{max_retries})...")
                time.sleep(base_wait)
                
            else:
                err_text = response.text
                raise RuntimeError(f"OpenRouter API error: {response.status_code} - {err_text}")
                
        except Exception as e:
            if attempt == max_retries - 1:
                raise RuntimeError(f"Evaluator API call failed: {str(e)}")
            print(f"\n[WARNING] API call error: {str(e)}. Waiting {base_wait}s before retrying (Attempt {attempt + 1}/{max_retries})...")
            time.sleep(base_wait)
            
    return {"score": 1, "reasoning": "ERROR: Evaluation failed."}
