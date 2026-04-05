# Claims Audit Engine

Claims Audit Engine is a full-stack prototype for analyzing health insurance policies and auditing hospital bills against uploaded policy documents.

It combines:

- a FastAPI backend for auth, policy ingestion, policy Q&A, and claim audit APIs
- a React + Vite frontend for the user workflow
- Google Gemini models for embeddings, OCR-style bill extraction, and answer generation
- ChromaDB for vector search over policy clauses
- SQLite for app state, users, sessions, uploaded documents, and clause metadata

## What It Does

The app supports a simple end-to-end flow:

1. A user registers or logs in.
2. The user uploads one or more policy PDFs.
3. The backend parses each policy into chunks, enriches them with metadata, and stores them in ChromaDB plus SQLite.
4. The user can ask coverage questions about the uploaded policy set.
5. The user can upload a hospital bill image.
6. The backend extracts structured bill data, retrieves relevant clauses, and returns a line-by-line audit result.

## Key Features

- User-scoped authentication and session tokens
- Policy PDF upload and indexing
- Policy clause parsing with metadata such as rule type, page number, paragraph number, benefit name, waiting period, and coverage scope
- Hybrid policy retrieval using structured metadata and vector search
- Policy Q&A with citations
- Claim audit with per-line approval, rejection, or manual review
- Animated frontend workflow for authentication, policy management, policy Q&A, and claim audit

## Architecture

### Backend

The backend lives under `backend/app`.

- `api/`
  Exposes the HTTP routes.
- `services/`
  Holds document parsing, retrieval, policy Q&A, bill extraction, and claim adjudication logic.
- `repositories/`
  Encapsulates SQLite reads and writes.
- `core/`
  Contains config, security helpers, and file storage helpers.
- `db/`
  Initializes the SQLite schema.
- `models/`
  Defines request and response models.

### Frontend

The frontend lives under `frontend/src`.

- `components/`
  Authentication, policy upload/index, policy Q&A, and claim audit UI
- `context/`
  App-wide auth state
- `utils/`
  Shared API request helper with timeout support

### Storage

- `backend/app_state.db`
  SQLite application state
- `data/chroma_db/`
  Chroma vector store persistence
- `data/users/<user_id>/policies/`
  Uploaded policy PDFs
- `data/users/<user_id>/bills/`
  Uploaded bill images

## How The Pipeline Works

### Policy Ingestion

When a policy PDF is uploaded:

1. The file is stored under `data/users/<user_id>/policies/`.
2. Docling parses the PDF into semantic chunks.
3. The parser adds metadata like page, paragraph, rule type, and keywords.
4. A global context chunk is created for broad exclusions and policy-wide conditions.
5. Chunks are embedded with Gemini embeddings and stored in ChromaDB.
6. Clause metadata is stored in SQLite for deterministic filtering and auditing.

### Policy Q&A

When a user asks a question:

1. The system retrieves relevant clauses using a hybrid retrieval pipeline.
2. It ranks the best matching chunks.
3. It builds citations from the matched clauses.
4. It generates a short answer and flags low-confidence responses for manual review.

### Claim Audit

When a bill image is uploaded:

1. Gemini extracts structured bill data into a `HospitalBill` schema.
2. The system retrieves relevant policy clauses for each line item.
3. A lightweight adjudicator determines `APPROVED`, `PARTIAL`, `REJECTED`, or `PENDING`.
4. The API returns an evidence-backed result for each line item.

## Tech Stack

### Backend

- FastAPI
- Python
- SQLite
- ChromaDB
- LangChain
- Docling
- Gemini embeddings and chat models

### Frontend

- React 18
- Vite
- TanStack Query
- Framer Motion
- Lucide React

## Prerequisites

- Python 3.11+ recommended
- Node.js 18+ recommended
- npm
- A Google Gemini API key

## Environment Variables

Create a root `.env` file for local development.

Required:

```env
GOOGLE_API_KEY=your_google_api_key_here
```

Optional:

```env
GEMINI_API_KEY=your_google_api_key_here
FRONTEND_ORIGINS=http://127.0.0.1:5173,http://localhost:5173
SESSION_LIFETIME_DAYS=7
```

Notes:

- `GOOGLE_API_KEY` or `GEMINI_API_KEY` is needed for embeddings, bill extraction, and answer generation.
- `FRONTEND_ORIGINS` controls the backend CORS allowlist.

## Local Setup

### 1. Clone and enter the project

```bash
git clone <your-repo-url>
cd claims-audit-engine
```

### 2. Set up the backend

```bash
python -m venv backend/venv
backend\venv\Scripts\activate
pip install -r backend/requirements.txt
```

Run the API:

```bash
uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

### 3. Set up the frontend

```bash
cd frontend
npm install
npm run dev
```

By default the frontend expects the backend at:

```text
http://127.0.0.1:8000
```

You can override that with:

```env
VITE_API_URL=http://127.0.0.1:8000
```

## API Overview

### Auth

- `POST /auth/register`
- `POST /auth/login`
- `GET /me`
- `POST /auth/logout`

### Policies

- `POST /policies/upload`
- `GET /policies`
- `DELETE /policies/{document_id}`
- `POST /policies/ask`

### Claims

- `POST /claims/audit`

### Legacy

- `POST /audit`
  Returns `410 Gone` and points clients to the authenticated claim audit flow.

## Typical Usage

1. Start backend and frontend.
2. Register a user in the UI.
3. Upload one or more policy PDFs in the Policy Index panel.
4. Ask a question in Policy Q&A.
5. Upload a bill image in Claim Audit.
6. Review line-item decisions and evidence.

## Project Structure

```text
claims-audit-engine/
|-- backend/
|   |-- app/
|   |   |-- api/
|   |   |-- core/
|   |   |-- db/
|   |   |-- models/
|   |   |-- repositories/
|   |   `-- services/
|   |-- requirements.txt
|   `-- tests/
|-- data/
|   |-- chroma_db/
|   `-- users/
|-- frontend/
|   |-- src/
|   |   |-- components/
|   |   |-- context/
|   |   `-- utils/
|   |-- package.json
|   `-- vite.config.js
|-- notebooks/
`-- README.md
```

## Testing

Backend tests currently live in:

```bash
python -m unittest backend.tests.test_rules
```

## Current Limitations

This project is a strong prototype, but not production-ready yet.

- Only image-based hospital bills are supported for extraction right now.
- Policy Q&A depends on Gemini availability for final answer generation.
- Some adjudication and Q&A edge cases still need tightening.
- The frontend auth state is session-only in memory, so refreshing the page signs the user out.
- Dependency versions are not pinned yet.
- There is not yet a full CI pipeline or frontend test suite.

## Known Issues

At the time of writing, the backend test suite exposes two important behavior gaps:

- a no-match claim path can still over-confidently reject instead of falling back to manual review
- policy Q&A can degrade when the external Gemini call fails

Those are good next targets if you plan to harden the project.

## Troubleshooting

### `Invalid or missing access token`

- Log in again from the frontend.
- If you refreshed the page, sign in again because the frontend session is not persisted.

### `Unsupported file type`

- Policy upload expects `.pdf`
- Claim audit currently expects image files like `.jpg`, `.jpeg`, `.png`, `.webp`, or `.bmp`

### Gemini or embedding failures

- Verify `GOOGLE_API_KEY` or `GEMINI_API_KEY` is present in `.env`
- Confirm the key has access to the configured Gemini models

### Frontend cannot reach backend

- Make sure FastAPI is running on `127.0.0.1:8000`
- Make sure the frontend uses the same backend URL via `VITE_API_URL`
- If you changed the frontend origin, update `FRONTEND_ORIGINS`

## Future Improvements

- Add deterministic fallbacks for policy Q&A when the LLM is unavailable
- Improve adjudication confidence thresholds and manual-review routing
- Support PDF bill ingestion
- Add pinned dependencies and lockfiles for the backend
- Add frontend tests and linting
- Add Docker support
- Add CI for tests and builds

## License

Add a license before distributing the project publicly.
