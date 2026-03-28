# NL2SQL Clinic API

An AI-powered Natural Language to SQL chatbot built with **Vanna AI 2.0** and **FastAPI**. Ask questions in plain English about a clinic's patients, doctors, appointments, treatments, and invoices — no SQL required.

---

## Architecture Overview

```
User Question (English)
        │
        ▼
FastAPI  /chat  endpoint
        │
        ▼
Vanna 2.0 Agent
  ├─ LLM Service  (Gemini / Groq / Ollama)
  ├─ DemoAgentMemory  (few-shot examples)
  ├─ RunSqlTool  → SqliteRunner  → clinic.db
  └─ VisualizeDataTool  → Plotly chart
        │
        ▼
SQL Validation (SELECT-only guard)
        │
        ▼
JSON Response  { message, sql_query, columns, rows, chart, … }
```

---

## Tech Stack

| Technology | Version | Purpose |
|---|---|---|
| Python | 3.10+ | Backend language |
| Vanna | 2.0.x | AI Agent for NL2SQL |
| FastAPI | Latest | REST API framework |
| SQLite | Built-in | Database |
| Google Gemini / Groq / Ollama | — | LLM for SQL generation |
| Plotly | Latest | Chart generation |

**LLM Provider used in this submission:** Google Gemini (`gemini-2.5-flash`)

---

## Setup Instructions

### 1. Clone the repository

```bash
git clone https://github.com/your-username/nl2sql-clinic.git
cd nl2sql-clinic
```

### 2. Create a virtual environment (recommended)

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Open `.env` and fill in your API key:

```env
LLM_PROVIDER=gemini
GOOGLE_API_KEY=your-api-key-here     # from https://aistudio.google.com/apikey
```

> **Using Groq instead?** Set `LLM_PROVIDER=groq` and `GROQ_API_KEY=...`.  
> **Using Ollama?** Set `LLM_PROVIDER=ollama`, install the Ollama app, and run `ollama pull llama3`.

### 5. Create the database

```bash
python setup_database.py
```

Expected output:
```
✅ clinic.db created successfully!
   Created 200 patients, 15 doctors, 500 appointments, 350 treatments, 300 invoices
```

### 6. Seed agent memory

```bash
python seed_memory.py
```

### 7. Start the API server

```bash
uvicorn main:app --port 8000 --reload
```

Visit **http://localhost:8000/docs** for the interactive Swagger UI.

---

## One-Command Setup

```bash
pip install -r requirements.txt && \
python setup_database.py && \
python seed_memory.py && \
uvicorn main:app --port 8000
```

---

## API Documentation

### POST `/chat`

Ask a question in plain English.

**Request:**
```json
{
  "question": "Show me the top 5 patients by total spending"
}
```

**Response:**
```json
{
  "message": "Here are the top 5 patients by total spending.",
  "sql_query": "SELECT p.first_name, p.last_name, SUM(i.total_amount) AS total_spending FROM patients p JOIN invoices i ON i.patient_id = p.id GROUP BY p.id ORDER BY total_spending DESC LIMIT 5",
  "columns": ["first_name", "last_name", "total_spending"],
  "rows": [["John", "Smith", 14500.0], ["Jane", "Doe", 13200.0]],
  "row_count": 5,
  "chart": { "data": [...], "layout": {...} },
  "chart_type": "bar",
  "cached": false,
  "error": null
}
```

**Validation rules:**
- `question` must be between 3 and 500 characters.
- Generated SQL must be a `SELECT` statement — no `INSERT`, `UPDATE`, `DELETE`, `DROP`, etc.

---

### GET `/health`

Returns API and database status.

```json
{
  "status": "ok",
  "database": "connected",
  "agent_memory_items": 15,
  "cache_size": 3
}
```

---

## Features

- **SQL Validation** — Only `SELECT` queries are executed. DML, DDL, and system-table access are blocked.
- **Response Caching** — Repeated questions are served from an in-memory cache (no redundant LLM calls).
- **Rate Limiting** — 20 requests per minute per IP address.
- **Structured Logging** — Every question, SQL, and error is logged with timestamps.
- **Chart Generation** — Plotly figures are returned for visualisation queries.
- **Error Handling** — Friendly messages for invalid SQL, empty results, and agent failures.

---

## Project Structure

```
project/
├── setup_database.py   # Creates schema + inserts dummy data
├── seed_memory.py      # Seeds 15 Q-SQL pairs into DemoAgentMemory
├── vanna_setup.py      # Vanna 2.0 Agent initialisation
├── main.py             # FastAPI application
├── requirements.txt    # Python dependencies
├── .env.example        # Environment variable template
├── README.md           # This file
├── RESULTS.md          # Test results for 20 benchmark questions
└── clinic.db           # Generated SQLite database
```

---

## Troubleshooting

| Problem | Solution |
|---|---|
| `EnvironmentError: GOOGLE_API_KEY is not set` | Copy `.env.example` to `.env` and add your key |
| `ModuleNotFoundError: vanna` | Run `pip install -r requirements.txt` |
| `clinic.db not found` | Run `python setup_database.py` first |
| Ollama connection refused | Ensure Ollama app is running and the model is pulled: `ollama pull llama3` |
| Wrong import paths | Make sure you installed `vanna>=2.0.0`, NOT the old 0.x version |
