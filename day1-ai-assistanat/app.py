"""Main Streamlit application for OdaaCoding."""

import hashlib
import os
import re
import uuid
from pathlib import Path

from typing import Dict, Optional

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError


def _public_deployment_enabled() -> bool:
    """Read the deployment flag from the environment or Streamlit secrets."""

    setting = os.getenv("ODAACODING_PUBLIC_DEPLOYMENT")
    if setting is None:
        try:
            setting = st.secrets.get("ODAACODING_PUBLIC_DEPLOYMENT", "")
        except StreamlitSecretNotFoundError:
            setting = ""

    return str(setting).strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


PUBLIC_DEPLOYMENT = _public_deployment_enabled()
if PUBLIC_DEPLOYMENT:
    os.environ["ODAACODING_PUBLIC_DEPLOYMENT"] = "true"

from config import (
    APP_NAME,
    APP_DESCRIPTION,
    APP_TAGLINE,
    DEFAULT_MODEL,
    OLLAMA_BASE_URL,
    REQUEST_TIMEOUT_SECONDS,
    TEMPERATURE,
    MAX_RESPONSE_TOKENS,
    AI_MODES,
    PUBLIC_DEPLOYMENT as CONFIG_PUBLIC_DEPLOYMENT,
)

from ollama_client import OllamaClient, OllamaError

from agent import OdaaCodingAgent, ToolRegistry
from tools.folder_browser import FolderBrowser, FolderBrowserError
from tools.file_tools import WorkspaceError

from memory_store import (
    initialize_database,
    create_conversation,
    save_message,
    update_conversation_title,
    list_conversations,
    get_conversation,
    delete_conversation,
    set_database_scope,
)

from pdf_generator import (
    PDFGenerationError,
    create_pdf,
)

from pdf_reader import (
    PDFChunk,
    PDFReaderError,
    chunk_pdf_pages,
    extract_pdf_pages,
    find_relevant_chunks,
)

from ui import (
    inject_styles,
    render_brand,
    translate,
)

PUBLIC_DEPLOYMENT = PUBLIC_DEPLOYMENT or CONFIG_PUBLIC_DEPLOYMENT


# =========================================================
# APPLICATION CONFIGURATION
# =========================================================

st.set_page_config(
    page_title=f"{APP_NAME} | Local AI Coding Agent",
    page_icon="💻",
    layout="wide",
    initial_sidebar_state="expanded",
)

client = OllamaClient(
    OLLAMA_BASE_URL,
    REQUEST_TIMEOUT_SECONDS,
)

agent = OdaaCodingAgent(
    ollama_client=client,
    tool_registry=ToolRegistry(),
)


# =========================================================
# SESSION STATE
# =========================================================

DEFAULT_STATE = {
    "interface_language": "English",
    "theme_preference": "Dark",
    "ai_mode": "Coding Agent",
    "selected_page": "chat",
    "messages": [],
    "current_chat_id": None,
    "reader_fingerprint": None,
    "reader_pages": None,
    "reader_chunks": None,
    "generated_pdf_title": None,
    "generated_pdf_content": None,
    "generated_pdf_bytes": None,
    "browse_directory": (
        "" if PUBLIC_DEPLOYMENT else str(Path.home())
    ),
    "browser_folder": None,
    "browser_folder_directory": None,
    "browser_drive": None,
    "browser_notice": None,
    "selected_workspace": "",
    "project_summary": None,
    "project_selected_file": None,
    "proposed_edit": None,
}

for key, value in DEFAULT_STATE.items():

    if key not in st.session_state:
        st.session_state[key] = value

if PUBLIC_DEPLOYMENT:
    st.session_state.selected_workspace = ""
    st.session_state.project_summary = None
    st.session_state.proposed_edit = None
    if st.session_state.selected_page == "project":
        st.session_state.selected_page = "chat"

if PUBLIC_DEPLOYMENT:
    if "database_scope" not in st.session_state:
        st.session_state.database_scope = uuid.uuid4().hex
    set_database_scope(st.session_state.database_scope)
else:
    set_database_scope(None)

initialize_database()

if not PUBLIC_DEPLOYMENT and st.session_state.selected_workspace:
    try:
        cached_summary = st.session_state.project_summary
        if (
            cached_summary is not None
            and cached_summary.workspace
            == str(Path(st.session_state.selected_workspace).resolve())
        ):
            agent.set_workspace(
                st.session_state.selected_workspace,
                summary=cached_summary,
            )
        else:
            st.session_state.project_summary = agent.set_workspace(
                st.session_state.selected_workspace
            )
        st.session_state.workspace_restore_error = None
    except (OSError, ValueError, WorkspaceError, FolderBrowserError) as error:
        st.session_state.workspace_restore_error = str(error)
        st.session_state.project_summary = None

if not st.session_state.current_chat_id:

    st.session_state.current_chat_id = create_conversation()

inject_styles(
    st.session_state.theme_preference
)


# =========================================================
# CHAT MANAGEMENT
# =========================================================

def _save_chat_title() -> None:
    """Update the current conversation title."""

    messages = st.session_state.messages

    first_user_message = next(
        (
            message["content"]
            for message in messages
            if message["role"] == "user"
        ),
        "New Chat",
    )

    title = first_user_message.replace(
        "\n",
        " ",
    ).strip()[:70]

    update_conversation_title(
        st.session_state.current_chat_id,
        title or "New Chat",
    )


def _start_new_chat() -> None:
    """Start a new persistent conversation."""

    st.session_state.current_chat_id = create_conversation()

    st.session_state.messages = []

    st.session_state.selected_page = "chat"

    st.rerun()


def _open_saved_chat(conversation_id: str) -> None:
    """Load a conversation from SQLite."""

    conversation = get_conversation(
        conversation_id
    )

    if conversation is None:
        st.error("Conversation not found.")
        return

    st.session_state.current_chat_id = conversation_id

    st.session_state.messages = [
        {
            "role": message["role"],
            "content": message["content"],
        }
        for message in conversation["messages"]
        if message["role"] in ("user", "assistant")
    ]

    st.session_state.selected_page = "chat"

    st.rerun()


def _clear_current_chat() -> None:
    """Create a new conversation without deleting saved history."""

    _start_new_chat()


# =========================================================
# OLLAMA MODEL STATUS
# =========================================================

def _get_available_models():
    """Get locally installed models."""

    try:
        return client.list_models(), None

    except OllamaError as error:
        return [], str(error)


# =========================================================
# SIDEBAR
# =========================================================

def _render_sidebar() -> tuple:

    with st.sidebar:

        render_brand()

        if st.button(
            translate("new_chat"),
            key="new_chat",
            icon=":material/add_comment:",
            type="primary",
            width="stretch",
        ):
            _start_new_chat()

        st.caption(
            translate("workspace")
        )

        page_icons = {
            "chat": ":material/code:",
            "project": ":material/folder:",
            "history": ":material/history:",
            "reader": ":material/picture_as_pdf:",
            "generator": ":material/description:",
            "settings": ":material/settings:",
        }

        page_keys = (
            "chat",
            "history",
            "reader",
            "generator",
            "settings",
        )
        if not PUBLIC_DEPLOYMENT:
            page_keys = ("chat", "project", *page_keys[1:])

        for page_key in page_keys:

            if st.button(
                translate(page_key),
                key=f"navigate-{page_key}",
                icon=page_icons[page_key],
                type=(
                    "primary"
                    if st.session_state.selected_page == page_key
                    else "secondary"
                ),
                width="stretch",
            ):

                st.session_state.selected_page = page_key

                st.rerun()

        st.divider()

        st.caption(
            translate("model")
        )

        available_models, connection_error = (
            _get_available_models()
        )

        selected_model = None

        if connection_error:
            if PUBLIC_DEPLOYMENT:
                st.warning(
                    "Local AI inference is not connected. "
                    "Streamlit Community Cloud cannot reach Ollama "
                    "running on your computer. Run OdaaCoding locally "
                    "with Ollama to use chat and AI-powered PDF features.",
                    title="Ollama is unavailable",
                )
            else:
                st.error(
                    translate("offline")
                )
                st.caption(connection_error)

        elif available_models:

            qwen_model = next(
                (
                    model
                    for model in available_models
                    if model == DEFAULT_MODEL
                    or model.startswith(f"{DEFAULT_MODEL}:")
                ),
                None,
            )

            model_options = [
                "Select a model",
                *available_models,
            ]

            previous_model = st.session_state.get(
                "model_selector"
            )

            if previous_model not in model_options:

                st.session_state.model_selector = (
                    qwen_model
                    if qwen_model
                    else "Select a model"
                )

            selected_model = st.selectbox(
                translate("model"),
                options=model_options,
                key="model_selector",
                label_visibility="collapsed",
            )

            if selected_model == "Select a model":
                selected_model = None

            if qwen_model is None:

                st.warning(
                    f"{DEFAULT_MODEL} is not installed. "
                    "Install it with Ollama to use the default model."
                )

        else:
            if PUBLIC_DEPLOYMENT:
                st.warning(
                    "Local AI inference is not connected because no "
                    "Ollama models are available to this app.",
                    title="Ollama is unavailable",
                )
            else:
                st.warning("No Ollama models are installed.")

        st.divider()

        st.caption("AI MODE")

        ai_modes = AI_MODES

        st.selectbox(
            "Choose AI mode",
            options=ai_modes,
            key="ai_mode",
            label_visibility="collapsed",
        )

        st.caption("LANGUAGE")

        st.selectbox(
            "Choose interface language",
            options=[
                "English",
                "Afaan Oromoo",
            ],
            key="interface_language",
            label_visibility="collapsed",
        )

        if st.button(
            translate("clear_chat"),
            key="clear_chat",
            icon=":material/delete_outline:",
            width="stretch",
            disabled=not st.session_state.messages,
        ):

            _clear_current_chat()

        st.divider()

        st.caption(
            "LOCAL AI · POWERED BY OLLAMA"
        )

        st.caption(
            f"Model: {selected_model or DEFAULT_MODEL}"
        )

    return (
        st.session_state.selected_page,
        selected_model,
    )


# =========================================================
# AI GENERATION
# =========================================================

def _generate_text(
    model: str,
    prompt: str,
    language: Optional[str] = None,
) -> str:
    """Generate a non-streaming response."""

    language = language or st.session_state.interface_language

    return agent.generate(
        model=model,
        prompt=prompt,
        language=language,
        mode=st.session_state.ai_mode,
    )


# =========================================================
# MAIN AI CHAT
# =========================================================

def _render_chat(
    selected_model: Optional[str],
) -> None:

    with st.container(border=True):

        st.caption(
            "ODAACODING · LOCAL AI CODING AGENT"
        )

        st.title(
            translate("welcome")
        )

        st.write(
            translate("welcome_description")
        )

        st.markdown(
            f"**{translate('welcome_oromo')}**"
        )

        st.caption(
            APP_TAGLINE
        )

    if selected_model is None:

        st.warning(
            "Ollama model filadhu. Model hin jiru yoo ta'e "
            "PowerShell keessatti `ollama list` ilaali."
        )

    for message in st.session_state.messages:

        avatar = (
            "🧑‍💻"
            if message["role"] == "user"
            else "🤖"
        )

        with st.chat_message(
            message["role"],
            avatar=avatar,
        ):

            st.markdown(
                message["content"]
            )

    prompt = st.chat_input(
        translate("chat_placeholder"),
        disabled=selected_model is None,
        key="chat_composer",
    )

    if not prompt:
        return

    user_message = {
        "role": "user",
        "content": prompt,
    }

    st.session_state.messages.append(
        user_message
    )

    save_message(
        st.session_state.current_chat_id,
        "user",
        prompt,
    )

    _save_chat_title()

    with st.chat_message(
        "user",
        avatar="🧑‍💻",
    ):

        st.markdown(prompt)

    with st.chat_message(
        "assistant",
        avatar="🤖",
    ):

        response_area = st.empty()

        response_text = ""

        try:

            agent.prepare_plan(
                instruction=prompt,
                language=st.session_state.interface_language,
                mode=st.session_state.ai_mode,
            )

            prepared_messages = agent.prepare_messages(
                st.session_state.messages,
                language=st.session_state.interface_language,
                mode=st.session_state.ai_mode,
            )

            if st.session_state.selected_workspace:
                project_context = agent.project_context(prompt)
                if project_context:
                    prepared_messages.insert(
                        1,
                        {
                            "role": "system",
                            "content": (
                                "PROJECT CONTEXT FOR THIS REQUEST:\n"
                                "Use only safe workspace context below. "
                                "Never claim a file was changed unless a "
                                "file tool succeeded.\n\n"
                                + project_context
                            ),
                        },
                    )

            with st.spinner(
                f"{selected_model} is thinking..."
            ):

                for text_chunk in agent.stream_chat(
                    model=selected_model,
                    messages=prepared_messages,
                    temperature=TEMPERATURE,
                    max_tokens=MAX_RESPONSE_TOKENS,
                ):

                    response_text += text_chunk

                    response_area.markdown(
                        response_text + "▌"
                    )

            if not response_text.strip():

                raise OllamaError(
                    "AI deebii duwwaa deebise. Irra deebi'i."
                )

            response_area.markdown(
                response_text
            )

            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": response_text,
                }
            )

            save_message(
                st.session_state.current_chat_id,
                "assistant",
                response_text,
            )

        except OllamaError as error:

            response_area.empty()

            st.error(
                str(error)
            )


# =========================================================
# CHAT HISTORY
# =========================================================

def _render_chat_history() -> None:

    st.title(
        translate("history")
    )

    st.caption(
        "Your saved conversations are stored locally."
    )

    conversations = list_conversations(
        limit=200
    )

    if not conversations:

        st.info(
            translate("history_empty")
        )

        return

    for conversation in conversations:

        col_info, col_open, col_delete = st.columns(
            [5, 1, 1]
        )

        with col_info:

            st.markdown(
                f"**{conversation['title']}**"
            )

            st.caption(
                f"{conversation['message_count']} "
                f"{translate('messages')}"
            )

        with col_open:

            if st.button(
                translate("open_chat"),
                key=f"open-{conversation['id']}",
                width="stretch",
            ):

                _open_saved_chat(
                    conversation["id"]
                )

        with col_delete:

            if st.button(
                "🗑️",
                key=f"delete-{conversation['id']}",
                help="Delete conversation",
                width="stretch",
            ):

                delete_conversation(
                    conversation["id"]
                )

                if (
                    st.session_state.current_chat_id
                    == conversation["id"]
                ):

                    st.session_state.current_chat_id = (
                        create_conversation()
                    )

                    st.session_state.messages = []

                st.rerun()

        st.divider()


# =========================================================
# PROJECT WORKSPACE
# =========================================================

def _clean_generated_file(text: str) -> str:
    """Remove one optional Markdown code fence around complete file content."""
    text = text.strip()
    lines = text.splitlines()

    if (
        len(lines) >= 2
        and lines[0].startswith("```")
        and lines[-1].strip() == "```"
    ):
        return "\n".join(lines[1:-1]) + "\n"

    return text + ("\n" if text else "")


def _render_folder_browser() -> None:
    """Render a stateful, direct-child Windows-compatible folder browser."""
    try:
        browser = FolderBrowser(
            current_directory=st.session_state.browse_directory,
        )
    except FolderBrowserError as error:
        st.warning(str(error))
        try:
            browser = FolderBrowser()
            st.session_state.browse_directory = str(
                browser.current_directory
            )
        except FolderBrowserError as home_error:
            st.error(str(home_error))
            return

    st.subheader("Browse folders")
    st.code(str(browser.current_directory), language="text")
    if st.session_state.browser_notice:
        st.success(st.session_state.browser_notice)
        st.session_state.browser_notice = None

    drive_options = [str(root) for root in browser.drive_roots]
    if len(drive_options) > 1:
        current_anchor = str(browser.current_directory.anchor)
        default_drive = next(
            (
                option for option in drive_options
                if option.casefold() == current_anchor.casefold()
            ),
            drive_options[0],
        )
        if st.session_state.browser_drive not in drive_options:
            st.session_state.browser_drive = default_drive

        with st.container(horizontal=True):
            st.selectbox(
                "Windows drive",
                options=drive_options,
                key="browser_drive",
            )
            if st.button(
                "Open drive",
                icon=":material/hard_drive:",
            ):
                try:
                    browser.switch_drive(st.session_state.browser_drive)
                    st.session_state.browse_directory = str(
                        browser.current_directory
                    )
                    st.rerun()
                except FolderBrowserError as error:
                    st.error(str(error))

    with st.container(horizontal=True):
        if st.button(
            "Back",
            icon=":material/arrow_back:",
        ):
            try:
                browser.back()
                st.session_state.browse_directory = str(
                    browser.current_directory
                )
                st.rerun()
            except FolderBrowserError as error:
                st.error(str(error))

        if st.button(
            "Home",
            icon=":material/home:",
        ):
            try:
                browser.home()
                st.session_state.browse_directory = str(
                    browser.current_directory
                )
                st.rerun()
            except FolderBrowserError as error:
                st.error(str(error))

        if st.button(
            "Select This Folder",
            icon=":material/folder_open:",
            type="primary",
        ):
            try:
                selected = browser.select_current()
                summary = agent.set_workspace(str(selected))
                st.session_state.selected_workspace = str(selected)
                st.session_state.project_summary = summary
                st.session_state.workspace_restore_error = None
                st.session_state.proposed_edit = None
                st.success(f"Selected workspace: {selected}")
            except (FolderBrowserError, WorkspaceError, OSError, ValueError) as error:
                st.error(str(error))

    try:
        folders = browser.list_directories()
    except FolderBrowserError as error:
        st.error(str(error))
        folders = []

    options = [""] + folders
    current_directory = str(browser.current_directory)
    if (
        st.session_state.browser_folder_directory
        != current_directory
    ):
        st.session_state.browser_folder = ""
        st.session_state.browser_folder_directory = current_directory
    elif st.session_state.browser_folder not in options:
        st.session_state.browser_folder = ""

    with st.container(horizontal=True):
        st.selectbox(
            "Subfolders",
            options=options,
            format_func=lambda value: value or "Choose a folder",
            key="browser_folder",
            disabled=not folders,
        )

        if st.button(
            "Open folder",
            icon=":material/folder_open:",
            disabled=not st.session_state.browser_folder,
        ):
            try:
                browser.enter(st.session_state.browser_folder)
                st.session_state.browse_directory = str(
                    browser.current_directory
                )
                st.rerun()
            except FolderBrowserError as error:
                st.error(str(error))

    new_folder = st.text_input(
        "New folder name",
        key="create_workspace_folder_name",
        help="Creates a folder in the directory currently shown above.",
    )
    create_folder = st.button(
        "Create folder and open it",
        icon=":material/create_new_folder:",
        key="create_workspace_folder_button",
    )

    if create_folder:
        try:
            browser.create_directory(new_folder)
            browser.enter(new_folder.strip())
            st.session_state.browse_directory = str(
                browser.current_directory
            )
            st.session_state.browser_notice = (
                "Folder created. Select This Folder to use it."
            )
            st.rerun()
        except FolderBrowserError as error:
            st.error(str(error))


def _render_project_workspace(
    selected_model: Optional[str],
) -> None:
    if PUBLIC_DEPLOYMENT:
        st.warning("Local workspace browsing is disabled in public mode.")
        return

    st.title("Project workspace")
    st.caption(
        "Explicit workspace selection. No files outside the workspace "
        "or secret files are accessible."
    )

    _render_folder_browser()

    if not st.session_state.selected_workspace:
        st.info("Use Select This Folder to activate the displayed directory.")
        return

    summary = st.session_state.project_summary
    if summary is None:
        if st.session_state.get("workspace_restore_error"):
            st.error(st.session_state.workspace_restore_error)
        return

    st.divider()
    col_project, col_languages = st.columns(2)
    with col_project:
        st.write(
            f"**Selected workspace:** `{st.session_state.selected_workspace}`"
        )
        st.write(
            "**Project type:** "
            + ", ".join(summary.project_types)
        )
        st.write(
            "**Frameworks:** "
            + (", ".join(summary.frameworks) or "Not detected")
        )
    with col_languages:
        st.write(
            "**Languages:** "
            + (", ".join(summary.languages) or "Not detected")
        )
        st.write(
            f"**Readable files:** {len(summary.readable_files)}"
        )
        st.write(
            f"**Important files:** {len(summary.important_files)}"
        )

    tree_tab, edit_tab, create_tab = st.tabs([
        "Project tree",
        "Propose edit",
        "Create file",
    ])

    with tree_tab:
        st.subheader("Files available to the agent")
        st.code(
            "\n".join(summary.readable_files[:500])
            or "No readable project files detected.",
            language="text",
        )

        if summary.important_files:
            st.subheader("Important files")
            st.write("\n".join(
                f"- `{path}`"
                for path in summary.important_files
            ))

    with edit_tab:
        if not summary.readable_files:
            st.info("No readable files are available.")
        else:
            selected_file = st.selectbox(
                "File to edit",
                options=summary.readable_files,
                key="project_selected_file",
            )

            try:
                original = agent.file_tools.read_text(selected_file)
            except Exception as error:
                st.error(str(error))
                return

            st.code(original[:20000], language="text")

            instruction = st.text_area(
                "Describe the requested change",
                key="project_edit_instruction",
                height=120,
            )

            if st.button(
                "Generate proposed change",
                icon=":material/auto_awesome:",
                type="primary",
                disabled=selected_model is None or not instruction.strip(),
            ):
                prompt = (
                    "Modify the supplied file exactly as requested.\n"
                    "Return the complete updated file only.\n"
                    "Do not include explanations or Markdown code fences.\n"
                    "Preserve unrelated code.\n"
                    "If the request is unsafe or unclear, return the original "
                    "file unchanged and explain only in a comment.\n\n"
                    f"Requested change:\n{instruction.strip()}\n\n"
                    f"Original file: {selected_file}\n\n"
                    f"{original}"
                )
                try:
                    proposed = _clean_generated_file(
                        agent.generate(
                            model=selected_model,
                            prompt=prompt,
                            language=st.session_state.interface_language,
                            mode="Coding Agent",
                        )
                    )
                    proposal = agent.file_tools.propose_edit(
                        selected_file,
                        proposed,
                    )
                    st.session_state.proposed_edit = {
                        "path": selected_file,
                        "original": proposal.original,
                        "proposed": proposal.proposed,
                        "diff": proposal.unified_diff,
                    }
                except Exception as error:
                    st.error(str(error))

            proposed_edit = st.session_state.proposed_edit
            if proposed_edit:
                st.subheader("Unified diff")
                st.code(
                    proposed_edit["diff"] or "No text changes.",
                    language="diff",
                )

                proposed_text = st.text_area(
                    "Approved file content",
                    value=proposed_edit["proposed"],
                    height=350,
                    key="approved_edit_content",
                )

                with st.container(horizontal=True):
                    if st.button(
                        "Reject",
                        icon=":material/cancel:",
                    ):
                        st.session_state.proposed_edit = None
                        st.rerun()

                    if st.button(
                        "Apply approved change",
                        icon=":material/check:",
                        type="primary",
                    ):
                        try:
                            agent.file_tools.apply_edit(
                                proposed_edit["path"],
                                proposed_text,
                                approved=True,
                                original_content=proposed_edit["original"],
                            )
                            st.session_state.proposed_edit = None
                            st.success(
                                f"Updated {proposed_edit['path']}."
                            )
                            st.session_state.project_summary = (
                                agent.project_scanner.scan()
                            )
                        except Exception as error:
                            st.error(str(error))

    with create_tab:
        new_path = st.text_input(
            "New file path",
            key="new_project_file",
        )
        new_content = st.text_area(
            "File content",
            key="new_project_file_content",
            height=250,
        )

        if st.button(
            "Create file",
            icon=":material/add:",
            type="primary",
            disabled=not new_path.strip(),
        ):
            try:
                agent.file_tools.create_file(
                    new_path.strip(),
                    new_content,
                    overwrite=False,
                )
                st.success(f"Created {new_path.strip()}.")
                st.session_state.project_summary = (
                    agent.project_scanner.scan()
                )
            except Exception as error:
                st.error(str(error))


# =========================================================
# SETTINGS
# =========================================================

def _render_settings(
    selected_model: Optional[str],
) -> None:

    st.title(
        translate("settings")
    )

    st.subheader(
        translate("theme")
    )

    st.radio(
        translate("theme"),
        options=[
            "Dark",
            "Light",
        ],
        key="theme_preference",
        horizontal=True,
    )

    st.subheader(
        translate("language")
    )

    st.selectbox(
        translate("language"),
        options=[
            "English",
            "Afaan Oromoo",
        ],
        key="interface_language",
    )

    st.info(
        translate("language_updated")
    )

    st.divider()

    st.subheader(
        translate("application_info")
    )

    st.markdown(
        f"**{APP_NAME}** — {APP_DESCRIPTION}"
    )

    st.caption(
        APP_TAGLINE
    )

    st.write(
        f"**AI Model:** `{selected_model or DEFAULT_MODEL}`"
    )

    if PUBLIC_DEPLOYMENT:
        st.write("**Local AI inference:** Not connected")
    else:
        st.write(f"**Ollama URL:** `{OLLAMA_BASE_URL}`")

    st.write(
        (
            "**Storage:** Temporary, session-isolated SQLite "
            "on the deployment filesystem"
            if PUBLIC_DEPLOYMENT
            else "**Storage:** Local SQLite database"
        )
    )


# =========================================================
# PDF GENERATOR
# =========================================================

def _render_pdf_generator(
    selected_model: Optional[str],
) -> None:

    st.title(
        f"OdaaCoding · {translate('generator')}"
    )

    st.caption(
        translate("pdf_generator_caption")
    )

    with st.form("pdf_generator_form"):

        title = st.text_input(
            translate("document_title")
        )

        topic = st.text_area(
            translate("topic_subject"),
            height=140,
        )

        language = st.selectbox(
            translate("document_language"),
            [
                "English",
                "Afaan Oromoo",
            ],
        )

        document_type_labels = {
            translate("study_notes"): "Study Notes",
            translate("tutorial"): "Tutorial",
            translate("technical_documentation"): "Technical Documentation",
            translate("research_summary"): "Research Summary",
            translate("report"): "Report",
            translate("question_and_answer"): "Question and Answer",
            translate("custom"): "Custom",
        }

        selected_type = st.selectbox(
            translate("document_type"),
            list(document_type_labels),
        )

        document_type = document_type_labels[
            selected_type
        ]

        custom_type = ""

        if document_type == "Custom":

            custom_type = st.text_input(
                translate("custom_document_type")
            )

        length_labels = {
            translate("short"): "Short",
            translate("medium"): "Medium",
            translate("detailed"): "Detailed",
        }

        selected_length = st.selectbox(
            translate("document_length"),
            list(length_labels),
        )

        length = length_labels[
            selected_length
        ]

        generate = st.form_submit_button(
            translate("generate_pdf"),
            type="primary",
            disabled=selected_model is None,
        )

    if generate:

        if not title.strip() or not topic.strip():

            st.error(
                "Enter both a title and a topic."
            )

            return

        if (
            document_type == "Custom"
            and not custom_type.strip()
        ):

            st.error(
                "Describe your custom document type."
            )

            return

        actual_type = (
            custom_type.strip()
            if document_type == "Custom"
            else document_type
        )

        prompt = (
            "Create a complete educational document in Markdown.\n"
            "Use the requested language consistently.\n"
            "Do not mix languages unnecessarily.\n"
            "Use clear headings, examples, and explanations.\n"
            "Do not invent sources or references.\n\n"
            f"Title: {title.strip()}\n"
            f"Document type: {actual_type}\n"
            f"Length: {length}\n"
            f"Language: {language}\n"
            f"Topic:\n{topic.strip()}"
        )

        try:

            with st.spinner(
                f"{selected_model} is creating your document..."
            ):

                content = _generate_text(
                    selected_model,
                    prompt,
                    language=language,
                )

                pdf_bytes = create_pdf(
                    title,
                    content,
                )

            st.session_state.generated_pdf_title = title.strip()

            st.session_state.generated_pdf_content = content

            st.session_state.generated_pdf_bytes = pdf_bytes

        except (
            OllamaError,
            PDFGenerationError,
        ) as error:

            st.error(
                str(error)
            )

    content = st.session_state.get(
        "generated_pdf_content"
    )

    if content:

        st.subheader(
            translate("content_preview")
        )

        st.text_area(
            translate("generated_document"),
            value=content,
            height=350,
            disabled=True,
        )

        pdf_bytes = st.session_state.get(
            "generated_pdf_bytes"
        )

        if pdf_bytes:

            filename = re.sub(
                r"[^A-Za-z0-9._-]+",
                "_",
                st.session_state.generated_pdf_title,
            ).strip("._")

            st.download_button(
                translate("download_pdf"),
                data=pdf_bytes,
                file_name=f"{filename or 'document'}.pdf",
                mime="application/pdf",
            )


# =========================================================
# PDF READER
# =========================================================

def _render_pdf_reader(
    selected_model: Optional[str],
) -> None:

    st.title(
        f"OdaaCoding · {translate('reader')}"
    )

    st.caption(
        translate("pdf_reader_caption")
        + " Scanned PDFs require OCR."
    )

    upload = st.file_uploader(
        translate("upload_pdf"),
        type=["pdf"],
    )

    if upload is None:
        return

    pdf_bytes = upload.getvalue()

    fingerprint = hashlib.sha256(
        pdf_bytes
    ).hexdigest()

    if (
        st.session_state.reader_fingerprint
        != fingerprint
    ):

        st.session_state.reader_fingerprint = fingerprint

        st.session_state.reader_pages = None

        st.session_state.reader_chunks = None

        try:

            pages = extract_pdf_pages(
                pdf_bytes,
                upload.name,
            )

            chunks = chunk_pdf_pages(
                pages
            )

            st.session_state.reader_pages = pages

            st.session_state.reader_chunks = chunks

        except PDFReaderError as error:

            st.error(
                str(error)
            )

            return

    pages = st.session_state.reader_pages

    chunks = st.session_state.reader_chunks

    if not pages or not chunks:
        return

    st.success(
        translate("extracted_pages").format(
            count=len(pages)
        )
    )

    actions: Dict[str, str] = {
        "Document Summary": (
            "Summarize this document accurately."
        ),

        "Explain This Document": (
            "Explain the important concepts for a beginner."
        ),

        "Key Points": (
            "List the important points."
        ),

        "Important Definitions": (
            "Find and explain important definitions."
        ),

        "Generate Questions": (
            "Create useful study questions with answers."
        ),

        "Generate Multiple Choice Questions": (
            "Create multiple choice questions with four options. "
            "Identify the correct answer and explain it."
        ),
    }

    action_labels = {
        translate("document_summary"): "Document Summary",
        translate("explain_document"): "Explain This Document",
        translate("key_points"): "Key Points",
        translate("important_definitions"): "Important Definitions",
        translate("generate_questions"): "Generate Questions",
        translate("generate_mcq"): "Generate Multiple Choice Questions",
    }

    ask_label = translate("ask_pdf")

    selected_action = st.selectbox(
        translate("reader_action"),
        list(action_labels) + [ask_label],
    )

    action = (
        "Ask Questions About This PDF"
        if selected_action == ask_label
        else action_labels[selected_action]
    )

    question = ""

    if action == "Ask Questions About This PDF":

        question = st.text_input(
            translate("ask_question")
        )

    run = st.button(
        translate("run"),
        type="primary",
        disabled=(
            selected_model is None
            or (
                action == "Ask Questions About This PDF"
                and not question.strip()
            )
        ),
    )

    if not run:
        return

    try:

        if action == "Ask Questions About This PDF":

            relevant_chunks = find_relevant_chunks(
                chunks,
                question,
            )

            if not relevant_chunks:

                st.info(
                    "No matching text was found. "
                    "Try using words from the PDF."
                )

                return

            pages_used = tuple(
                dict.fromkeys(
                    page_number
                    for chunk in relevant_chunks
                    for page_number in chunk.page_numbers
                )
            )

            combined_text = "\n\n".join(
                chunk.text
                for chunk in relevant_chunks
            )

            prompt = (
                "Answer the following question using only "
                "the supplied PDF text.\n"
                "Do not guess or invent information.\n"
                "Cite page numbers using [Page N].\n"
                "If the answer is missing, say so clearly.\n\n"
                f"Question: {question}\n\n"
                f"PDF pages: {pages_used}\n\n"
                f"PDF text:\n{combined_text}"
            )

        else:

            prompt = (
                f"Task: {actions[action]}\n\n"
                "Use only the document content below.\n"
                "Do not invent facts.\n"
                "Cite relevant pages using [Page N].\n\n"
                + "\n\n".join(
                    chunk.text
                    for chunk in chunks
                )
            )

        with st.spinner(
            f"{selected_model} is analyzing the PDF..."
        ):

            answer = _generate_text(
                selected_model,
                prompt,
            )

        st.subheader(
            action
        )

        st.markdown(
            answer
        )

    except OllamaError as error:

        st.error(
            str(error)
        )


# =========================================================
# APPLICATION ROUTING
# =========================================================

selected_page, selected_model = _render_sidebar()

if selected_page == "chat":

    _render_chat(
        selected_model
    )

elif selected_page == "project":

    if PUBLIC_DEPLOYMENT:
        st.warning("Local workspace browsing is disabled in public mode.")
    else:
        _render_project_workspace(selected_model)

elif selected_page == "history":

    _render_chat_history()

elif selected_page == "reader":

    _render_pdf_reader(
        selected_model
    )

elif selected_page == "generator":

    _render_pdf_generator(
        selected_model
    )

elif selected_page == "settings":

    _render_settings(
        selected_model
    )