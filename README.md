# LawLens AI

LawLens AI helps people understand legal and government documents. It provides a React and TypeScript web app with a FastAPI backend for PDF upload, OCR, plain-language analysis, key deadline and obligation extraction, and document comparison. AI analysis runs through a locally hosted Ollama model.

## Technology

- Frontend: React, TypeScript, Vite, Tailwind CSS
- Backend: FastAPI, SQLAlchemy, SQLite, PyMuPDF, Tesseract OCR
- AI: Ollama (`qwen2.5:3b`, with `qwen2.5:7b` as a fallback)

## Run locally

### Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

API documentation is available at `http://localhost:8000/docs` and the health endpoint at `http://localhost:8000/api/v1/health`.

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

The Vite development server runs at `http://localhost:5173`.

### Local AI

Install and start [Ollama](https://ollama.com), then pull a supported model:

```powershell
ollama pull qwen2.5:3b
ollama serve
```

Backend and frontend environment variable examples are provided in `backend/.env.example` and `frontend/.env.example`.
