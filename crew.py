"""
crew.py
─────────────────────────────────────────────────────────────────
Wires YAML config → Agent / Task objects using the @CrewBase pattern.

Memory:
  memory=True  →  CrewAI auto-initialises ShortTermMemory + EntityMemory
  embedder     →  passed to Crew(), picked up by both RAG memory types
  LongTermMemory is injected explicitly with LTMSQLiteStorage (SQLite only)

The embedder dict uses the confirmed correct format from CrewAI docs:
  { "provider": "openai", "config": { "model": "text-embedding-3-small" } }
OPENAI_API_KEY is read from the environment automatically by CrewAI/ChromaDB.
─────────────────────────────────────────────────────────────────
"""

import os
from crewai import Agent, Task, Crew, Process, LLM
from crewai.project import CrewBase, agent, task, crew
from crewai.memory import LongTermMemory
from crewai.memory.storage.ltm_sqlite_storage import LTMSQLiteStorage

from tools import search_tool, budget_calculator, currency_converter
from schemas import BudgetBreakdown, ItineraryOutput

GPT4O = LLM(model="openai/gpt-4o", temperature=0.3)


@CrewBase
class TravelPlannerCrew:
    agents_config = "config/agents.yaml"
    tasks_config  = "config/tasks.yaml"

    # ── Agents ────────────────────────────────────────────────────────────

    def manager(self) -> Agent:
        return Agent(
            config=self.agents_config["manager"],
            llm=GPT4O,
            allow_delegation=True,
            verbose=True,
        )

    @agent
    def budget_analyst(self) -> Agent:
        return Agent(
            config=self.agents_config["budget_analyst"],
            llm=GPT4O,
            tools=[budget_calculator, currency_converter],
            allow_delegation=False,
            verbose=True,
        )

    @agent
    def destination_researcher(self) -> Agent:
        return Agent(
            config=self.agents_config["destination_researcher"],
            llm=GPT4O,
            tools=[search_tool],
            allow_delegation=False,
            verbose=True,
        )

    @agent
    def transport_specialist(self) -> Agent:
        return Agent(
            config=self.agents_config["transport_specialist"],
            llm=GPT4O,
            tools=[search_tool],
            allow_delegation=False,
            verbose=True,
        )

    @agent
    def accommodation_specialist(self) -> Agent:
        return Agent(
            config=self.agents_config["accommodation_specialist"],
            llm=GPT4O,
            tools=[search_tool],
            allow_delegation=False,
            verbose=True,
        )

    @agent
    def local_gems_specialist(self) -> Agent:
        return Agent(
            config=self.agents_config["local_gems_specialist"],
            llm=GPT4O,
            tools=[search_tool],
            allow_delegation=False,
            verbose=True,
        )

    @agent
    def itinerary_builder(self) -> Agent:
        return Agent(
            config=self.agents_config["itinerary_builder"],
            llm=GPT4O,
            tools=[],
            allow_delegation=False,
            verbose=True,
        )

    # ── Tasks ──────────────────────────────────────────────────────────────

    @task
    def budget_task(self) -> Task:
        return Task(
            config=self.tasks_config["budget_task"],
            output_pydantic=BudgetBreakdown,
        )

    @task
    def destination_task(self) -> Task:
        return Task(config=self.tasks_config["destination_task"])

    @task
    def transport_task(self) -> Task:
        return Task(config=self.tasks_config["transport_task"])

    @task
    def accommodation_task(self) -> Task:
        return Task(config=self.tasks_config["accommodation_task"])

    @task
    def local_gems_task(self) -> Task:
        return Task(config=self.tasks_config["local_gems_task"])

    @task
    def itinerary_task(self) -> Task:
        return Task(
            config=self.tasks_config["itinerary_task"],
            output_pydantic=ItineraryOutput,
        )

    # ── Crew ───────────────────────────────────────────────────────────────

    @crew
    def crew(self) -> Crew:
        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.hierarchical,
            manager_agent=self.manager(),
            verbose=True,
            memory=True,
            embedder={
                "provider": "openai",
                "config": {
                    "model": "text-embedding-3-small",
                    "api_key": os.environ.get("OPENAI_API_KEY"),
                },
            },
            long_term_memory=LongTermMemory(
                storage=LTMSQLiteStorage(
                    db_path="./memory/long_term_memory.db"
                )
            ),
        )


def build_crew(task_callback=None) -> Crew:
    """
    Public factory used by app.py.
    Injects the optional task_callback after assembly so app.py can
    stream task completions into the Gradio status log.
    """
    instance       = TravelPlannerCrew()
    assembled_crew = instance.crew()
    if task_callback:
        assembled_crew.task_callback = task_callback
    return assembled_crew