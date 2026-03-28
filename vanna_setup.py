import os
from dotenv import load_dotenv

load_dotenv()

DB_PATH      = os.getenv("DB_PATH", "clinic.db")
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini").lower()


def _build_llm_service():
    if LLM_PROVIDER == "gemini":
        from vanna.integrations.google import GeminiLlmService
        from google.genai import types as genai_types

        api_key = os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise EnvironmentError("GOOGLE_API_KEY is not set.")

        return GeminiLlmService(
            model="gemini-2.5-flash",
            api_key=api_key,
            temperature=0.0,   # deterministic
            tool_config=genai_types.ToolConfig(
                function_calling_config=genai_types.FunctionCallingConfig(
                    mode="ANY",   # force Gemini to always call a tool
                )
            ),
        )

    else:
        raise ValueError(f"Unknown LLM_PROVIDER '{LLM_PROVIDER}'. Choose: gemini, groq, ollama")


def create_agent():
    from vanna import Agent, AgentConfig
    from vanna.core.registry import ToolRegistry
    from vanna.core.user import UserResolver, User, RequestContext
    from vanna.tools import RunSqlTool, VisualizeDataTool
    from vanna.tools.agent_memory import (
        SaveQuestionToolArgsTool,
        SearchSavedCorrectToolUsesTool,
    )
    from vanna.integrations.sqlite import SqliteRunner
    from vanna.integrations.local.agent_memory import DemoAgentMemory
    from vanna.core.system_prompt import DefaultSystemPromptBuilder

    llm_service = _build_llm_service()

    db_runner = SqliteRunner(database_path=DB_PATH)

    memory = DemoAgentMemory(max_items=1000)

    db_tool      = RunSqlTool(sql_runner=db_runner)
    viz_tool     = VisualizeDataTool()
    # save_tool    = SaveQuestionToolArgsTool()
    # search_tool  = SearchSavedCorrectToolUsesTool()

    registry = ToolRegistry()
    registry.register_local_tool(db_tool,     access_groups=['users'])
    registry.register_local_tool(viz_tool,    access_groups=['users'])
    # registry.register_local_tool(save_tool,   access_groups=['users'])
    # registry.register_local_tool(search_tool, access_groups=['users'])

    class DefaultUserResolver(UserResolver):
        async def resolve_user(self, request_context: RequestContext) -> User:
            return User(id="default", name="Clinic Staff")

    SCHEMA_PROMPT = (
        "You are a medical clinic SQL analyst using SQLite.\n\n"
        "EXACT TABLE DEFINITIONS (use ONLY these):\n\n"
        "CREATE TABLE patients (\n"
        "  id INTEGER PRIMARY KEY,\n"
        "  first_name TEXT, last_name TEXT, email TEXT, phone TEXT,\n"
        "  date_of_birth DATE, gender TEXT, city TEXT, registered_date DATE\n"
        ");\n\n"
        "CREATE TABLE doctors (\n"
        "  id INTEGER PRIMARY KEY,\n"
        "  name TEXT, specialization TEXT, department TEXT, phone TEXT\n"
        ");\n\n"
        "CREATE TABLE appointments (\n"
        "  id INTEGER PRIMARY KEY,\n"
        "  patient_id INTEGER, doctor_id INTEGER,\n"
        "  appointment_date DATETIME,\n"
        "  status TEXT,\n"
        "  notes TEXT\n"
        ");\n\n"
        "CREATE TABLE treatments (\n"
        "  id INTEGER PRIMARY KEY,\n"
        "  appointment_id INTEGER, treatment_name TEXT,\n"
        "  cost REAL, duration_minutes INTEGER\n"
        ");\n\n"
        "CREATE TABLE invoices (\n"
        "  id INTEGER PRIMARY KEY,\n"
        "  patient_id INTEGER, invoice_date DATE,\n"
        "  total_amount REAL, paid_amount REAL,\n"
        "  status TEXT\n"
        ");\n\n"
        "CRITICAL RULES:\n"
        "1. NEVER use tables: 'transactions', 'bills', 'visits', 'payments' — they DO NOT EXIST\n"
        "2. patients primary key is 'id' — join with invoices.patient_id = patients.id\n"
        "3. No column 'patient_name' — use first_name, last_name\n"
        "4. No column 'doctor_name' — use doctors.name\n"
        "5. SELECT only — never INSERT, UPDATE, DELETE, DROP\n"
        "6. SQLite date syntax: strftime('%Y-%m', col), date('now', '-1 month')\n\n"
        "MANDATORY WORKFLOW — follow this EVERY time without exception:\n"
        "Step 1: Call run_sql with the correct SELECT query. ALWAYS do this. Never skip it.\n"
        "Step 2: After run_sql succeeds, write a short summary of the results.\n"
        "Step 3: Call save_question_tool_args to save the successful query.\n\n"
        "NEVER respond with only text. ALWAYS call run_sql first.\n"
    )

    config = AgentConfig()  

    agent = Agent(
        llm_service=llm_service,
        tool_registry=registry,
        agent_memory=memory,
        user_resolver=DefaultUserResolver(),
        config=config,
        system_prompt_builder=DefaultSystemPromptBuilder(base_prompt=SCHEMA_PROMPT),  
    )

    return agent, memory


_agent_instance = None
_memory_instance = None


def get_agent():
    global _agent_instance, _memory_instance
    if _agent_instance is None:
        _agent_instance, _memory_instance = create_agent()
    return _agent_instance, _memory_instance