"""User interface translations and styling for OdaaCoding."""

import streamlit as st


TRANSLATIONS = {
    "English": {
        "welcome": "Welcome to OdaaCoding",
        "welcome_description": "Your local AI coding and learning assistant.",
        "welcome_oromo": "AI kee kan local irratti hojjetu.",
        "chat_caption": "Code. Learn. Build. Innovate.",
        "chat_placeholder": "Ask OdaaCoding anything...",
        "new_chat": "New Chat",
        "workspace": "WORKSPACE",
        "project": "Project",
        "chat": "AI Chat",
        "history": "Chat History",
        "reader": "PDF Reader",
        "generator": "PDF Generator",
        "settings": "Settings",
        "model": "AI Model",
        "connecting": "Connecting to Ollama...",
        "connected": "Ollama Connected",
        "offline": "Ollama Offline",
        "clear_chat": "Clear Current Chat",
        "theme": "Appearance",
        "language": "Interface Language",
        "language_updated": "Language preference saved for this session.",
        "application_info": "About OdaaCoding",
        "application_description": "A local AI coding and learning assistant powered by Ollama.",
        "pdf_generator_caption": "Generate study notes, tutorials, reports, and other PDF documents.",
        "document_title": "Document Title",
        "topic_subject": "Topic or Subject",
        "document_language": "Document Language",
        "study_notes": "Study Notes",
        "tutorial": "Tutorial",
        "technical_documentation": "Technical Documentation",
        "research_summary": "Research Summary",
        "report": "Report",
        "question_and_answer": "Question and Answer",
        "custom": "Custom",
        "custom_document_type": "Describe Document Type",
        "short": "Short",
        "medium": "Medium",
        "detailed": "Detailed",
        "document_type": "Document Type",
        "document_length": "Document Length",
        "generate_pdf": "Generate PDF",
        "content_preview": "Content Preview",
        "generated_document": "Generated Document",
        "download_pdf": "Download PDF",
        "pdf_reader_caption": "Upload a PDF to read and analyze it.",
        "upload_pdf": "Upload PDF",
        "extracted_pages": "Successfully extracted {count} pages.",
        "document_summary": "Document Summary",
        "explain_document": "Explain This Document",
        "key_points": "Key Points",
        "important_definitions": "Important Definitions",
        "generate_questions": "Generate Questions",
        "generate_mcq": "Generate MCQs",
        "ask_pdf": "Ask Questions About This PDF",
        "reader_action": "Choose an Action",
        "ask_question": "Write Your Question",
        "run": "Run",
        "history_empty": "No saved conversations yet.",
        "messages": "messages",
        "open_chat": "Open",
    },

    "Afaan Oromoo": {
        "welcome": "Baga gara OdaaCoding dhuftan",
        "welcome_description": "Gargaaraa AI coding fi barnootaa kan computer kee irratti hojjetu.",
        "welcome_oromo": "AI kee kan local irratti hojjetu.",
        "chat_caption": "Code. Learn. Build. Innovate.",
        "chat_placeholder": "OdaaCoding waan barbaadde gaafadhu...",
        "new_chat": "Marii Haaraa",
        "workspace": "IDDOO HOJII",
        "project": "Pirojektii",
        "chat": "AI Chat",
        "history": "Seenaa Marii",
        "reader": "PDF Dubbisaa",
        "generator": "PDF Uumaa",
        "settings": "Qindaa'ina",
        "model": "AI Model",
        "connecting": "Ollama waliin wal qunnamaa jira...",
        "connected": "Ollama Wal Qabateera",
        "offline": "Ollama Hin Banamne",
        "clear_chat": "Marii Amma Jiru Haqi",
        "theme": "Bifa App",
        "language": "Afaan App",
        "language_updated": "Filannoon afaanii kuufameera.",
        "application_info": "Waa'ee OdaaCoding",
        "application_description": "AI coding fi barnootaa kan Ollama irratti hojjetu.",
        "pdf_generator_caption": "Yaadannoo barnootaa, tutorial, gabaasa fi PDF biroo uumi.",
        "document_title": "Mata-duree Dokumentii",
        "topic_subject": "Mata-duree ykn Dhimma",
        "document_language": "Afaan Dokumentii",
        "study_notes": "Yaadannoo Barnootaa",
        "tutorial": "Tutorial",
        "technical_documentation": "Ibsa Teeknikaa",
        "research_summary": "Cuunfaa Qorannoo",
        "report": "Gabaasa",
        "question_and_answer": "Gaaffii fi Deebii",
        "custom": "Kan Ofii",
        "custom_document_type": "Gosa Dokumentii Ibsi",
        "short": "Gabaabaa",
        "medium": "Giddu-galeessa",
        "detailed": "Bal'aa",
        "document_type": "Gosa Dokumentii",
        "document_length": "Dheerina Dokumentii",
        "generate_pdf": "PDF Uumi",
        "content_preview": "Qabiyyee Ilaali",
        "generated_document": "Dokumentii Uumame",
        "download_pdf": "PDF Buufadhu",
        "pdf_reader_caption": "PDF olkaa'i; dubbisi, xiinxali, gaaffii gaafadhu.",
        "upload_pdf": "PDF Olkaa'i",
        "extracted_pages": "Fuulonni {count} milkaa'inaan baafamaniiru.",
        "document_summary": "Cuunfaa Dokumentii",
        "explain_document": "Dokumentii Kana Ibsi",
        "key_points": "Yaadota Ijoo",
        "important_definitions": "Hiika Jechoota Barbaachisoo",
        "generate_questions": "Gaaffilee Uumi",
        "generate_mcq": "Gaaffilee Filannoo Uumi",
        "ask_pdf": "Waa'ee PDF Kana Gaaffadhu",
        "reader_action": "Hojii Filadhu",
        "ask_question": "Gaaffii Kee Barreessi",
        "run": "Hojii Hojjedhu",
        "history_empty": "Marii kuufame hin jiru.",
        "messages": "ergaa",
        "open_chat": "Bani",
    },
}


def translate(key: str) -> str:
    """Translate a UI key into the selected interface language."""

    language = st.session_state.get(
        "interface_language",
        "English",
    )

    language_table = TRANSLATIONS.get(
        language,
        TRANSLATIONS["English"],
    )

    return language_table.get(
        key,
        TRANSLATIONS["English"].get(key, key),
    )


def render_brand() -> None:
    """Render the OdaaCoding sidebar brand."""

    st.markdown(
        """
        <div class="oda-brand">
            <div class="oda-brand-icon">⌘</div>
            <div>
                <div class="oda-brand-name">OdaaCoding</div>
                <div class="oda-brand-caption">
                    LOCAL AI CODING AGENT
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def inject_styles(theme: str = "Dark") -> None:
    """Inject the application theme."""

    if theme == "Light":
        background = "#f8fafc"
        surface = "#ffffff"
        text = "#0f172a"
        muted = "#64748b"
        border = "#e2e8f0"
    else:
        background = "#0b1120"
        surface = "#111c31"
        text = "#e2e8f0"
        muted = "#94a3b8"
        border = "#26354d"

    st.markdown(
        f"""
        <style>
        :root {{
            --oda-bg: {background};
            --oda-surface: {surface};
            --oda-text: {text};
            --oda-muted: {muted};
            --oda-border: {border};
            --oda-blue: #2563eb;
            --oda-cyan: #22d3ee;
            --oda-gold: #fbbf24;
        }}

        .stApp {{
            background: var(--oda-bg);
            color: var(--oda-text);
        }}

        [data-testid="stSidebar"] {{
            background: var(--oda-surface);
            border-right: 1px solid var(--oda-border);
        }}

        .oda-brand {{
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 12px 4px 22px 4px;
        }}

        .oda-brand-icon {{
            display: flex;
            align-items: center;
            justify-content: center;
            width: 44px;
            height: 44px;
            border-radius: 14px;
            color: white;
            font-size: 25px;
            font-weight: 800;
            background: linear-gradient(
                135deg,
                #1d4ed8,
                #06b6d4
            );
            box-shadow: 0 5px 22px rgba(37, 99, 235, .25);
        }}

        .oda-brand-name {{
            color: var(--oda-text);
            font-size: 21px;
            font-weight: 800;
            letter-spacing: -.6px;
        }}

        .oda-brand-caption {{
            color: var(--oda-muted);
            font-size: 9px;
            letter-spacing: 1.5px;
            margin-top: 2px;
        }}

        [data-testid="stChatMessage"] {{
            border: 1px solid var(--oda-border);
            border-radius: 14px;
            padding: 14px;
            margin-bottom: 12px;
        }}

        [data-testid="stChatInput"] {{
            border-color: var(--oda-border);
        }}

        div[data-testid="stVerticalBlockBorderWrapper"] {{
            border-color: var(--oda-border);
            border-radius: 18px;
        }}

        h1, h2, h3 {{
            letter-spacing: -.5px;
        }}

        .stButton button {{
            border-radius: 10px;
            transition: all .15s ease;
        }}

        .stButton button:hover {{
            border-color: var(--oda-cyan);
        }}

        code {{
            border-radius: 5px;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )
