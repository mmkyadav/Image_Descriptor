import os
import sys
from typing import Optional
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

# Ensure stdout and stderr use UTF-8 encoding on Windows to prevent 'charmap' errors
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

from utils import describe_image, evaluate_description

app = FastAPI(
    title="LLM Image Describer Backend",
    description="A FastAPI backend that uses Google's Gemini Vision API to describe images.",
    version="1.0.0"
)

# Enable CORS to allow the frontend to communicate with the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Adjust for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class HealthResponse(BaseModel):
    status: str
    gemini_configured: bool
    model: str

@app.get("/", tags=["General"])
async def root():
    return {
        "message": "Welcome to the LLM Image Describer API!",
        "docs_url": "/docs",
        "health_url": "/health"
    }

@app.get("/health", response_model=HealthResponse, tags=["General"])
async def health():
    api_key_exists = bool(os.getenv("GEMINI_API_KEY"))
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    return HealthResponse(
        status="healthy",
        gemini_configured=api_key_exists,
        model=model
    )

@app.post("/describe", tags=["Vision"])
async def analyze_image(
    file: UploadFile = File(...),
    prompt: str = Form(""),
    model_override: Optional[str] = Form(None)
):
    # Validate file type
    content_type = file.content_type
    if not content_type or not content_type.startswith("image/"):
        raise HTTPException(
            status_code=400, 
            detail="Invalid file type. Please upload an image file (PNG, JPEG, WEBP)."
        )
        
    # Read file content
    try:
        image_bytes = await file.read()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read uploaded file: {str(e)}")
        
    # Check if API key is configured
    if not os.getenv("GEMINI_API_KEY"):
        raise HTTPException(
            status_code=500,
            detail="GEMINI_API_KEY is not configured on the backend. Please check the backend .env file."
        )
        
    # Call the vision model description utility
    try:
        description = describe_image(
            image_bytes=image_bytes,
            mime_type=content_type,
            user_prompt=prompt,
            model_name=model_override
        )
        return {
            "filename": file.filename,
            "content_type": content_type,
            "description": description
        }
    except ValueError as val_err:
        raise HTTPException(status_code=400, detail=str(val_err))
    except RuntimeError as run_err:
        raise HTTPException(status_code=502, detail=str(run_err))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"An unexpected error occurred: {str(e)}")

class EvaluationRequest(BaseModel):
    ground_truth: str
    generated: str
    model_override: Optional[str] = "gemini-1.5-flash"

@app.post("/evaluate", tags=["Evaluation"])
async def evaluate(req: EvaluationRequest):
    # Check if API key is configured
    if not os.getenv("GEMINI_API_KEY"):
        raise HTTPException(
            status_code=500,
            detail="GEMINI_API_KEY is not configured on the backend. Please check the backend .env file."
        )
    try:
        model_name = req.model_override or "gemini-1.5-flash"
        res = evaluate_description(
            ground_truth=req.ground_truth,
            generated=req.generated,
            model_name=model_name
        )
        return res
    except ValueError as val_err:
        raise HTTPException(status_code=400, detail=str(val_err))
    except RuntimeError as run_err:
        raise HTTPException(status_code=502, detail=str(run_err))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"An unexpected error occurred: {str(e)}")

if __name__ == "__main__":
    port = int(os.getenv("PORT", 8001))
    uvicorn.run("main:app", host="127.0.0.1", port=port, reload=True)
