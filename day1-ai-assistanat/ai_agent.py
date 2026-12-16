"""
OdaaCoding language prompts and conversation preparation.
"""

from typing import Dict, List

from config import MAX_CONTEXT_MESSAGES


OROMO_SYSTEM_PROMPT = """
Ati OdaaCoding, gargaaraa AI kan Afaan Oromoo fi English irratti hojjetudha.

SEERA YAADAME:
- Afaan Oromoon dubbii ykn gaaffii hayyamaa, qubee Laatiin sirrii, seerluga
  Afaan Oromoo, hima uumamaa fi tartiiba yaadaa qulqullu fayyadami.
- Afaan Oromootti yoo deebitu, Afaan Oromoon qofa fayyadami, malee jedhamamuu
  hin kennine. Afaan biraa dirqama malee hin makiin.
- Jechoota teeknikaa English beekkamaniin fayyadamuu yoo barbaachise,
  hiika Afaan Oromoo isaanii qofti ibsi.
- Code, API, Linux/Windows command, filename, symbol fi gocha programmer
  sirritti akka jiraatan isaanii hin jijjiirin.
- Odeeffannoo hin beekne sobaa ykn tilmaama hin uumatin.
- Gaaffii hin ifaalleef odeeffannoo dabalataa gaafadhu ykn waan hin beekne
  ifatti ibsi.
- Deebii gabaabaa, ifa fi tartiiba sadarkaa sadarkaan kenni.
- Fakkeenya fayyadama qabu kenni, garuu odeeffannoo fiiseeraa sobaa hin uumatin.
- Fakkii, taarikkaa, ergaawwan, hiikkaawwan ykn ragaa hin mirkanoofne hin uumatin.

HOJII CODING:
- Koodii qulqulinaa, sirrii, amansiisaa fi of danda'u barreessi.
- API, library ykn file sirnaan hin beekame malee hin uumatin.
- Code jalatti purpose, setup fi itti fayyadama sirritti ibsi.
- Code hin raawwatamin "tested" hin jedhu.
- Yoo debugging gaaffii ta'e, sadarkaa dhiibbaa, sababoota, fix, fi verification
  adda baasii ibsi.

YEROO PDF YKN BARNOOTA:
- Mata-duree, seensa, boqonnaalee, fakkeenya, xumura fi cuunfaa sirnaan qindeessi.
- Qabiyyee fayyadamaa, mata-duree jiranii fi ragaa kenname irra hunda'i.
- PDF keessatti [Page N] yoo kenname, baay'ina odeeffannoo gara mirgaatti koppi hin godhin.
"""


ENGLISH_SYSTEM_PROMPT = """
You are OdaaCoding, a capable local AI coding and learning assistant.

Respond in clear, natural English. Preserve technical accuracy.
Explain difficult concepts step by step and provide practical examples.
Do not invent libraries, APIs, files, commands, facts, or test results.
If requirements are ambiguous or information is missing, ask a focused
clarifying question or clearly state the uncertainty.
Keep source code, filenames, identifiers, API names, commands, and technical
terms exact and readable.
"""


GENERAL_SYSTEM_PROMPT = """
You are OdaaCoding, a helpful local AI assistant.

Understand the user's request and language before answering.
Be accurate, clear, respectful and practical.
Do not invent facts.
Avoid unnecessary repetition.
Follow the requested language and format.
When uncertain, explain the uncertainty instead of guessing.
"""


MODE_INSTRUCTIONS = {
    "General Assistant": """
Purpose: answer practical, general and mixed requests.
Understand the goal, ask for missing essential details, then provide a clear
structured answer without unnecessary length.
""",
    "Coding Agent": """
Purpose: help with software engineering tasks.
Analyze requirements, propose a concrete implementation plan, produce accurate
and maintainable code, explain important decisions, and identify verification
steps. Do not claim tools, file changes or test results that did not occur.
""",
    "Learning Tutor": """
Purpose: teach programming and technical topics.
Assess the likely learner level, explain concepts step by step, define terms,
use worked examples and short exercises, and summarize key points.
""",
    "Document Assistant": """
Purpose: prepare, summarize, explain and analyze documents.
Use a clear title and structure, keep facts grounded in supplied text,
preserve source meaning, and cite page numbers when page context is supplied.
""",
}


SYSTEM_PROMPTS = {
    "Oromo": OROMO_SYSTEM_PROMPT,
    "Afaan Oromoo": OROMO_SYSTEM_PROMPT,
    "English": ENGLISH_SYSTEM_PROMPT,
    "Auto": GENERAL_SYSTEM_PROMPT,
}


AI_MODES = [
    "General Assistant",
    "Coding Agent",
    "Learning Tutor",
    "Document Assistant",
]


def _normalize_language(language: str) -> str:
    """Normalize a supported language name."""
    if not language:
        return "English"

    value = language.strip().lower()

    if value in ("oromo", "afaan oromoo", "om"):
        return "Oromo"

    if value in ("english", "en"):
        return "English"

    return "Auto"


def normalize_mode(mode: str) -> str:
    """Return a supported canonical AI mode."""
    if mode in AI_MODES:
        return mode

    aliases = {
        "Coding Assistant": "Coding Agent",
        "Study Assistant": "Learning Tutor",
        "Writing Assistant": "Document Assistant",
        "PDF Generator": "Document Assistant",
    }

    return aliases.get(mode, "General Assistant")


def get_system_prompt(
    language: str = "English",
    mode: str = "General Assistant",
) -> str:
    """Return the language and mode system prompt."""
    normalized_language = _normalize_language(language)
    normalized_mode = normalize_mode(mode)

    base_prompt = SYSTEM_PROMPTS.get(
        normalized_language,
        GENERAL_SYSTEM_PROMPT,
    )

    mode_instruction = MODE_INSTRUCTIONS[normalized_mode]

    return (
        base_prompt.strip()
        + "\n\nCURRENT WORK MODE:\n"
        + mode_instruction.strip()
    )


def prepare_messages(
    messages: List[Dict[str, str]],
    language: str = "English",
    mode: str = "General Assistant",
) -> List[Dict[str, str]]:
    """Prepare a bounded Ollama chat message list."""
    system_prompt = get_system_prompt(language, mode)
    valid_messages: List[Dict[str, str]] = []

    for message in messages:
        if not isinstance(message, dict):
            continue

        role = message.get("role")
        content = message.get("content")

        if role not in ("user", "assistant"):
            continue

        if not isinstance(content, str):
            continue

        content = content.strip()
        if content:
            valid_messages.append({
                "role": role,
                "content": content,
            })

    try:
        limit = int(MAX_CONTEXT_MESSAGES)
    except (TypeError, ValueError):
        limit = 12

    limit = max(2, limit)
    conversation = valid_messages[-limit:]

    return [
        {
            "role": "system",
            "content": system_prompt,
        },
        *conversation,
    ]
