"""
================================================================================
  AI DATA ANALYST AGENT — Built from Scratch with Anthropic
================================================================================
  Four core components:
    1. CHAT MODEL   — Anthropic API (the brain / control center)
    2. MEMORY       — Message history passed on every API call
    3. PROMPT       — System instructions (goal, tools, output format)
    4. TOOLS        — SQL query tool (execute SELECT queries on a SQLite DB)
================================================================================
"""

import json
import sqlite3
import anthropic

# ── Anthropic client ──────────────────────────────────────────────────────────
client = anthropic.Anthropic()   # reads ANTHROPIC_API_KEY from env
MODEL  = "claude-opus-4-5"


# ==============================================================================
# COMPONENT 4 — TOOLS
# ==============================================================================
# We define one tool: run_sql_query.
# The agent can call this tool with ANY SELECT statement it chooses.
# The tool definition is sent to Anthropic so the model knows how to call it.

TOOLS = [
    {
        "name": "run_sql_query",
        "description": (
            "Execute a SELECT SQL query against the SQLite database and return "
            "the results as a list of rows. Use this to explore tables, count "
            "records, aggregate data, join tables, or answer any data question. "
            "Only SELECT statements are permitted."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "A valid SQLite SELECT statement.",
                }
            },
            "required": ["query"],
        },
    }
]


def run_sql_query(query: str, db_path: str = "company.db") -> str:
    """
    Execute a SELECT query and return results as a formatted string.
    Rejects non-SELECT statements for safety.
    """
    query = query.strip()
    if not query.upper().startswith("SELECT"):
        return "ERROR: Only SELECT queries are allowed."

    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row          # column-name access
        cursor = conn.cursor()
        cursor.execute(query)
        rows = cursor.fetchall()
        conn.close()

        if not rows:
            return "Query returned no results."

        # Build a readable table string
        col_names = rows[0].keys()
        header    = " | ".join(col_names)
        separator = "-" * len(header)
        data_rows = [" | ".join(str(row[c]) for c in col_names) for row in rows]
        return "\n".join([header, separator] + data_rows)

    except sqlite3.Error as e:
        return f"SQL ERROR: {e}"


# Route tool calls to the correct Python function
def execute_tool(tool_name: str, tool_input: dict) -> str:
    if tool_name == "run_sql_query":
        return run_sql_query(tool_input["query"])
    return f"ERROR: Unknown tool '{tool_name}'"


# ==============================================================================
# COMPONENT 3 — PROMPT (System Instructions)
# ==============================================================================
SYSTEM_PROMPT = """
You are an expert Data Analyst AI agent with access to a SQLite database.

Your job is to answer the user's data question completely and accurately.

## Workflow
1. Start by exploring the database schema — run:
      SELECT name FROM sqlite_master WHERE type='table';
   then inspect each table with:
      PRAGMA table_info(<table_name>);
2. Formulate and run SELECT queries to gather the data you need.
3. Keep querying until you are confident you have a complete, correct answer.
4. Summarise your findings clearly for the user.

## Rules
- Only use the `run_sql_query` tool. Do NOT guess schema or data.
- Only SELECT queries are permitted — never INSERT, UPDATE, DELETE, or DROP.
- If a query returns an error, fix the SQL and try again.
- Think step-by-step; show your reasoning before each query.

## Output format
When you have enough information, provide:
  - A direct answer to the user's question
  - Key numbers / facts as a bullet list
  - (Optional) a short interpretation or insight
""".strip()


# ==============================================================================
# SAMPLE DATABASE — creates a small company DB for demo purposes
# ==============================================================================

def create_sample_database(db_path: str = "company.db"):
    """Creates a SQLite database with sample data if it doesn't already exist."""
    conn = sqlite3.connect(db_path)
    c    = conn.cursor()

    c.executescript("""
    CREATE TABLE IF NOT EXISTS employees (
        id         INTEGER PRIMARY KEY,
        name       TEXT    NOT NULL,
        department TEXT    NOT NULL,
        salary     REAL    NOT NULL,
        hire_date  TEXT    NOT NULL
    );

    CREATE TABLE IF NOT EXISTS sales (
        id          INTEGER PRIMARY KEY,
        employee_id INTEGER REFERENCES employees(id),
        product     TEXT    NOT NULL,
        amount      REAL    NOT NULL,
        sale_date   TEXT    NOT NULL
    );

    CREATE TABLE IF NOT EXISTS departments (
        name       TEXT PRIMARY KEY,
        manager    TEXT NOT NULL,
        budget     REAL NOT NULL
    );
    """)

    # Only seed if tables are empty
    if c.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == 0:
        c.executescript("""
        INSERT INTO departments VALUES ('Engineering','Alice',500000);
        INSERT INTO departments VALUES ('Sales','Bob',300000);
        INSERT INTO departments VALUES ('Marketing','Carol',200000);
        INSERT INTO departments VALUES ('HR','Dave',150000);

        INSERT INTO employees VALUES (1,'Alice','Engineering',120000,'2018-03-15');
        INSERT INTO employees VALUES (2,'Bob','Sales',95000,'2019-07-01');
        INSERT INTO employees VALUES (3,'Carol','Marketing',85000,'2020-01-10');
        INSERT INTO employees VALUES (4,'Dave','HR',75000,'2017-11-20');
        INSERT INTO employees VALUES (5,'Eve','Engineering',110000,'2019-05-30');
        INSERT INTO employees VALUES (6,'Frank','Sales',88000,'2021-02-14');
        INSERT INTO employees VALUES (7,'Grace','Engineering',115000,'2018-09-01');
        INSERT INTO employees VALUES (8,'Hank','Marketing',78000,'2022-06-15');

        INSERT INTO sales VALUES (1,2,'Widget A',15000,'2024-01-15');
        INSERT INTO sales VALUES (2,6,'Widget B',22000,'2024-01-20');
        INSERT INTO sales VALUES (3,2,'Gadget X',18000,'2024-02-05');
        INSERT INTO sales VALUES (4,6,'Widget A',25000,'2024-02-10');
        INSERT INTO sales VALUES (5,2,'Gadget Y',30000,'2024-03-01');
        INSERT INTO sales VALUES (6,6,'Widget B',19000,'2024-03-15');
        INSERT INTO sales VALUES (7,2,'Gadget X',21000,'2024-04-02');
        INSERT INTO sales VALUES (8,6,'Widget A',28000,'2024-04-20');
        """)

    conn.commit()
    conn.close()
    print("✅ Sample database ready.\n")


# ==============================================================================
# COMPONENT 1 — CHAT MODEL  +  COMPONENT 2 — MEMORY
# ==============================================================================

def run_agent(user_question: str, max_iterations: int = 10):
    """
    Core agent loop.

    COMPONENT 1 (Chat Model):  Every iteration calls client.messages.create()
    COMPONENT 2 (Memory):      `messages` list grows each loop; full history
                                is sent to Anthropic on every call so the model
                                always has context of previous steps.
    """

    print(f"\n{'='*70}")
    print(f"  USER QUESTION: {user_question}")
    print(f"{'='*70}\n")

    # ── COMPONENT 2: initialise memory with the user's question ───────────────
    messages: list[dict] = [
        {"role": "user", "content": user_question}
    ]

    iteration = 0

    # ── COMPONENT 1: agent loop ───────────────────────────────────────────────
    while iteration < max_iterations:
        iteration += 1
        print(f"--- Iteration {iteration} ---")

        # Call the Anthropic API
        # • COMPONENT 1: the model is the "brain" deciding what to do next
        # • COMPONENT 2: we pass the full `messages` history every time
        # • COMPONENT 3: system prompt is attached to every call
        # • COMPONENT 4: tools list tells the model what actions are available
        response = client.messages.create(
            model=MODEL,
            max_tokens=4096,
            system=SYSTEM_PROMPT,          # Component 3
            tools=TOOLS,                   # Component 4
            messages=messages,             # Component 2 (full memory)
        )

        print(f"Stop reason: {response.stop_reason}")

        # ── Collect all content blocks from this response ─────────────────────
        assistant_content = []

        for block in response.content:

            if block.type == "text":
                print(f"\n[Agent thinking]\n{block.text}\n")
                assistant_content.append({"type": "text", "text": block.text})

            elif block.type == "tool_use":
                # The model wants to call a tool
                tool_name  = block.name
                tool_input = block.input
                tool_use_id = block.id

                print(f"[Tool call] {tool_name}")
                print(f"  Query: {tool_input.get('query', tool_input)}")

                # ── COMPONENT 4: execute the tool ─────────────────────────────
                tool_result = execute_tool(tool_name, tool_input)
                print(f"  Result preview: {tool_result[:200]}{'...' if len(tool_result) > 200 else ''}\n")

                assistant_content.append({
                    "type": "tool_use",
                    "id":   tool_use_id,
                    "name": tool_name,
                    "input": tool_input,
                })

                # ── COMPONENT 2: append assistant turn then tool result ────────
                # We add the assistant message first so the history is coherent
                messages.append({"role": "assistant", "content": assistant_content})
                assistant_content = []   # reset — we'll start fresh next block

                messages.append({
                    "role": "user",
                    "content": [
                        {
                            "type":        "tool_result",
                            "tool_use_id": tool_use_id,
                            "content":     tool_result,
                        }
                    ],
                })

        # Append any remaining assistant content (text-only turns)
        if assistant_content:
            messages.append({"role": "assistant", "content": assistant_content})

        # ── Check if the agent is done ────────────────────────────────────────
        if response.stop_reason == "end_turn":
            print(f"\n{'='*70}")
            print("  AGENT FINISHED")
            print(f"{'='*70}\n")
            break

        if response.stop_reason != "tool_use":
            # Unexpected stop reason — exit gracefully
            print(f"Unexpected stop reason: {response.stop_reason}. Stopping.")
            break

    else:
        print(f"\n⚠️  Reached max iterations ({max_iterations}). Stopping agent.")

    return messages


# ==============================================================================
# ENTRY POINT
# ==============================================================================

if __name__ == "__main__":
    # Set up the sample database
    create_sample_database()

    # Ask the agent a data question
    question = (
        "Who are the top 3 sales employees by total sales amount in 2024, "
        "and how do their salaries compare to the average salary in their department?"
    )

    run_agent(question)
