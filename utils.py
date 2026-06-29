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
