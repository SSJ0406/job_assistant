"""Koordynacja uruchomienia i wyświetlania aplikacji Streamlit."""

# Osobny koordynator ułatwia zmianę kolejności widoku bez dotykania logiki agenta.

import streamlit as st

from job_assistant.agents.answer_agent import create_answer_agent
from job_assistant.agents.cv_agent import create_cv_agent
from job_assistant.agents.factory import AssistantFactory
from job_assistant.app_settings import AppSettings, load_settings
from job_assistant.services.document_reader import DocumentReadError, read_uploaded_document
from job_assistant.ui.chat_controller import handle_user_input
from job_assistant.ui.components import (
    render_chat_history,
    render_configuration_warning,
    render_hero,
    render_welcome_card,
)
from job_assistant.ui.session_state import get_chat_messages, initialize_session_state
from job_assistant.ui.styles import apply_styles
from job_assistant.workflows.graph import AgentWorkflow


def configure_page() -> None:
    """Ustawia istniejące parametry strony Streamlit."""
    # Ustawiamy stronę jako pierwszą, bo Streamlit wymaga tego przed renderowaniem.
    st.set_page_config(
        page_title="Asystent ofert pracy",
        page_icon="💼",
        layout="centered",
    )


# Agent i przepływ są współdzielone, aby nie tworzyć ich przy każdym uruchomieniu.
# Pamięć zasobu obejmuje też inne sesje, jak w dotychczasowym działaniu.
@st.cache_resource
def get_app_components() -> tuple[AppSettings, AgentWorkflow]:
    """Tworzy współdzielone ustawienia i przepływ aplikacji."""
    # Składamy zależności tu, by kontroler interfejsu nie musiał konfigurować agenta.
    settings = load_settings()
    factory = AssistantFactory(settings=settings)
    answer_agent = create_answer_agent(factory)
    cv_agent = create_cv_agent(factory)
    workflow = AgentWorkflow(
        agent=answer_agent,
        cv_agent=cv_agent,
    )
    return settings, workflow


def run_app() -> None:
    """Konfiguruje stronę i koordynuje renderowanie aplikacji."""
    configure_page()
    apply_styles()

    # Zachowujemy tę kolejność, aby historia sesji była gotowa przed pobraniem zasobów.
    initialize_session_state()
    settings, workflow = get_app_components()

    render_hero()
    render_configuration_warning(settings)

    chat_messages = get_chat_messages()
    if not chat_messages:
        render_welcome_card()

    render_chat_history(chat_messages)

    document_notice = st.session_state.pop("cv_document_notice", None)
    if document_notice:
        st.warning(document_notice)

    selected_mode = st.radio(
        "Tryb asystenta",
        ("Pytanie ogólne", "Analiza CV"),
        horizontal=True,
        key="assistant_mode",
    )
    mode = "cv" if selected_mode == "Analiza CV" else "general"
    uploaded_file = None
    if mode == "cv":
        uploaded_file = st.file_uploader(
            "Dodaj CV lub ofertę pracy (PDF albo DOCX)",
            type=["pdf", "docx"],
            key=f"cv_document_{st.session_state['cv_upload_generation']}",
            help=(
                "Maksymalny rozmiar pliku to 10 MB. Skanowane PDF-y nie są "
                "obsługiwane. Treść dokumentu zostanie przekazana do "
                "skonfigurowanego modelu tylko dla tej wiadomości."
            ),
        )

    prompt = st.chat_input("Napisz wiadomość")
    if prompt:
        attachment_text = None
        if uploaded_file is not None:
            try:
                document = read_uploaded_document(
                    uploaded_file.name,
                    uploaded_file.getvalue(),
                )
            except DocumentReadError as exc:
                st.error(str(exc))
                return
            attachment_text = document.text
            if document.truncated:
                st.session_state["cv_document_notice"] = (
                    "Dokument jest długi. Do analizy przekazano jego pierwsze "
                    "24 000 znaków."
                )
        handle_user_input(
            workflow,
            prompt,
            mode=mode,
            attachment_text=attachment_text,
        )
        if uploaded_file is not None:
            # Nowy klucz tworzy pusty uploader przy następnym renderowaniu.
            st.session_state["cv_upload_generation"] += 1
        # Ponowne wykonanie odświeża widok z wiadomościami dopisanymi przez kontroler.
        st.rerun()
