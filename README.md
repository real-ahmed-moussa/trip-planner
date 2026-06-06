# 📌 Trip Planner
> A manager agent orchestrates six specialist sub-agents to produce a budget-aware travel plan — itinerary, budget chart, and PDF — from a single user prompt.

## 📖 Overview
 - Implements a hierarchical multi-agent travel planner where a manager LLM delegates to six domain specialists: Budget Analyst, Destination Researcher, Transport Specialist, Accommodation Specialist, Local Gems Specialist, and Itinerary Builder.
 - Uses CrewAI's `Process.hierarchical` mode — the manager enforces budget caps across all agents and synthesises their outputs before passing context downstream, unlike a flat sequential crew.
 - Built with a Gradio web UI that streams agent task completions in real time and exposes three output tabs: an interactive budget chart, a collapsible day-by-day itinerary, and a downloadable A4 PDF.
 - Maintains three layers of memory: in-session `ShortTermMemory` and `EntityMemory` backed by ChromaDB, plus cross-session `LongTermMemory` persisted in a local SQLite database so the crew can recall past trips.

## 🏢 Business Impact
Planning a trip from scratch involves researching visa requirements, comparing flights and hotels, estimating costs across categories, and writing a day-by-day schedule — a process that typically spans multiple platforms and several hours of manual work. This system collapses that workflow into a single prompt: the manager agent coordinates six specialists in parallel, enforces a hard budget cap throughout planning rather than as an afterthought, and delivers three ready-to-use output formats (interactive chart, HTML accordion, and a formatted PDF) in one run. Teams or individuals building travel products can use this architecture as a template for any multi-domain planning problem that requires structured, budget-constrained outputs.

## 🚀 Features
✅ **Hierarchical Orchestration:** A manager agent delegates to six specialist agents, enforces per-category budget caps, and synthesises all outputs — no specialist has visibility into another's work until the manager passes it along.  
✅ **Real-Time Status Streaming:** Each agent's task completion streams into the Gradio status log via a thread-safe queue, so users see progress without blocking the UI.  
✅ **Structured Pydantic Outputs:** Budget and itinerary tasks return validated `BudgetBreakdown` and `ItineraryOutput` Pydantic v2 models, enabling reliable downstream rendering in the chart, accordion, and PDF.  
✅ **Budget Breakdown Chart:** A horizontal bar chart (Matplotlib) visualises spend allocation across six categories — Flights, Accommodation, Food & Dining, Activities, Local Transport, and Miscellaneous.  
✅ **PDF Export:** ReportLab generates a formatted A4 PDF with a budget table and full day-by-day itinerary, written to a temp file and served for download via Gradio.  
✅ **Cross-Session Memory:** `LTMSQLiteStorage` persists crew learnings between runs so repeat users benefit from accumulated context about their travel preferences.  

## ⚙️ Tech Stack
| Technology                        | Purpose                                                                 |
| --------------------------------- | ----------------------------------------------------------------------- |
| `Python 3.10+`                    | Runtime for all application code                                        |
| `CrewAI >= 0.193.0`               | Hierarchical multi-agent orchestration, memory management, task wiring  |
| `OpenAI GPT-4o`                   | LLM powering all seven agents (manager + six specialists)               |
| `OpenAI text-embedding-3-small`   | Embeddings for CrewAI's short-term and entity memory via ChromaDB       |
| `ChromaDB`                        | In-session vector store for short-term and entity memory (via CrewAI)   |
| `SQLite`                          | Cross-session long-term memory via `LTMSQLiteStorage`                   |
| `SerperDev`                       | Real-time web search used by four specialist agents                     |
| `Gradio >= 4.31.0`                | Web UI with streaming log, chart tab, itinerary tab, and PDF download   |
| `Matplotlib >= 3.8.0`             | Horizontal bar chart for budget allocation visualisation                |
| `ReportLab >= 4.1.0`              | A4 PDF generation with styled budget table and itinerary sections       |
| `Pydantic v2`                     | Structured output schemas (`BudgetBreakdown`, `ItineraryOutput`)        |
| `python-dotenv >= 1.0.0`          | Loads `OPENAI_API_KEY` and `SERPER_API_KEY` from `.env` at runtime      |

## 📂 Project Structure
<pre>
📦 AI Trip Planner Agent
 ┣ 📂 config
 ┃ ┣ 📜 agents.yaml
 ┃ ┗ 📜 tasks.yaml
 ┣ 📂 memory
 ┃ ┗ 📜 long_term_memory.db
 ┣ 📜 app.py
 ┣ 📜 crew.py
 ┣ 📜 schemas.py
 ┣ 📜 tools.py
 ┣ 📜 tests.py
 ┣ 📜 LICENSE
 ┣ 📜 requirements.txt
 ┣ 📜 README.md
</pre>

> **Why separate `agents.yaml` / `tasks.yaml`?** CrewAI's `@CrewBase` pattern loads agent roles, goals, and backstories from YAML at instantiation time, keeping personality definitions declarative and out of Python. `output_pydantic` bindings and tool assignments cannot be expressed in YAML, so those live in `crew.py`.

## 🛠️ Installation

1️⃣ **Clone the repository**
<pre>
git clone https://github.com/real-ahmed-moussa/trip-planner.git
cd trip-planner
</pre>

2️⃣ **Create and activate a virtual environment**
<pre>
python -m venv .venv
source .venv/bin/activate        # macOS / Linux
.venv\Scripts\activate           # Windows
</pre>

3️⃣ **Install dependencies**
<pre>
pip install -r requirements.txt
</pre>

4️⃣ **Configure API keys**
<pre>
cp .env.example .env
# Edit .env and set:
#   OPENAI_API_KEY   — GPT-4o inference + text-embedding-3-small embeddings
#   SERPER_API_KEY   — web search for four specialist agents (free tier: 2,500/month)
</pre>

5️⃣ **Run the app**
<pre>
python app.py
</pre>

Open `http://127.0.0.1:7860` in your browser.

6️⃣ **Run the test suite (optional — no API keys required)**
<pre>
python tests.py
</pre>

## 📊 Results
 - **Task:** Hierarchical multi-agent travel planner — takes natural language trip parameters and produces three structured outputs in a single run.
 - **Agent coverage:** Seven agents (one manager + six specialists) execute six sequential tasks; the manager enforces budget caps across all of them before the itinerary is assembled.
 - **Test suite:** 28 offline unit tests covering `tools.py`, `schemas.py`, and the Gradio helper functions in `app.py` — all pass in 0.053 s with no API keys required.
 - **Output formats:** Budget breakdown chart, collapsible day-by-day HTML accordion, and a formatted A4 PDF are all generated from a single crew run.
 - **Memory persistence:** Cross-session SQLite long-term memory accumulates across runs, enabling the crew to recall and apply preferences from past trips.

## 📝 License
This project is shared for portfolio purposes only and may not be used for commercial purposes without permission.
