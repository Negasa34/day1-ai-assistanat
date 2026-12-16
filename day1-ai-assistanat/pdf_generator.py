
"""
OdaaCoding PDF Generator

Creates structured PDF documents from AI-generated text.
Supports Afaan Oromoo Latin characters and English.
"""

import re
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab import __file__ as reportlab_init
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import (
    getSampleStyleSheet,
    ParagraphStyle,
)
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    PageBreak,
    HRFlowable,
    KeepTogether,
)


class PDFGenerationError(Exception):
    """Raised when PDF generation fails."""


def _clean_markdown(text: str) -> str:
    """Clean common Markdown formatting safely."""

    if not isinstance(text, str):
        return ""

    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")

    # Remove code fence markers while preserving their content.
    text = re.sub(r"```[a-zA-Z0-9_+-]*\n?", "", text)

    # Remove horizontal Markdown separators.
    text = re.sub(r"(?m)^\s*[-*_]{3,}\s*$", "", text)

    return text.strip()


def _add_page_number(canvas, document):
    """Draw page number and footer."""

    canvas.saveState()

    page_number = canvas.getPageNumber()

    canvas.setFont("OdaaUnicode", 8)
    canvas.setFillColor(colors.HexColor("#64748b"))

    canvas.drawString(
        20 * mm,
        12 * mm,
        "OdaaCoding | Code. Learn. Build. Innovate.",
    )

    canvas.drawRightString(
        190 * mm,
        12 * mm,
        f"Page {page_number}",
    )

    canvas.setStrokeColor(colors.HexColor("#e2e8f0"))
    canvas.setLineWidth(0.5)

    canvas.line(
        20 * mm,
        16 * mm,
        190 * mm,
        16 * mm,
    )

    canvas.restoreState()


def _find_unicode_font() -> Path:
    """Find an installed TTF font that supports Afaan Oromoo Latin text."""
    candidates = [
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/calibri.ttf"),
        Path(reportlab_init).parent / "fonts" / "Vera.ttf",
    ]

    for candidate in candidates:
        if candidate.is_file():
            return candidate

    raise PDFGenerationError(
        "Unicode TrueType font PDF uumuuuf hin argamne."
    )


def _find_unicode_bold_font() -> Path:
    """Find a matching bold TTF font."""
    candidates = [
        Path("C:/Windows/Fonts/arialbd.ttf"),
        Path("C:/Windows/Fonts/calibrib.ttf"),
        Path(reportlab_init).parent / "fonts" / "VeraBd.ttf",
    ]

    for candidate in candidates:
        if candidate.is_file():
            return candidate

    return _find_unicode_font()


def _make_styles():
    """Create document styles."""

    styles = getSampleStyleSheet()

    font_regular = _find_unicode_font()
    font_bold = _find_unicode_bold_font()

    pdfmetrics.registerFont(
        TTFont("OdaaUnicode", str(font_regular))
    )
    pdfmetrics.registerFont(
        TTFont("OdaaUnicode-Bold", str(font_bold))
    )

    styles.add(
        ParagraphStyle(
            name="OdaaTitle",
            parent=styles["Title"],
            fontName="OdaaUnicode-Bold",
            fontSize=21,
            leading=28,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#1d4ed8"),
            spaceAfter=18,
        )
    )

    styles.add(
        ParagraphStyle(
            name="OdaaHeading1",
            parent=styles["Heading1"],
            fontName="OdaaUnicode-Bold",
            fontSize=16,
            leading=21,
            textColor=colors.HexColor("#1e40af"),
            spaceBefore=15,
            spaceAfter=9,
            keepWithNext=True,
        )
    )

    styles.add(
        ParagraphStyle(
            name="OdaaHeading2",
            parent=styles["Heading2"],
            fontName="OdaaUnicode-Bold",
            fontSize=12,
            leading=17,
            textColor=colors.HexColor("#334155"),
            spaceBefore=10,
            spaceAfter=6,
            keepWithNext=True,
        )
    )

    styles.add(
        ParagraphStyle(
            name="OdaaBody",
            parent=styles["BodyText"],
            fontName="OdaaUnicode",
            fontSize=10,
            leading=16,
            alignment=TA_LEFT,
            textColor=colors.HexColor("#1f2937"),
            spaceAfter=8,
            wordWrap="LTR",
        )
    )

    styles.add(
        ParagraphStyle(
            name="OdaaBullet",
            parent=styles["OdaaBody"],
            leftIndent=15,
            firstLineIndent=-9,
            spaceAfter=5,
        )
    )

    styles.add(
        ParagraphStyle(
            name="OdaaCode",
            parent=styles["Code"],
            fontName="Courier",
            fontSize=8,
            leading=11,
            backColor=colors.HexColor("#f1f5f9"),
            borderPadding=7,
            spaceBefore=5,
            spaceAfter=8,
        )
    )

    return styles


def _inline_format(text: str) -> str:
    """Convert a small safe subset of Markdown to ReportLab markup."""

    text = escape(text)

    # Bold text: **text**
    text = re.sub(
        r"\*\*(.+?)\*\*",
        r"<b>\1</b>",
        text,
    )

    # Italic text: *text*
    text = re.sub(
        r"(?<!\*)\*([^*]+)\*(?!\*)",
        r"<i>\1</i>",
        text,
    )

    # Inline code.
    text = re.sub(
        r"`([^`]+)`",
        r'<font name="Courier">\1</font>',
        text,
    )

    return text


def _build_story(title: str, content: str, styles):
    """Convert document text into ReportLab flowables."""

    story = []

    story.append(
        Paragraph(
            _inline_format(title),
            styles["OdaaTitle"],
        )
    )

    story.append(
        HRFlowable(
            width="100%",
            thickness=1,
            color=colors.HexColor("#dbeafe"),
            spaceAfter=15,
        )
    )

    lines = _clean_markdown(content).split("\n")

    paragraph_buffer = []
    in_code_block = False
    code_buffer = []
    list_buffer = []

    def flush_paragraph():
        if paragraph_buffer:
            paragraph_text = " ".join(
                item.strip() for item in paragraph_buffer
            ).strip()

            if paragraph_text:
                story.append(
                    Paragraph(
                        _inline_format(paragraph_text),
                        styles["OdaaBody"],
                    )
                )

            paragraph_buffer.clear()

    def flush_list():
        if list_buffer:
            for item in list_buffer:
                story.append(
                    Paragraph(
                        "• " + _inline_format(item),
                        styles["OdaaBullet"],
                    )
                )

            list_buffer.clear()

    def flush_code():
        if code_buffer:
            code_text = escape("\n".join(code_buffer))

            story.append(
                Paragraph(
                    code_text.replace("\n", "<br/>"),
                    styles["OdaaCode"],
                )
            )

            code_buffer.clear()

    for raw_line in lines:
        line = raw_line.strip()

        if line.startswith("```"):
            flush_paragraph()
            flush_list()

            if in_code_block:
                flush_code()
                in_code_block = False
            else:
                in_code_block = True

            continue

        if in_code_block:
            code_buffer.append(raw_line)
            continue

        if not line:
            flush_paragraph()
            flush_list()
            continue

        if line == "[PAGE BREAK]":
            flush_paragraph()
            flush_list()
            story.append(PageBreak())
            continue

        heading_match = re.match(r"^(#{1,3})\s+(.+)$", line)

        if heading_match:
            flush_paragraph()
            flush_list()

            level = len(heading_match.group(1))
            heading_text = _inline_format(
                heading_match.group(2)
            )

            style_name = (
                "OdaaHeading1"
                if level == 1
                else "OdaaHeading2"
            )

            story.append(
                Paragraph(
                    heading_text,
                    styles[style_name],
                )
            )

            continue

        bullet_match = re.match(r"^[-*+]\s+(.+)$", line)

        if bullet_match:
            flush_paragraph()
            list_buffer.append(bullet_match.group(1))
            continue

        numbered_match = re.match(r"^\d+[.)]\s+(.+)$", line)

        if numbered_match:
            flush_paragraph()
            flush_list()

            story.append(
                Paragraph(
                    _inline_format(line),
                    styles["OdaaBullet"],
                )
            )

            continue

        flush_list()
        paragraph_buffer.append(line)

    flush_paragraph()
    flush_list()

    if in_code_block:
        flush_code()

    if not story:
        raise PDFGenerationError(
            "PDF keessatti barruun hin jiru."
        )

    return story


def create_pdf(title: str, content: str) -> bytes:
    """
    Generate a PDF and return its bytes.

    Compatible with:
        create_pdf(title, content) -> bytes
    """

    try:
        if not isinstance(title, str) or not title.strip():
            raise PDFGenerationError(
                "Mata-dureen PDF duwwaa ta'uu hin qabu."
            )

        if not isinstance(content, str) or not content.strip():
            raise PDFGenerationError(
                "Barruun PDF uumuuf kenname duwwaa dha."
            )

        buffer = BytesIO()

        document = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=20 * mm,
            leftMargin=20 * mm,
            topMargin=20 * mm,
            bottomMargin=23 * mm,
            title=title,
            author="OdaaCoding",
            subject="Document generated by OdaaCoding",
        )

        styles = _make_styles()

        story = _build_story(
            title.strip(),
            content,
            styles,
        )

        document.build(
            story,
            onFirstPage=_add_page_number,
            onLaterPages=_add_page_number,
        )

        pdf_bytes = buffer.getvalue()
        buffer.close()

        if not pdf_bytes.startswith(b"%PDF"):
            raise PDFGenerationError(
                "PDF sirriitti uumamuu hin dandeenye."
            )

        return pdf_bytes

    except PDFGenerationError:
        raise

    except Exception as exc:
        raise PDFGenerationError(
            f"PDF uumuun hin milkoofne: {exc}"
        ) from exc

