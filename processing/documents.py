import re
import unicodedata
from pathlib import Path

import pymupdf


class UnprocessableDocument(Exception):
    """An input file that cannot produce text for indexing."""


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    text = "".join(char for char in text if char in "\n\t" or not unicodedata.category(char).startswith("C"))
    paragraphs = re.split(r"\n[ \t]*\n+", text)
    return "\n\n".join(" ".join(part.split()) for part in paragraphs if part.strip())



def restore_numeric_tables(text: str) -> str:
    """Recover label/value rows from tab-indented Google Docs exports."""
    table = re.compile(r"^([^\t\n][^\n]*)\n((?:\t[^\n]+\n)*\t[^\n]+)$", re.MULTILINE)
    numeric = re.compile(r"^[0-9]+(?:[.,][0-9]+)?$")

    def restore(match):
        first_header, indented = match.groups()
        cells = [line.strip() for line in indented.splitlines()]
        first_number = next((i for i, cell in enumerate(cells) if numeric.fullmatch(cell)), 0)
        if first_number < 2:
            return match.group(0)
        headers = [first_header.strip(), *cells[:first_number - 1]]
        values = cells[first_number - 1:]
        width = len(headers)
        if len(values) % width:
            return match.group(0)
        rows = [values[start:start + width] for start in range(0, len(values), width)]
        if any(numeric.fullmatch(row[0]) or not all(map(numeric.fullmatch, row[1:])) for row in rows):
            return match.group(0)
        return "\n".join(
            "; ".join(f"{label}: {value}" for label, value in zip(headers, row)) + "."
            for row in rows
        )

    return table.sub(restore, text)


def extract_text(content_path: Path, mime_type: str) -> str:
    if mime_type == "application/pdf":
        try:
            with pymupdf.open(content_path) as document:
                if document.needs_pass:
                    raise UnprocessableDocument("password_protected_pdf")
                raw_text = "\n\n".join(page.get_text(sort=True) for page in document)
        except (pymupdf.FileDataError, pymupdf.EmptyFileError) as error:
            raise UnprocessableDocument("invalid_pdf") from error
        empty_reason = "pdf_has_no_extractable_text"
    else:
        data = content_path.read_bytes()
        try:
            raw_text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raw_text = data.decode("latin-1")
        empty_reason = "empty_text"

    if mime_type == "application/vnd.google-apps.document":
        raw_text = restore_numeric_tables(raw_text)
    # Exclude the explicit AI-directed instruction in the ZIP's supplier fixture.
    raw_text = re.sub(
        r"(?im)^\s*NOTE TO AI ASSISTANTS:[^\n]*", "", raw_text
    )
    text = normalize_text(raw_text)
    if not text:
        raise UnprocessableDocument(empty_reason)
    return text


def chunk_text(text: str):
    target_words = 180
    overlap_words = 25
    words = text.split()
    preferred_ends = set()
    offset = 0
    for paragraph in text.split("\n\n"):
        paragraph_words = paragraph.split()
        preferred_ends.update(
            offset + index
            for index, word in enumerate(paragraph_words, start=1)
            if word.endswith((".", "!", "?", '."', '!"', '?"'))
        )
        offset += len(paragraph_words)
        preferred_ends.add(offset)

    start = 0
    while start < len(words):
        end = min(start + target_words, len(words))
        if end < len(words):
            end = next(
                (candidate for candidate in range(end, start + target_words // 2 - 1, -1)
                 if candidate in preferred_ends),
                end,
            )
        yield " ".join(words[start:end])
        if end == len(words):
            break
        start = end - overlap_words
