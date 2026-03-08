# AI Data Analyst Agent — Built from Scratch

> A Python AI agent built **without any frameworks** — no LangChain, no LlamaIndex, no AutoGen. Just pure Python and the Anthropic API, to understand exactly how an AI agent works.

---

## What Is This?

The agent acts as a **Data Analyst**. Give it a plain-English question about your database, and it will autonomously explore the schema, write SQL queries, build on its findings across multiple steps, and return a clear, data-backed answer.

---

## The 4 Core Components

###  1. Chat Model (The Brain)
The Anthropic API (`claude-opus-4-5`) is the decision-making engine. On every iteration of the agent loop, it receives the full context and decides whether to think, call a tool, or finish. 

```python
response = client.messages.create(
    model="claude-opus-4-5",
    max_tokens=4096,
    system=SYSTEM_PROMPT,
    tools=TOOLS,
    messages=messages,
)
```

###  2. Memory
The agent remembers everything it has done in the current session via a `messages` list. Every thought, every tool call, and every result gets appended to this list and the **full list is sent to the API on every call**. This is how the agent builds on previous findings rather than starting fresh each time.

```python
messages.append({"role": "assistant", "content": assistant_content})
messages.append({"role": "user", "content": [{"type": "tool_result", ...}]})
```

### 3. Prompt (System Instructions)
A `SYSTEM_PROMPT` string is attached to every API call. It defines the agent's role, its step-by-step workflow (explore schema → query → summarise), its rules (SELECT only, never guess), and the expected output format. This is the agent's operating manual.

### 4. Tools (Actions)
The agent has one tool: `run_sql_query`. It can call this with any SELECT statement it chooses. The tool definition is sent to Anthropic as a JSON schema so the model knows exactly how to invoke it. When the model calls the tool, the Python function executes the query against a real SQLite database and returns the results back into the conversation.

---

## How the Agent Loop Works

```
User Question
      │
      ▼
┌─────────────────────────────────────────┐
│              AGENT LOOP                 │
│                                         │
│  1. Call Anthropic API                  │
│     (system prompt + full history +     │
│      tools definition)                  │
│                                         │
│  2. stop_reason == "tool_use"?          │
│     → Execute SQL query                 │
│     → Append result to memory           │
│     → Loop again                        │
│                                         │
│  3. stop_reason == "end_turn"?          │
│     → Print final answer                │
│                                         │
│  4. Reached max_iterations?             │
│     → Stop with warning                 │
└─────────────────────────────────────────┘
```


--- Iteration 1 ---
[Agent thinking] 
[Tool call] run_sql_query
  Query: SELECT name FROM sqlite_master WHERE type='table';
  Result: 

--- Iteration 2 ---
[Tool call] run_sql_query
  Query: SELECT e.name, SUM(s.amount) as total_sales ...
  Result: 

--- Iteration 3 ---
[Agent thinking] 
[Tool call] run_sql_query  ...

AGENT FINISHED
```

---


## Getting Started

### Prerequisites
- Python 3.8+
- An [Anthropic API key](https://console.anthropic.com/)

### Installation

```bash
# Clone the repo
git clone https://github.com/SakshiDubey1122/ai-agent-from-scratch.git
cd ai-agent-from-scratch

# Install the dependency
pip install anthropic

# Set your API key
# Windows:
set ANTHROPIC_API_KEY=your_key_here

# Mac/Linux:
export ANTHROPIC_API_KEY=your_key_here
```

### Run It

```bash
python ai_agent.py
```



## Customisation

**Use your own database:**
```python
# Change the db_path parameter in run_sql_query()
def run_sql_query(query: str, db_path: str = "your_database.db") -> str:
```

**Ask a different question:**
```python
# At the bottom of ai_agent.py, change the question variable
question = "Which department has the highest average salary?"
run_agent(question)
```

**Limit or extend how many steps the agent can take:**
```python
run_agent(question, max_iterations=5)   # more conservative
run_agent(question, max_iterations=20)  # allow deeper investigation
```

**Add a new tool:**
```python
# 1. Add to the TOOLS list
{"name": "my_new_tool", "description": "...", "input_schema": {...}}

# 2. Handle it in execute_tool()
def execute_tool(tool_name, tool_input):
    if tool_name == "run_sql_query": ...
    if tool_name == "my_new_tool": ...
```

---

## Project Structure

```
ai-agent-from-scratch/
├── ai_agent.py      # Everything — agent loop, tools, prompt, sample DB
├── company.db       # Auto-generated SQLite database (gitignored)
└── README.md
```

Everything lives in one file intentionally — so you can read it top to bottom and understand the full picture without jumping between files.

---

## Key Concepts Illustrate

- **Agentic loop** — how a `while` loop + LLM creates autonomous behaviour
- **Tool use / function calling** — how the model requests actions and receives results
- **Stateful memory** — why passing full message history enables multi-step reasoning
- **System prompting** — how instructions shape agent behaviour and output format
- **Safe tool design** — blocking dangerous SQL operations at the function level

---

## Requirements

```
anthropic>=0.84.0
```

Python's built-in `sqlite3` module handles the database — no additional DB libraries needed.

---

## License

MIT — use it, modify it, learn from it.
