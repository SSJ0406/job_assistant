"""LangGraph kierujący pytania do Answer Agenta lub CV Agenta."""

from typing import Any, Dict, List, Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from job_assistant.agents.base import Agent


WorkflowMode = Literal["general", "cv"]


class WorkflowState(TypedDict, total=False):
    """Dane rozmowy przekazywane między węzłami workflow."""

    query: str
    history: List[Dict[str, Any]]
    mode: WorkflowMode
    answer: str
    agent_trace: List[str]
    warnings: List[str]


class AgentWorkflow:
    """Wybiera agenta na podstawie trybu wskazanego przez użytkownika."""

    def __init__(self, agent: Agent, cv_agent: Agent | None = None):
        self.agent = agent
        self.cv_agent = cv_agent
        builder = StateGraph(WorkflowState)
        builder.add_node("answer", self._answer)
        builder.add_node("route", self._route)
        destinations = {"general": "answer"}
        if cv_agent is not None:
            builder.add_node("cv_analysis", self._cv_analysis)
            destinations["cv"] = "cv_analysis"
        builder.add_edge(START, "route")
        builder.add_conditional_edges("route", self._select_agent, destinations)
        builder.add_edge("answer", END)
        if cv_agent is not None:
            builder.add_edge("cv_analysis", END)
        self.graph = builder.compile()

    def invoke(
        self,
        query: str,
        history=None,
        mode: WorkflowMode = "general",
    ) -> Dict[str, Any]:
        """Generuje odpowiedź wybranego agenta z opcjonalną historią rozmowy."""
        if mode not in ("general", "cv"):
            raise ValueError("Tryb workflow musi mieć wartość 'general' albo 'cv'.")
        if mode == "cv" and self.cv_agent is None:
            raise ValueError("CV Agent nie został skonfigurowany w workflow.")
        return self.graph.invoke({
            "query": query,
            "history": list(history or []),
            "mode": mode,
        })

    @staticmethod
    def _route(state: WorkflowState) -> WorkflowState:
        """Węzeł jawnie oddzielający dane wejściowe od decyzji o trasie."""
        return {"mode": state.get("mode", "general")}

    @staticmethod
    def _select_agent(state: WorkflowState) -> WorkflowMode:
        return state.get("mode", "general")

    def _answer(self, state: WorkflowState) -> WorkflowState:
        return self._run_agent(self.agent, state)

    def _cv_analysis(self, state: WorkflowState) -> WorkflowState:
        if self.cv_agent is None:
            raise ValueError("CV Agent nie został skonfigurowany w workflow.")
        return self._run_agent(self.cv_agent, state)

    @staticmethod
    def _run_agent(agent: Agent, state: WorkflowState) -> WorkflowState:
        """Uruchamia agenta i mapuje jego wynik na stan grafu."""
        result = agent.run(
            user_input=state.get("query", ""),
            history=state.get("history", []),
        )
        response: WorkflowState = {
            "answer": result.content,
            "agent_trace": [agent.name],
            "warnings": [],
        }
        if result.warning:
            response["warnings"] = [result.warning]
        return response
