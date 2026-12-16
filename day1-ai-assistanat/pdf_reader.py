"""PDF extraction and text search utilities."""

from dataclasses import dataclass
from io import BytesIO
from typing import List, Tuple

from pypdf import PdfReader


class PDFReaderError(Exception):
    """Raised when PDF reading fails."""


@dataclass
class PDFChunk:
    """A group of PDF text pages."""

    page_numbers: Tuple[int, ...]
    text: str


@dataclass
class PDFPage:
    """A page of extracted PDF text."""

    page_number: int
    text: str


def extract_pdf_pages(
    pdf_bytes: bytes,
    filename: str = "document.pdf",
) -> List[PDFPage]:
    """Extract text from every PDF page."""

    if not pdf_bytes:
        raise PDFReaderError(
            "PDF file duwwaa dha."
        )

    if not filename.lower().endswith(".pdf"):
        raise PDFReaderError(
            "PDF file with .pdf extension fayyadami."
        )

    try:
        reader = PdfReader(
            BytesIO(pdf_bytes)
        )

        if reader.is_encrypted:
            raise PDFReaderError(
                "PDF kun password qaba. PDF password hin qabne fayyadami."
            )

        pages = []

        for index, page in enumerate(reader.pages):

            text = page.extract_text() or ""

            pages.append(
                PDFPage(
                    page_number=index + 1,
                    text=text.strip(),
                )
            )

        if not pages:
            raise PDFReaderError(
                "PDF kana keessaa fuulli tokko illee hin argamne."
            )

        if not any(page.text for page in pages):
            raise PDFReaderError(
                "PDF kana keessaa barruun hin argamne. "
                "Tarii scanned PDF ta'uu danda'a; OCR barbaachisa."
            )

        return pages

    except PDFReaderError:
        raise

    except Exception as error:
        raise PDFReaderError(
            f"PDF dubbisuun hin danda'amne: {error}"
        ) from error


def chunk_pdf_pages(
    pages: List[dict],
    max_chars: int = 5000,
) -> List[PDFChunk]:
    """Combine PDF pages into manageable text chunks."""

    if max_chars < 50:
        raise ValueError(
            "max_chars must be at least 50."
        )

    chunks = []

    current_text = []
    current_pages = []
    current_length = 0

    for page in pages:
        if isinstance(page, PDFPage):
            page_text = page.text.strip()
            page_number = page.page_number
        elif isinstance(page, dict):
            page_text = page.get("text", "").strip()
            page_number = page["page_number"]
        else:
            continue

        if not page_text:
            continue

        if len(page_text) > max_chars:
            if current_text:
                chunks.append(
                    PDFChunk(
                        page_numbers=tuple(current_pages),
                        text="\n\n".join(current_text),
                    )
                )
                current_text = []
                current_pages = []
                current_length = 0

            body_limit = max(1, max_chars - len(f"[Page {page_number}]\n"))
            for start in range(0, len(page_text), body_limit):
                part = page_text[start:start + body_limit]
                chunks.append(
                    PDFChunk(
                        page_numbers=(page_number,),
                        text=f"[Page {page_number}]\n{part}",
                    )
                )
            continue

        if (
            current_text
            and current_length + len(page_text) > max_chars
        ):

            chunks.append(
                PDFChunk(
                    page_numbers=tuple(current_pages),
                    text="\n\n".join(current_text),
                )
            )

            current_text = []
            current_pages = []
            current_length = 0

        current_text.append(
            f"[Page {page_number}]\n{page_text}"
        )

        current_pages.append(page_number)

        current_length += len(page_text)

    if current_text:

        chunks.append(
            PDFChunk(
                page_numbers=tuple(current_pages),
                text="\n\n".join(current_text),
            )
        )

    return chunks


def find_relevant_chunks(
    chunks: List[PDFChunk],
    question: str,
    max_results: int = 3,
) -> List[PDFChunk]:
    """Find chunks that share meaningful words with a question."""

    question_words = {
        word.lower().strip(".,!?;:()[]{}\"'")
        for word in question.split()
        if len(word.strip(".,!?;:()[]{}\"'")) > 2
    }

    if not question_words:
        return chunks[:max_results]

    scored = []

    for chunk in chunks:

        text_words = {
            word.lower().strip(".,!?;:()[]{}\"'")
            for word in chunk.text.split()
        }

        score = len(question_words.intersection(text_words))

        if score > 0:
            scored.append(
                (score, chunk)
            )

    scored.sort(
        key=lambda item: item[0],
        reverse=True,
    )

    return [
        chunk
        for _, chunk in scored[:max_results]
    ]
