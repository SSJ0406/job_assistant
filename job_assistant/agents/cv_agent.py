"""Konfiguracja CV Agenta do analizy CV i dopasowania do oferty."""

from job_assistant.agents.base import Agent
from job_assistant.agents.factory import AssistantFactory
from job_assistant.agents.prompts import CV_AGENT_PROMPT


CV_AGENT_NAME = "CV Agent"


def _fallback_response(_query: str) -> str:
    """Zwraca informację, gdy model nie jest dostępny."""
    return (
        "Nie mogę teraz przeanalizować CV, ponieważ model językowy nie jest "
        "dostępny. Sprawdź konfigurację OPENAI_API_KEY i spróbuj ponownie."
    )


def create_cv_agent(factory: AssistantFactory) -> Agent:
    """Tworzy CV Agenta z fabryki i wspólnej konfiguracji modelu."""
    return factory.create_agent(
        name=CV_AGENT_NAME,
        system_prompt=CV_AGENT_PROMPT,
        fallback=_fallback_response,
    )
