import re
import uuid
import time
import logging
import sqlite3
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from vanna_setup import get_agent, DB_PATH

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("nl2sql")

DANGEROUS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|REPLACE|EXEC|EXECUTE"
    r"|GRANT|REVOKE|SHUTDOWN|xp_|sp_)\b", re.IGNORECASE,
)
SYSTEM_TABLES = re.compile(
    r"\b(sqlite_master|sqlite_sequence|sqlite_stat\d?|information_schema)\b",
    re.IGNORECASE,
)

def validate_sql(sql: str) -> tuple[bool, str]:
    stripped = sql.strip()
    if not re.match(r"^\s*SELECT\b", stripped, re.IGNORECASE):
        return False, "Only SELECT queries are permitted."
    if DANGEROUS.search(stripped):
        return False, "Query contains a disallowed keyword."
    if SYSTEM_TABLES.search(stripped):
        return False, "Access to system tables is not permitted."
    return True, ""

_CACHE: dict[str, dict] = {}
MAX_CACHE = 100

def cache_get(q: str): return _CACHE.get(q.strip().lower())
def cache_set(q: str, v: dict):
    if len(_CACHE) >= MAX_CACHE:
        _CACHE.pop(next(iter(_CACHE)))
    _CACHE[q.strip().lower()] = v

_RATE: dict[str, list[float]] = {}
def check_rate(ip: str) -> bool:
    now = time.time()
    ts = [t for t in _RATE.get(ip, []) if t > now - 60]
    if len(ts) >= 20:
        _RATE[ip] = ts
        return False
    ts.append(now)
    _RATE[ip] = ts
    return True

app = FastAPI(title="NL2SQL Clinic API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_methods=["*"], allow_headers=["*"])

class ChatRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=500,
                          example="Show me the top 5 patients by total spending")

class ChatResponse(BaseModel):
    message:    str
    sql_query:  str | None            = None
    columns:    list[str] | None      = None
    rows:       list[list[Any]] | None = None
    row_count:  int | None            = None
    chart:      dict | None           = None
    chart_type: str | None            = None
    cached:     bool                  = False
    error:      str | None            = None


def _extract_from_components(components: list) -> dict:
    result = dict(message="", sql_query=None, columns=None,
                  rows=None, row_count=None, chart=None,
                  chart_type=None, error=None)
    
    for i, ui in enumerate(components):
        rich   = getattr(ui, "rich_component", None)
        simple = getattr(ui, "simple_component", None)
        logger.info("COMPONENT[%d] rich_type=%s | simple_type=%s | rich_fields=%s",
            i,
            str(getattr(rich,   "type", None)),
            str(getattr(simple, "type", None)),
            str({k: str(v)[:80] for k, v in (rich.model_dump() if rich else {}).items()
                 if k in ("rows","columns","content","message","title","description","config","text")})
        )

    for ui in components:
        rich   = getattr(ui, "rich_component", None)
        simple = getattr(ui, "simple_component", None)

        # ── Extract SQL from simple_component.text (CSV preview from RunSqlTool) ── #
        if simple is not None:
            text = getattr(simple, "text", "") or ""
            # RunSqlTool puts CSV + "Results saved to file:" in simple text
            # We don't use this for SQL — Gemini generates the SQL separately

        if rich is None:
            continue

        rtype = str(getattr(rich, "type", "")).lower()

        # ── DataFrameComponent → rows are list of dicts ─────────────────── #
        if "dataframe" in rtype:
            cols = getattr(rich, "columns", None)
            rows = getattr(rich, "rows", None)       # list of dicts!
            if cols:
                result["columns"] = list(cols)
            if rows is not None:
                if rows and isinstance(rows[0], dict):
                    # Convert list of dicts → list of lists (matching column order)
                    col_list = result["columns"] or list(rows[0].keys())
                    result["columns"]   = col_list
                    result["rows"]      = [[r.get(c) for c in col_list] for r in rows]
                else:
                    result["rows"] = [list(r) for r in rows]
                result["row_count"] = len(result["rows"])

        # ── RichTextComponent → final LLM summary message ───────────────── #
        elif "text" in rtype:
            content = getattr(rich, "content", None)
            if content and not result["message"]:
                result["message"] = str(content)

        # ── ArtifactComponent → may carry SQL ────────────────────────────── #
        elif "artifact" in rtype:
            content = str(getattr(rich, "content", "") or "")
            if "SELECT" in content.upper() and not result["sql_query"]:
                result["sql_query"] = content.strip()

        # ── ChartComponent → Plotly config ───────────────────────────────── #
        elif "chart" in rtype:
            result["chart"]      = getattr(rich, "config", None)
            result["chart_type"] = getattr(rich, "chart_type", None)

        # ── NotificationComponent → error message ────────────────────────── #
        elif "notification" in rtype:
            level = str(getattr(rich, "level", "")).lower()
            msg   = getattr(rich, "message", None)
            if msg and level == "error" and not result["error"]:
                result["error"]   = str(msg)
                result["message"] = str(msg)

    # ── Extract SQL from the LLM's RichText content if not found elsewhere ── #
    # Gemini puts the generated SQL inside the markdown text block
    if not result["sql_query"] and result["message"]:
        sql_match = re.search(
            r"```sql\s*(SELECT[\s\S]+?)```", result["message"], re.IGNORECASE
        )
        if sql_match:
            result["sql_query"] = sql_match.group(1).strip()

    return result


@app.post("/chat", response_model=ChatResponse)
async def chat(request: Request, body: ChatRequest):
    ip = request.client.host if request.client else "unknown"

    if not check_rate(ip):
        raise HTTPException(429, "Too many requests. Please wait.")

    question = body.question.strip()
    logger.info("QUESTION | ip=%s | %s", ip, question)

    hit = cache_get(question)
    if hit:
        logger.info("CACHE HIT | %s", question)
        return ChatResponse(**{**hit, "cached": True})

    # ── Step 1: Ask Gemini to generate SQL only (no tool call needed) ─── #
    try:
        from google import genai
        from google.genai import types as gt
        import os

        api_key = os.getenv("GOOGLE_API_KEY")
        client  = genai.Client(api_key=api_key)

        _, memory = get_agent()

        prompt = f"""You are a SQLite SQL expert for a medical clinic database.

TABLES:
- patients(id, first_name, last_name, email, phone, date_of_birth, gender, city, registered_date)
- doctors(id, name, specialization, department, phone)
- appointments(id, patient_id, doctor_id, appointment_date, status, notes)
  status: Scheduled | Completed | Cancelled | No-Show
- treatments(id, appointment_id, treatment_name, cost, duration_minutes)
- invoices(id, patient_id, invoice_date, total_amount, paid_amount, status)
  status: Paid | Pending | Overdue

RULES:
- Use ONLY the tables above. No 'transactions', 'bills', 'visits'.
- patients.id is the primary key (not patient_id)
- No column called patient_name — use first_name, last_name
- No column called doctor_name — use doctors.name
- Return ONLY the raw SQL query, no explanation, no markdown, no backticks.

Question: {question}
SQL:"""

        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=gt.GenerateContentConfig(temperature=0.0),
        )
        sql = response.text.strip().strip("`").strip()
        # Strip markdown sql fences if present
        if sql.lower().startswith("sql"):
            sql = sql[3:].strip()

        logger.info("GENERATED SQL | %s", sql)

    except Exception as exc:
        logger.error("SQL GENERATION ERROR | %s", exc, exc_info=True)
        return ChatResponse(
            message="Failed to generate SQL. Please try again.",
            error=str(exc),
        )

    # ── Step 2: Validate SQL ─────────────────────────────────────────── #
    valid, reason = validate_sql(sql)
    if not valid:
        logger.warning("SQL REJECTED | %s", reason)
        return ChatResponse(
            message=f"Query rejected for safety: {reason}",
            sql_query=sql, error=reason,
        )

    # ── Step 3: Execute SQL directly against SQLite ───────────────────── #
    try:
        import sqlite3, pandas as pd
        conn = sqlite3.connect(DB_PATH)
        df   = pd.read_sql_query(sql, conn)
        conn.close()

        columns   = list(df.columns)
        rows      = df.where(df.notna(), other=None).values.tolist()
        rows      = [[v.item() if hasattr(v, 'item') else v for v in row] for row in rows]
        row_count = len(rows)
        logger.info("QUERY OK | rows=%d cols=%s", row_count, columns)

    except Exception as exc:
        logger.error("SQL EXECUTION ERROR | %s | %s", sql, exc)
        return ChatResponse(
            message=f"SQL execution failed: {exc}",
            sql_query=sql, error=str(exc),
        )

    # ── Step 4: Generate human summary ───────────────────────────────── #
    try:
        preview = df.head(5).to_string(index=False)
        summary_prompt = (
            f"The user asked: '{question}'\n"
            f"SQL returned {row_count} rows. First rows:\n{preview}\n"
            f"Write a single concise sentence summarising the result."
        )
        summary_resp = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=summary_prompt,
            config=gt.GenerateContentConfig(temperature=0.3),
        )
        message = summary_resp.text.strip()
    except Exception:
        message = f"Query returned {row_count} row(s)." if row_count else "No data found."

    # ── Step 5: Generate Plotly chart ────────────────────────────────── #
    chart      = None
    chart_type = None
    try:
        if row_count > 0 and len(columns) >= 2:
            import plotly.express as px
            numeric_cols = df.select_dtypes(include="number").columns.tolist()
            text_cols    = df.select_dtypes(exclude="number").columns.tolist()
            if numeric_cols and text_cols:
                fig        = px.bar(df, x=text_cols[0], y=numeric_cols[0],
                                    title=question)
                chart      = fig.to_dict()
                chart_type = "bar"
    except Exception:
        pass

    response_data = dict(
        message=message, sql_query=sql, columns=columns,
        rows=rows, row_count=row_count,
        chart=chart, chart_type=chart_type,
        cached=False, error=None,
    )
    cache_set(question, response_data)
    logger.info("RESPONSE | rows=%d | sql=%s", row_count, sql[:80])
    return ChatResponse(**response_data)

@app.post("/debug")
async def debug(request: Request, body: ChatRequest):
    """Temporary endpoint to inspect raw agent components."""
    from vanna.core.user import User, RequestContext
    req_ctx = RequestContext(
        user=User(id="default", name="Clinic Staff"),
        metadata={},
    )
    agent, _ = get_agent()
    components = []
    async for component in agent.send_message(
        request_context=req_ctx,
        message=body.question,
        conversation_id=str(uuid.uuid4()),
    ):
        components.append(component)

    dump = []
    for i, ui in enumerate(components):
        rich   = getattr(ui, "rich_component", None)
        simple = getattr(ui, "simple_component", None)
        dump.append({
            "index": i,
            "rich_type":   str(getattr(rich,   "type", None)),
            "rich_fields": {k: str(v)[:200] for k, v in (rich.model_dump().items() if rich else {}).items()},
            "simple_type": str(getattr(simple, "type", None)),
            "simple_fields": {k: str(v)[:200] for k, v in (simple.model_dump().items() if simple else {}).items()},
        })
    return {"component_count": len(components), "components": dump}

@app.get("/health")
async def health():
    db_status = "disconnected"
    try:
        conn = sqlite3.connect(DB_PATH, timeout=2)
        conn.execute("SELECT 1")
        conn.close()
        db_status = "connected"
    except Exception as exc:
        logger.error("DB health check failed: %s", exc)

    return {"status": "ok", "database": db_status,
            "agent_memory_items": 15, "cache_size": len(_CACHE)}


@app.get("/", include_in_schema=False)
async def root():
    return {"message": "NL2SQL Clinic API running. Visit /docs for Swagger UI."}