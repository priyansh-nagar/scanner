# AI Contract Risk Scanner (LegalTech + AI)

A hackathon-ready website where users upload a contract (PDF, DOCX, or pasted text), and the app returns a legal risk report in plain English.

## Features

- Upload contract file (`.pdf`, `.docx`, `.txt`) or paste full text
- Extract text from PDF/DOCX
- AI identifies key clauses:
  - Non-compete
  - Arbitration
  - Liability
  - Termination
  - Intellectual property ownership
  - Data privacy
  - Auto renewal
- Risk level (`LOW`, `MEDIUM`, `HIGH`)
- Contract safety score (0-100)
- 5-bullet summary
- Red flags
- Plain-English explanations focused on real-world impact

## Tech Stack

- **Frontend**: React + Vite + simple CSS
- **Backend**: FastAPI
- **AI**: OpenAI-compatible chat completions API (`gpt-4o-mini` default)

## Project Structure

```text
backend/
  main.py
  requirements.txt
frontend/
  src/
    App.jsx
    main.jsx
    styles.css
  index.html
  package.json
  vite.config.js
```

## Local Setup

### 1) Backend setup

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Set environment variables:

```bash
export OPENAI_API_KEY="your_key_here"
export OPENAI_BASE_URL="https://api.openai.com/v1"   # optional
export OPENAI_MODEL="gpt-4o-mini"                     # optional
```

Run backend:

```bash
uvicorn main:app --reload --port 8000
```

### 2) Frontend setup

```bash
cd frontend
npm install
npm run dev
```

(Optional) point frontend to another API URL:

```bash
export VITE_API_BASE_URL="http://localhost:8000"
```

## API

### `GET /health`
Returns health check status.

### `POST /analyze`
`multipart/form-data` inputs:
- `file` (optional): PDF/DOCX/TXT
- `text` (optional): pasted contract text

Returns:
- `report`: AI-generated risk analysis JSON
- `metadata`: source and char count

## Demo Notes

- If both file and text are provided, pasted text is prioritized.
- The backend sends a strict legal-risk system prompt so the model acts as a detector (not just a summarizer).
