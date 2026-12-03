"""Obsługa zapytania użytkownika i wyniku zwróconego przez przepływ."""

# Wydzielenie kontrolera pozwala testować wynik i błędy bez uruchamiania interfejsu.

import logging

from job_assistant.ui.session_state import get_chat_messages
from job_assistant.workflows.graph import AgentWorkflow


LOGGER = logging.getLogger(__name__)


def handle_user_input(
    workflow: AgentWorkflow,
    prompt: str,
    mode: str = "general",
    attachment_text: str | None = None,
) -> None:
    """Wywołuje przepływ i dopisuje wiadomość użytkownika oraz odpowiedź."""
    # Interfejs wybiera tryb, a przepływ kieruje pytanie do właściwego agenta.
    chat_messages = get_chat_messages()
    # Przepływ dostaje wcześniejsze wpisy, bo bieżące pytanie przekazujemy osobno.
    previous_history = list(chat_messages)
    chat_messages.append({"role": "user", "content": prompt})
    try:
        workflow_query = prompt
        if attachment_text:
            workflow_query += "\n\nTreść załączonego dokumentu:\n" + attachment_text
        invoke_options = {"query": workflow_query, "history": previous_history}
        if mode != "general":
            invoke_options["mode"] = mode
        result = workflow.invoke(**invoke_options)
        # Jedno ostrzeżenie zachowuje dotychczasowy format wpisu w historii.
        chat_messages.append({
            "role": "assistant",
            "content": result.get("answer", "Nie udało się przygotować odpowiedzi."),
            "agent_trace": result.get("agent_trace", []),
            "warning": (result.get("warnings") or [None])[0],
        })
    except Exception as exc:
        # Odpowiedź błędu pozwala kontynuować czat; logger zachowuje szczegóły.
        LOGGER.exception("Nie udało się obsłużyć wiadomości w workflow.")
        chat_messages.append({
            "role": "assistant",
            "content": (
                f"Nie udało się obsłużyć wiadomości ({type(exc).__name__}). "
                "Spróbuj ponownie."
            ),
        })
