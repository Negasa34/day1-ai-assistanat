# OdaaCoding

**Your Local AI Coding Agent**

*Code. Learn. Build. Innovate.*

OdaaCoding is a local-first coding workspace built with Streamlit and Ollama.
It helps users learn programming, understand code, and work with technical
documents. It includes AI Chat, a PDF Generator, and a PDF Reader. Chat messages,
document prompts, and uploaded PDF text are sent only to the Ollama URL
configured for the app (by default, `http://localhost:11434`). No paid AI or PDF
services are used.

## Requirements

- Windows 10 or later
- Python 3.11 or later
- Ollama for Windows and a locally installed model

## Install and run (Windows PowerShell)

In the project folder:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If PowerShell prevents environment activation, use the virtual environment's
Python directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Install Ollama and download the model you want to use. For the model from the
project setup:

```powershell
ollama pull qwen2.5-coder:7b
```

Start Ollama (if it is not already running), then run the app:

```powershell
ollama serve
```

In another PowerShell window:

```powershell
Set-Location 'C:\Users\dell\7-practical-a-bootcamp\day1-ai-assistanat'
.\.venv\Scripts\Activate.ps1
python -m streamlit run app.py
```

The virtual-environment alternative is:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open the local URL printed by Streamlit, usually `http://localhost:8501`.

## Features

### AI Chat

The chat streams responses from the selected locally installed Ollama model.
Use **New Chat** to start a conversation and **Chat History** to revisit chats
during the current Streamlit session. Conversations are stored in SQLite. The
welcome screen includes Afaan Oromoo and English; Settings lets you change
interface labels and switch between dark and light themes. Interface language
selection does not change or train the AI model.

### AI PDF Generator

Choose a title, subject, language, document type, and length. Ollama generates
Markdown-formatted educational content. Review the content preview and download
the PDF. PDFs are built in memory; the app does not save generated files to the
project directory.

ReportLab uses an installed Unicode TrueType font (Windows Arial/Calibri when
available, otherwise its bundled Vera font) for Afaan Oromoo and other
characters supported by that font. If a character is not supported, PDF
creation reports the issue instead of silently substituting it. Markdown
headings, lists, code fences, and explicit `\pagebreak` markers are formatted;
ordinary long documents flow across pages automatically.

### AI PDF Reader

Upload a selectable-text PDF up to 20 MB. The app extracts text locally with
`pypdf`, preserves page numbers, and splits long documents into bounded sections
before asking Ollama for summaries, explanations, study questions, or grounded
answers. Answers use matching document sections and cite their page numbers
when possible.

Encrypted PDFs without an empty password, damaged PDFs, and files with no
extractable text are rejected with an explanation. Scanned PDFs require OCR,
which is not included. Text retrieval uses matching words, so rephrasing a
question with terms found in the document can help.

## Configuration

The existing environment variables remain supported:

```text
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5-coder:7b
OLLAMA_TIMEOUT=180
```

Copy `.env.example` to `.env` if you want to set these locally, and set
`OLLAMA_MODEL` to the model already used by your Ollama setup (for example
`qwen2.5-coder:7b`). Keep `.env` private; it is ignored by Git.
The model selector lists models installed in Ollama, preferring the configured
default when present.

## Deploy on Streamlit Community Cloud

1. Push this repository to GitHub without `.env`, `.streamlit/secrets.toml`,
   local databases, uploaded PDFs, or `.venv`. The repository's `.gitignore`
   excludes these local files.
2. In Streamlit Community Cloud, create an app from this repository and set
   **Main file path** to `day1-ai-assistanat/app.py`. The pinned
   `day1-ai-assistanat/requirements.txt` is alongside the entry point and is
   used to install its Python dependencies.
3. Before sharing the app, open its **Secrets** settings and add:

   ```toml
   ODAACODING_PUBLIC_DEPLOYMENT = true
   ```

   This enables public mode, which removes project browsing and file editing.
   Do not add credentials or private data to the repository.
4. Choose a Community Cloud-supported Python version compatible with the
   pinned packages, then deploy.

Community Cloud does not connect to Ollama running on a visitor's computer.
Its `localhost` is the app container, and this project does not configure or
call any hosted model endpoint. When Ollama is unreachable, the app clearly
reports that local AI inference is not connected; chat and AI-powered PDF
generation/analysis require running OdaaCoding locally with Ollama. The PDF
Reader can still extract text, and the PDF tools remain available in the UI.

In public mode, chat history uses a separate temporary SQLite file for each
Streamlit session under the system temporary directory. It is not durable and
may be removed when the app restarts or sleeps. Uploaded PDFs and generated
PDFs are handled in memory and are not written to the project. Local mode
continues to use the usual `data/odaacoding.db` and local workspace features.

## How it works

- `config.py` loads settings from environment variables or local `.env`, and
  switches to temporary, session-scoped storage in public deployment mode.
- `agent.py` provides the core agent, a controlled tool registry, execution
  planning and Ollama chat orchestration. No filesystem or terminal tools are
  registered outside the selected workspace in this phase.
- `tools/file_tools.py` provides workspace-restricted read, list, create and
  approved-edit operations.
- `tools/folder_browser.py` provides local folder navigation, drive selection,
  Back/Home, and safe creation of new workspace directories.
- `tools/project_scanner.py` detects project structure, languages, frameworks
  and safe source context.
- `ai_agent.py` provides consistent Afaan Oromoo/English prompts and the four
  unified AI modes.
- `ollama_client.py` calls the Ollama HTTP API. The existing streaming chat
  implementation is reused for chat and both PDF features.
- `pdf_generator.py` turns generated text into a formatted PDF in memory.
- `pdf_reader.py` validates uploads, extracts local page text, and prepares
  bounded context chunks with page references.
- `ui.py` provides the OdaaCoding design system, theme styles, and primary
  English/Afaan Oromoo interface labels.
- `app.py` provides chat, chat history, settings, and the two PDF tools. It
  routes prompts to the configured Ollama server. PDF uploads are not sent to
  any external service by this application.

## Test PDF helpers (PowerShell)

From the project directory:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

These tests check PDF generation, Unicode text, page numbering, extraction,
chunking, validation, and local text-grounding selection. To test AI generation
and answers interactively, start Ollama and the Streamlit app, then open the PDF
pages in the sidebar.

## Project files

```text
day1-ai-assistanat/
├── app.py
├── agent.py
├── ai_agent.py
├── config.py
├── ollama_client.py
├── pdf_generator.py
├── pdf_reader.py
├── ui.py
├── requirements.txt
├── tests/
│   └── test_pdf_features.py
├── .env.example
├── .gitignore
└── README.md
```
