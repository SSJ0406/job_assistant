"""Testy przepływu uploadu między kolejnymi renderowaniami Streamlit."""

import unittest
from types import SimpleNamespace
from unittest.mock import DEFAULT, Mock, call, patch

from job_assistant.services.document_reader import ExtractedDocument
from job_assistant.ui.app import run_app


class AppUploadTests(unittest.TestCase):
    def test_document_is_used_once_and_truncation_notice_survives_rerun(self):
        streamlit = Mock()
        streamlit.session_state = {"cv_upload_generation": 0}
        streamlit.radio.return_value = "Analiza CV"
        uploaded_file = SimpleNamespace(name="cv.pdf", getvalue=lambda: b"pdf")
        streamlit.file_uploader.side_effect = [uploaded_file, None]
        streamlit.chat_input.side_effect = ["Oceń CV", "Co dalej?"]
        workflow = object()

        with patch("job_assistant.ui.app.st", streamlit), patch.multiple(
            "job_assistant.ui.app",
            configure_page=DEFAULT,
            apply_styles=DEFAULT,
            initialize_session_state=DEFAULT,
            get_app_components=DEFAULT,
            render_hero=DEFAULT,
            render_configuration_warning=DEFAULT,
            get_chat_messages=DEFAULT,
            render_welcome_card=DEFAULT,
            render_chat_history=DEFAULT,
            handle_user_input=DEFAULT,
            read_uploaded_document=DEFAULT,
        ) as mocked:
            mocked["get_app_components"].return_value = (object(), workflow)
            mocked["get_chat_messages"].return_value = []
            mocked["read_uploaded_document"].return_value = ExtractedDocument(
                text="Treść CV", truncated=True
            )

            run_app()
            run_app()

        self.assertEqual(streamlit.session_state["cv_upload_generation"], 1)
        self.assertNotIn("cv_document_notice", streamlit.session_state)
        self.assertEqual(
            [entry.kwargs["key"] for entry in streamlit.file_uploader.call_args_list],
            ["cv_document_0", "cv_document_1"],
        )
        mocked["read_uploaded_document"].assert_called_once_with("cv.pdf", b"pdf")
        self.assertEqual(
            mocked["handle_user_input"].call_args_list,
            [
                call(workflow, "Oceń CV", mode="cv", attachment_text="Treść CV"),
                call(workflow, "Co dalej?", mode="cv", attachment_text=None),
            ],
        )
        streamlit.warning.assert_called_once_with(
            "Dokument jest długi. Do analizy przekazano jego pierwsze "
            "24 000 znaków."
        )


if __name__ == "__main__":
    unittest.main()
