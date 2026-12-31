"""
crew.py
─────────────────────────────────────────────────────────────────
Wires YAML config → Agent / Task objects using the @CrewBase pattern.

Memory:
  Memory(storage="./memory")  →  saved between runs
OPENAI_API_KEY is read from the environment automatically by CrewAI/ChromaDB.
─────────────────────────────────────────────────────────────────
"""

import os
from crewai import Agent, Task, Crew, Process, LLM, Memory
from crewai.project import CrewBase, agent, task, crew

from tools import search_tool, budget_calculator, currency_converter
from schemas import BudgetBreakdown, ItineraryOutput

GPT6 = LLM(model="openai/gpt-6-luna", temperature=0.3, reasoning_effort="none")


@CrewBase
class TravelPlannerCrew:
    agents_config = "config/agents.yaml"
    tasks_config  = "config/tasks.yaml"

    # ── Agents ────────────────────────────────────────────────────────────

    def manager(self) -> Agent:
        return Agent(
            config=self.agents_config["manager"],
            llm=GPT6,
            allow_delegation=True,
            verbose=True,
        )

    @agent
    def budget_analyst(self) -> Agent:
        return Agent(
            config=self.agents_config["budget_analyst"],
            llm=GPT6,
            tools=[budget_calculator, currency_converter],
            allow_delegation=False,
            verbose=True,
        )

    @agent
    def destination_researcher(self) -> Agent:
        return Agent(
            config=self.agents_config["destination_researcher"],
            llm=GPT6,
            tools=[search_tool],
            allow_delegation=False,
            verbose=True,
        )

    @agent
    def transport_specialist(self) -> Agent:
        return Agent(
            config=self.agents_config["transport_specialist"],
            llm=GPT6,
            tools=[search_tool],
            allow_delegation=False,
            verbose=True,
        )

    @agent
    def accommodation_specialist(self) -> Agent:
        return Agent(
            config=self.agents_config["accommodation_specialist"],
            llm=GPT6,
            tools=[search_tool],
            allow_delegation=False,
            verbose=True,
        )

    @agent
    def local_gems_specialist(self) -> Agent:
        return Agent(
            config=self.agents_config["local_gems_specialist"],
            llm=GPT6,
            tools=[search_tool],
            allow_delegation=False,
            verbose=True,
        )

    @agent
    def itinerary_builder(self) -> Agent:
        return Agent(
            config=self.agents_config["itinerary_builder"],
            llm=GPT6,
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
            memory=Memory(
                llm=GPT6,
                storage="./memory",
                embedder={
                    "provider": "openai",
                    "config": {
                        "model_name": "text-embedding-3-small",
                        "api_key": os.environ.get("OPENAI_API_KEY"),
                    },
                },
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