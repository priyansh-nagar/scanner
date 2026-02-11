import json
import os
import re
from io import BytesIO
from typing import Any, Dict
from urllib import error as urlerror
from urllib import request as urlrequest

from docx import Document
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pypdf import PdfReader


app = FastAPI(title="AI Contract Risk Scanner API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SYSTEM_PROMPT = """
You are a legal contract risk analyst for non-lawyers.

Your job:
1. Detect risky clauses and practical consequences in this contract text.
2. Focus on these clauses: non_compete, arbitration, liability, termination,
   ip_ownership, data_privacy, auto_renewal.
3. Explain in plain English for an 18-year-old. Avoid legal jargon.
4. For each detected clause, include: present (true/false), risk (LOW/MEDIUM/HIGH),
   why_it_matters, and consequence_to_signer.
5. Return red flags as concrete warning items.
6. Give overall risk_level (LOW/MEDIUM/HIGH), safety_score (0-100 where higher = safer),
   short_summary (exactly 5 bullets), plain_english_explanation, and red_flags.

Rules:
- Be a risk detector, not a generic summarizer.
- If a clause is missing, set present=false and use risk=LOW unless context suggests hidden risk.
- Identify imbalance of power and one-sided terms.
- Keep consequences realistic and practical.
- Output STRICT JSON only, no markdown.

JSON shape:
{
  "risk_level": "LOW|MEDIUM|HIGH",
  "safety_score": 0,
  "short_summary": ["...", "...", "...", "...", "..."],
  "plain_english_explanation": "...",
  "red_flags": ["..."],
  "clauses": {
    "non_compete": {
      "present": true,
      "risk": "LOW|MEDIUM|HIGH",
      "why_it_matters": "...",
      "consequence_to_signer": "..."
    },
    "arbitration": {"present": true, "risk": "LOW|MEDIUM|HIGH", "why_it_matters": "...", "consequence_to_signer": "..."},
    "liability": {"present": true, "risk": "LOW|MEDIUM|HIGH", "why_it_matters": "...", "consequence_to_signer": "..."},
    "termination": {"present": true, "risk": "LOW|MEDIUM|HIGH", "why_it_matters": "...", "consequence_to_signer": "..."},
    "ip_ownership": {"present": true, "risk": "LOW|MEDIUM|HIGH", "why_it_matters": "...", "consequence_to_signer": "..."},
    "data_privacy": {"present": true, "risk": "LOW|MEDIUM|HIGH", "why_it_matters": "...", "consequence_to_signer": "..."},
    "auto_renewal": {"present": true, "risk": "LOW|MEDIUM|HIGH", "why_it_matters": "...", "consequence_to_signer": "..."}
  }
}
""".strip()


def extract_text_from_pdf(data: bytes) -> str:
    """Extract all text from a PDF file."""
    reader = PdfReader(BytesIO(data))
    pages = [(page.extract_text() or "") for page in reader.pages]
    return "\n".join(pages).strip()


def extract_text_from_docx(data: bytes) -> str:
    """Extract all text from a DOCX file."""
    doc = Document(BytesIO(data))
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    return "\n".join(paragraphs).strip()


def extract_contract_text(upload: UploadFile | None, pasted_text: str | None) -> str:
    """Extract text from supported file types or fallback to pasted text."""
    if pasted_text and pasted_text.strip():
        return pasted_text.strip()

    if not upload:
        raise HTTPException(status_code=400, detail="Please upload a file or paste contract text.")

    data = upload.file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    filename = (upload.filename or "").lower()

    if filename.endswith(".pdf"):
        text = extract_text_from_pdf(data)
    elif filename.endswith(".docx"):
        text = extract_text_from_docx(data)
    elif filename.endswith(".txt"):
        text = data.decode("utf-8", errors="ignore")
    else:
        raise HTTPException(status_code=400, detail="Unsupported file type. Use PDF, DOCX, or pasted text.")

    if not text.strip():
        raise HTTPException(status_code=400, detail="Could not extract readable text from the contract.")

    return text.strip()


def call_openai_compatible(contract_text: str) -> Dict[str, Any]:
    """Call an OpenAI-compatible API and return parsed JSON analysis."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="OPENAI_API_KEY is not set.")

    base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    payload = {
        "model": model,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"Analyze this contract:\n\n{contract_text[:45000]}",
            },
        ],
    }

    req = urlrequest.Request(
        url=f"{base_url.rstrip('/')}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )

    try:
        with urlrequest.urlopen(req, timeout=90) as response:
            response_body = response.read().decode("utf-8")
            raw = json.loads(response_body)
    except urlerror.HTTPError as exc:
        error_text = exc.read().decode("utf-8", errors="ignore")
        raise HTTPException(status_code=502, detail=f"AI provider error: {error_text}") from exc
    except Exception as exc:  # noqa: BLE001 - return clean error to client
        raise HTTPException(status_code=502, detail=f"Could not reach AI provider: {exc}") from exc

    content = raw.get("choices", [{}])[0].get("message", {}).get("content", "")
    if not content:
        raise HTTPException(status_code=502, detail="AI provider returned an empty response.")

    try:
        parsed = json.loads(content)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", content, flags=re.DOTALL)
        if not match:
            raise HTTPException(status_code=502, detail="AI response was not valid JSON.")
        parsed = json.loads(match.group(0))

    return parsed


@app.get("/health")
def health_check() -> Dict[str, str]:
    return {"status": "ok"}


@app.post("/analyze")
def analyze_contract(file: UploadFile | None = File(default=None), text: str | None = Form(default=None)) -> Dict[str, Any]:
    contract_text = extract_contract_text(file, text)
    if len(contract_text) < 50:
        raise HTTPException(status_code=400, detail="Contract text is too short to analyze reliably.")

    report = call_openai_compatible(contract_text)
    return {
        "report": report,
        "metadata": {
            "char_count": len(contract_text),
            "source": "text" if text and text.strip() else "file",
        },
    }
