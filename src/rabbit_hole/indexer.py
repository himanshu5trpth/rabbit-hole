"""Zero-dependency local folder scanner for BibTeX, Markdown, and optional PDF notes."""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
from dataclasses import replace
from pathlib import Path
from typing import Iterable

from .corpus import CorpusDocument

BIB_SUFFIXES = frozenset({".bib"})
MARKDOWN_SUFFIXES = frozenset({".md", ".markdown"})
PDF_SUFFIXES = frozenset({".pdf"})
DEFAULT_YEAR = 2024

_DOI_RE = re.compile(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+")
_YEAR_RE = re.compile(r"(?<!\d)(1[89]\d{2}|20\d{2}|2100)(?!\d)")
_FRONTMATTER_RE = re.compile(r"\A---\s*\r?\n(.*?)\r?\n---\s*\r?\n?", re.DOTALL)
_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*$", re.MULTILINE)


def _slug(text: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-")
    return slug or "doc"


def _normalize_doi(value: str) -> str:
    candidate = value.strip().strip("\"'{}")
    if not candidate:
        return ""
    candidate = re.sub(r"(?i)^doi\s*:\s*", "", candidate)
    candidate = re.sub(r"(?i)^https?://(?:dx\.)?doi\.org/", "", candidate)
    match = _DOI_RE.search(candidate)
    if not match:
        return ""
    return match.group(0).rstrip(".,;")


def _find_doi(text: str) -> str:
    match = _DOI_RE.search(text)
    return match.group(0).rstrip(".,;") if match else ""


def _parse_year(value: str) -> int | None:
    match = _YEAR_RE.search(value)
    return int(match.group(0)) if match else None


def _clean_text(value: str) -> str:
    value = value.replace("~", " ")
    value = re.sub(r"\\([&%$#_{}])", r"\1", value)
    value = value.replace("{", "").replace("}", "")
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def _strip_outer_braces(value: str) -> str:
    value = value.strip()
    if not value.startswith("{"):
        return value
    depth = 0
    for idx, ch in enumerate(value):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return value[1:idx] + value[idx + 1 :]
    return value[1:]


def _split_top_level(body: str, separator: str = ",") -> list[str]:
    parts: list[str] = []
    start = 0
    depth = 0
    in_quote = False
    escaped = False
    for idx, ch in enumerate(body):
        if in_quote:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_quote = False
            continue
        if ch == '"':
            in_quote = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth = max(0, depth - 1)
        elif ch == separator and depth == 0:
            parts.append(body[start:idx])
            start = idx + 1
    parts.append(body[start:])
    return parts


def _parse_value(raw: str) -> str:
    raw = raw.strip()
    if not raw:
        return ""
    chunks = _split_top_level(raw, "#")
    pieces: list[str] = []
    for chunk in chunks:
        chunk = chunk.strip()
        if chunk.startswith("{") and chunk.endswith("}"):
            chunk = _strip_outer_braces(chunk)
        elif len(chunk) >= 2 and chunk[0] == '"' and chunk[-1] == '"':
            chunk = chunk[1:-1]
        pieces.append(_clean_text(chunk))
    return " ".join(piece for piece in pieces if piece).strip()


def _iter_bib_entries(text: str) -> Iterable[tuple[str, str]]:
    index = 0
    length = len(text)
    while index < length:
        at = text.find("@", index)
        if at < 0:
            return
        header = re.match(r"@\s*([A-Za-z]+)\s*([{(])", text[at:])
        if not header:
            index = at + 1
            continue
        entry_type = header.group(1).lower()
        opener = header.group(2)
        closer = "}" if opener == "{" else ")"
        pos = at + header.end()
        depth = 1
        while pos < length and depth > 0:
            ch = text[pos]
            if ch == opener:
                depth += 1
            elif ch == closer:
                depth -= 1
            pos += 1
        body = text[at + header.end() : pos - 1] if depth == 0 else text[at + header.end() :]
        yield entry_type, body
        index = pos


def _parse_bib_fields(body: str) -> tuple[str, dict[str, str]]:
    parts = _split_top_level(body)
    key = ""
    field_parts = parts
    if parts:
        first = parts[0].strip()
        if len(_split_top_level(first, "=")) == 1:
            key = _clean_text(first)
            field_parts = parts[1:]
    fields: dict[str, str] = {}
    for part in field_parts:
        name, separator, value = part.partition("=")
        if not separator:
            continue
        field_name = name.strip().lower()
        if not field_name:
            continue
        fields[field_name] = _parse_value(value)
    return key, fields


def parse_bibtex(text: str, *, source: str = "") -> list[CorpusDocument]:
    """Parse BibTeX text into CorpusDocument records with DOI and year metadata."""
    documents: list[CorpusDocument] = []
    for entry_type, body in _iter_bib_entries(text):
        if entry_type in {"comment", "preamble", "string"}:
            continue
        key, fields = _parse_bib_fields(body)
        document = _bib_document(fields, key=key, source=source, entry_type=entry_type)
        documents.append(document)
    return documents


def _bib_document(fields: dict[str, str], *, key: str, source: str, entry_type: str) -> CorpusDocument:
    title = fields.get("title") or key or "Untitled"
    haystack = " ".join(
        value
        for value in (
            title,
            fields.get("abstract", ""),
            fields.get("note", ""),
            fields.get("url", ""),
            fields.get("eprint", ""),
        )
        if value
    )
    doi = _normalize_doi(fields.get("doi", "")) or _find_doi(haystack)
    year = _parse_year(fields.get("year", "") or fields.get("date", "")) or _parse_year(haystack) or DEFAULT_YEAR

    abstract = fields.get("abstract") or fields.get("note")
    if not abstract:
        author = fields.get("author", "")
        venue = fields.get("journal") or fields.get("booktitle") or ""
        abstract = _clean_text(" ".join(part for part in (author, title, venue, str(year)) if part))
    text = f"{title} {abstract}".lower()
    retracted = fields.get("retracted", "").strip().lower() in {"1", "true", "yes"} or "retracted" in text

    doc_id = _slug(key) if key else f"BIB-{hashlib.sha256((source + _fields_fingerprint(fields)).encode('utf-8')).hexdigest()[:10]}"
    return CorpusDocument(
        doc_id=doc_id,
        doi=doi,
        title=title,
        year=year,
        domain=fields.get("domain") or "local-bibtex",
        regime=fields.get("regime") or entry_type or "local-folder",
        moderator=fields.get("moderator") or "unspecified",
        stance=fields.get("stance") or "neutral",
        retracted=retracted,
        abstract=_clean_text(abstract),
    )


def _fields_fingerprint(fields: dict[str, str]) -> str:
    return "|".join(f"{name}={fields[name]}" for name in sorted(fields))


def parse_bibtex_file(path: Path, *, root: Path | None = None) -> list[CorpusDocument]:
    """Read and parse a single .bib file."""
    base = root or path.parent
    try:
        relative = path.relative_to(base)
    except ValueError:
        relative = Path(path.name)
    text = path.read_text(encoding="utf-8", errors="replace")
    documents = parse_bibtex(text, source=str(relative))
    if not documents:
        return []
    seen: dict[str, int] = {}
    resolved: list[CorpusDocument] = []
    for document in documents:
        seen[document.doc_id] = seen.get(document.doc_id, 0) + 1
        count = seen[document.doc_id]
        if count > 1:
            document = replace(document, doc_id=f"{document.doc_id}-{count}")
        resolved.append(document)
    return resolved


def _parse_frontmatter(text: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        index += 1
        if not stripped or stripped.startswith("#"):
            continue
        match = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", line)
        if not match:
            continue
        name = match.group(1).lower()
        value = match.group(2).strip()
        if value in {"|", ">"}:
            collected: list[str] = []
            while index < len(lines) and (not lines[index].strip() or lines[index][:1].isspace()):
                collected.append(lines[index].strip())
                index += 1
            fields[name] = _clean_text(" ".join(collected))
            continue
        continuation: list[str] = []
        while index < len(lines) and lines[index][:1].isspace() and not lines[index].strip().startswith("- "):
            continuation.append(lines[index].strip())
            index += 1
        if continuation:
            value = " ".join([value, *continuation]).strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if value.startswith("[") and value.endswith("]"):
            value = ", ".join(part.strip().strip("\"'") for part in value[1:-1].split(",") if part.strip())
        fields[name] = _clean_text(value)
    return fields


def _strip_markdown(text: str) -> str:
    text = re.sub(r"```.*?```", " ", text, flags=re.DOTALL)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"[*_#>`~]", " ", text)
    return _clean_text(text)


def _first_heading(text: str) -> str:
    match = _HEADING_RE.search(text)
    return _clean_text(match.group(1)) if match else ""


def parse_markdown(text: str, *, source: str = "", filename: str = "") -> CorpusDocument:
    """Parse a Markdown note, including simple YAML frontmatter metadata."""
    frontmatter: dict[str, str] = {}
    body = text
    match = _FRONTMATTER_RE.match(text)
    if match:
        frontmatter = _parse_frontmatter(match.group(1))
        body = text[match.end() :]

    stem = Path(filename or source).stem or "note"
    title = frontmatter.get("title") or frontmatter.get("name") or _first_heading(body) or stem
    abstract = (
        frontmatter.get("abstract")
        or frontmatter.get("summary")
        or frontmatter.get("description")
        or _strip_markdown(body)
    )
    if not abstract:
        abstract = title
    haystack = " ".join(part for part in (title, abstract, text) if part)
    doi = _normalize_doi(frontmatter.get("doi", "")) or _find_doi(haystack)
    year = (
        _parse_year(
            frontmatter.get("year", "")
            or frontmatter.get("date", "")
            or frontmatter.get("publication_year", "")
            or frontmatter.get("issued", "")
        )
        or _parse_year(body)
        or DEFAULT_YEAR
    )
    retracted = frontmatter.get("retracted", "").strip().lower() in {"1", "true", "yes"} or "retracted" in haystack.lower()
    doc_id = frontmatter.get("doc_id") or f"MD-{_slug(str(Path(source or filename).with_suffix('')))}"

    return CorpusDocument(
        doc_id=_slug(doc_id) if doc_id else f"MD-{_slug(stem)}",
        doi=doi,
        title=title,
        year=year,
        domain=frontmatter.get("domain") or "local-notes",
        regime=frontmatter.get("regime") or "local-folder",
        moderator=frontmatter.get("moderator") or "unspecified",
        stance=frontmatter.get("stance") or "neutral",
        retracted=retracted,
        abstract=abstract,
    )


def parse_markdown_file(path: Path, *, root: Path | None = None) -> CorpusDocument:
    """Read and parse a single Markdown file."""
    base = root or path.parent
    try:
        relative = path.relative_to(base)
    except ValueError:
        relative = Path(path.name)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_markdown(text, source=str(relative), filename=path.name)


def extract_pdf_text(path: Path) -> str | None:
    """Extract PDF text via optional pypdf/PyPDF2, falling back to pdftotext."""
    reader_class = None
    try:
        from pypdf import PdfReader as reader_class  # type: ignore[no-redef]
    except ImportError:
        try:
            from PyPDF2 import PdfReader as reader_class  # type: ignore[no-redef]
        except ImportError:
            reader_class = None

    if reader_class is not None:
        try:
            reader = reader_class(str(path))
            pages = [(page.extract_text() or "") for page in reader.pages]
            return "\n".join(pages)
        except Exception:
            pass

    executable = shutil.which("pdftotext")
    if not executable:
        return None
    try:
        completed = subprocess.run(
            [executable, str(path), "-"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return completed.stdout if completed.returncode == 0 else None


def parse_pdf_file(path: Path, *, root: Path | None = None) -> CorpusDocument | None:
    """Parse a PDF into a CorpusDocument when an optional extractor is available."""
    text = extract_pdf_text(path)
    if not text or not text.strip():
        return None
    base = root or path.parent
    try:
        relative = path.relative_to(base)
    except ValueError:
        relative = Path(path.name)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    title = lines[0] if lines else path.stem
    if len(title) > 200:
        title = path.stem
    abstract = _clean_text(text)
    doi = _find_doi(text)
    year = _parse_year(text) or DEFAULT_YEAR
    return CorpusDocument(
        doc_id=f"PDF-{_slug(str(Path(relative).with_suffix('')))}",
        doi=doi,
        title=_clean_text(title),
        year=year,
        domain="local-pdf",
        regime="local-folder",
        moderator="unspecified",
        stance="neutral",
        retracted="retracted" in text.lower(),
        abstract=abstract,
    )


def _should_skip(relative: Path) -> bool:
    return any(part.startswith(".") or part in {"__pycache__", "node_modules"} for part in relative.parts)


def scan_folder(
    folder: str | Path,
    *,
    recursive: bool = True,
    include_pdf: bool = True,
) -> list[CorpusDocument]:
    """Scan a folder for .bib, .md, and optional .pdf sources into corpus records."""
    root = Path(folder).expanduser()
    if not root.exists():
        raise FileNotFoundError(f"Folder not found: {root}")
    if not root.is_dir():
        raise ValueError(f"Not a folder: {root}")

    candidates = root.rglob("*") if recursive else root.glob("*")
    documents: list[CorpusDocument] = []
    seen_ids: set[str] = set()

    for path in sorted(candidates, key=lambda item: str(item.relative_to(root)).lower()):
        if not path.is_file():
            continue
        relative = path.relative_to(root)
        if _should_skip(relative):
            continue
        suffix = path.suffix.lower()
        try:
            if suffix in BIB_SUFFIXES:
                parsed = parse_bibtex_file(path, root=root)
            elif suffix in MARKDOWN_SUFFIXES:
                parsed = [parse_markdown_file(path, root=root)]
            elif suffix in PDF_SUFFIXES and include_pdf:
                pdf_document = parse_pdf_file(path, root=root)
                parsed = [pdf_document] if pdf_document is not None else []
            else:
                continue
        except (OSError, UnicodeError):
            continue

        for document in parsed:
            doc_id = document.doc_id
            suffix_index = 2
            while doc_id in seen_ids:
                doc_id = f"{document.doc_id}-{suffix_index}"
                suffix_index += 1
            seen_ids.add(doc_id)
            documents.append(replace(document, doc_id=doc_id))

    return documents


def index_folder(
    folder: str | Path,
    store: object,
    *,
    recursive: bool = True,
    include_pdf: bool = True,
    replace_corpus: bool = True,
) -> list[CorpusDocument]:
    """Scan a folder and load the parsed records into a BurrowStore FTS5 index."""
    documents = scan_folder(folder, recursive=recursive, include_pdf=include_pdf)
    index_corpus = getattr(store, "index_corpus")
    index_corpus(documents, replace=replace_corpus)
    return documents


class FolderIndexer:
    """Convenience wrapper around scan_folder for object-oriented callers."""

    def __init__(
        self,
        folder: str | Path,
        *,
        recursive: bool = True,
        include_pdf: bool = True,
    ) -> None:
        self.folder = Path(folder)
        self.recursive = recursive
        self.include_pdf = include_pdf

    def scan(self) -> list[CorpusDocument]:
        return scan_folder(
            self.folder,
            recursive=self.recursive,
            include_pdf=self.include_pdf,
        )

    def index(self, store: object, *, replace: bool = True) -> list[CorpusDocument]:
        documents = self.scan()
        getattr(store, "index_corpus")(documents, replace=replace)
        return documents


load_folder = scan_folder
scan = scan_folder
