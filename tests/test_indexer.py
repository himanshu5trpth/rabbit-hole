"""Unit tests for the local BibTeX, Markdown, and PDF folder indexer."""

from __future__ import annotations

import io
import sqlite3
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rabbit_hole.cli import main as cli_main
from rabbit_hole.corpus import load_corpus
from rabbit_hole.indexer import (
    parse_bibtex,
    parse_markdown,
    parse_pdf_file,
    scan_folder,
)
from rabbit_hole.storage import BurrowStore

BIBTEX_SAMPLE = """
@article{smith2024,
  title = {Sparse Retrieval on {Edge} NPUs},
  author = {Smith, Jane},
  year = {2024},
  doi = {https://doi.org/10.1145/1234.5678},
  abstract = {We test sparse retrieval with {nested braces} on edge devices.},
  keywords = {retrieval, edge}
}

@inproceedings{doe2023,
  title = "A Quoted Title",
  year = 2023,
  doi = {doi:10.1000/xyz-123},
  note = {A note without an abstract field.}
}
"""

MARKDOWN_SAMPLE = """---
title: Local Notes on Retrieval
doi: 10.5555/notes.42
year: 2025
tags: [retrieval, notes]
---

# Heading

Body about bandwidth and sparse retrieval published in 2021.
"""


class TestIndexer(unittest.TestCase):
    def test_parse_bibtex_extracts_metadata_and_nested_braces(self) -> None:
        documents = parse_bibtex(BIBTEX_SAMPLE)
        self.assertEqual(len(documents), 2)

        smith = documents[0]
        self.assertEqual(smith.doc_id, "smith2024")
        self.assertEqual(smith.title, "Sparse Retrieval on Edge NPUs")
        self.assertEqual(smith.year, 2024)
        self.assertEqual(smith.doi, "10.1145/1234.5678")
        self.assertIn("nested braces", smith.abstract)
        self.assertEqual(smith.domain, "local-bibtex")
        self.assertFalse(smith.retracted)

        doe = documents[1]
        self.assertEqual(doe.title, "A Quoted Title")
        self.assertEqual(doe.year, 2023)
        self.assertEqual(doe.doi, "10.1000/xyz-123")
        self.assertIn("A note without an abstract", doe.abstract)

    def test_parse_markdown_frontmatter_and_body(self) -> None:
        document = parse_markdown(MARKDOWN_SAMPLE, source="notes/paper.md")
        self.assertEqual(document.title, "Local Notes on Retrieval")
        self.assertEqual(document.year, 2025)
        self.assertEqual(document.doi, "10.5555/notes.42")
        self.assertEqual(document.doc_id, "MD-notes-paper")
        self.assertIn("sparse retrieval", document.abstract)
        self.assertNotIn("---", document.abstract)

    def test_parse_markdown_heading_and_body_metadata_fallback(self) -> None:
        document = parse_markdown(
            "# A Body Heading\n\nSee 10.7777/fallback.9 published in 2019.",
            source="misc/untitled.md",
        )
        self.assertEqual(document.title, "A Body Heading")
        self.assertEqual(document.year, 2019)
        self.assertEqual(document.doi, "10.7777/fallback.9")

    def test_scan_folder_recursive_deterministic_and_skips_unsupported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "refs.bib").write_text(BIBTEX_SAMPLE, encoding="utf-8")
            nested = root / "nested"
            nested.mkdir()
            (nested / "note.md").write_text(MARKDOWN_SAMPLE, encoding="utf-8")
            (root / "ignored.txt").write_text("not a source", encoding="utf-8")
            hidden = root / ".hidden"
            hidden.mkdir()
            (hidden / "secret.md").write_text("# Secret", encoding="utf-8")

            first = scan_folder(root)
            second = scan_folder(root)
            ids = [doc.doc_id for doc in first]
            self.assertEqual(ids, [doc.doc_id for doc in second])
            self.assertEqual(
                set(ids),
                {"doe2023", "smith2024", "MD-nested-note"},
            )

    def test_duplicate_bibtex_keys_are_disambiguated(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "one.bib").write_text(
                "@article{duplicate, title={First}, year={2024}}", encoding="utf-8"
            )
            (root / "two.bib").write_text(
                "@article{duplicate, title={Second}, year={2024}}", encoding="utf-8"
            )
            documents = scan_folder(root)
            self.assertEqual(len(documents), 2)
            self.assertEqual(len({doc.doc_id for doc in documents}), 2)

    def test_storage_indexes_local_documents_with_doi_and_year(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "refs.bib").write_text(BIBTEX_SAMPLE, encoding="utf-8")
            (root / "note.md").write_text(MARKDOWN_SAMPLE, encoding="utf-8")
            documents = scan_folder(root)

            store = BurrowStore()
            try:
                self.assertEqual(store.index_corpus(documents), 3)
                fts_columns = {
                    row[1] for row in store.conn.execute("PRAGMA table_info(documents_fts)").fetchall()
                }
                self.assertTrue({"doi", "year", "abstract"}.issubset(fts_columns))
                hits = store.search_bm25(["retrieval"], limit=10)
                by_id = {doc.doc_id: (doc, score) for doc, score in hits}
                self.assertIn("smith2024", by_id)
                self.assertEqual(by_id["smith2024"][0].doi, "10.1145/1234.5678")
                self.assertEqual(by_id["smith2024"][0].year, 2024)
                self.assertIn("MD-note", by_id)
                fts_row = store.conn.execute(
                    "SELECT doi, year FROM documents_fts WHERE doc_id = ?", ("smith2024",)
                ).fetchone()
                self.assertEqual((fts_row["doi"], fts_row["year"]), ("10.1145/1234.5678", 2024))
            finally:
                store.close()

    def test_add_documents_keeps_existing_corpus(self) -> None:
        store = BurrowStore()
        try:
            store.index_corpus(load_corpus())
            extra = parse_bibtex(
                "@article{local2026, title={Local Append Test}, year={2026}, abstract={unique token zzlocal}}"
            )
            self.assertEqual(store.add_documents(extra), 1)
            hits = store.search_bm25(["zzlocal"], limit=5)
            self.assertEqual([doc.doc_id for doc, _ in hits], ["local2026"])
            self.assertEqual(store.index_corpus(load_corpus()), 24)
        finally:
            store.close()

    def test_load_corpus_accepts_folder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "note.md").write_text(MARKDOWN_SAMPLE, encoding="utf-8")
            documents = load_corpus(root)
            self.assertEqual(len(documents), 1)
            self.assertEqual(documents[0].title, "Local Notes on Retrieval")

    def test_load_corpus_accepts_single_bib_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "refs.bib"
            path.write_text(BIBTEX_SAMPLE, encoding="utf-8")
            documents = load_corpus(path)
            self.assertEqual([doc.doc_id for doc in documents], ["smith2024", "doe2023"])

    def test_store_index_folder_upserts_scanned_documents(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "note.md").write_text(MARKDOWN_SAMPLE, encoding="utf-8")
            store = BurrowStore()
            try:
                documents = store.index_folder(root)
                self.assertEqual(len(documents), 1)
                self.assertEqual(store.search_bm25(["retrieval"])[0][0].doi, "10.5555/notes.42")
                self.assertEqual(len(store.index_folder(root)), 1)
                count = store.conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
                self.assertEqual(count, 1)
            finally:
                store.close()

    def test_pdf_extraction_is_optional_and_parsed_when_available(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = root / "paper.pdf"
            pdf.write_bytes(b"%PDF-1.4 fake")
            with mock.patch("rabbit_hole.indexer.extract_pdf_text", return_value=None):
                self.assertEqual(scan_folder(root), [])
            with mock.patch(
                "rabbit_hole.indexer.extract_pdf_text",
                return_value="A PDF Paper Title\nPublished 2022. doi:10.9999/pdf.1",
            ):
                document = parse_pdf_file(pdf, root=root)
                self.assertIsNotNone(document)
                assert document is not None
                self.assertEqual(document.year, 2022)
                self.assertEqual(document.doi, "10.9999/pdf.1")
                self.assertEqual(document.doc_id, "PDF-paper")
                self.assertEqual(len(scan_folder(root)), 1)

    def test_old_fts_schema_is_migrated_with_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "old.db"
            conn = sqlite3.connect(db_path)
            conn.execute(
                """
                CREATE TABLE documents (
                    doc_id TEXT PRIMARY KEY, doi TEXT NOT NULL, title TEXT NOT NULL,
                    year INTEGER NOT NULL, domain TEXT NOT NULL, regime TEXT NOT NULL,
                    moderator TEXT NOT NULL, stance TEXT NOT NULL, retracted INTEGER NOT NULL,
                    abstract TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "INSERT INTO documents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                ("OLD-1", "10.1/old", "Old Abstract", 2020, "general", "local", "none", "neutral", 0, "bandwidth"),
            )
            conn.execute(
                "CREATE VIRTUAL TABLE documents_fts USING fts5(doc_id UNINDEXED, title, domain, regime, moderator, abstract)"
            )
            conn.execute(
                "INSERT INTO documents_fts VALUES (?, ?, ?, ?, ?, ?)",
                ("OLD-1", "Old Abstract", "general", "local", "none", "bandwidth"),
            )
            conn.commit()
            conn.close()

            store = BurrowStore(db_path)
            try:
                columns = {
                    row[1] for row in store.conn.execute("PRAGMA table_info(documents_fts)").fetchall()
                }
                self.assertIn("doi", columns)
                self.assertIn("year", columns)
                row = store.conn.execute(
                    "SELECT doi, year FROM documents_fts WHERE doc_id = ?", ("OLD-1",)
                ).fetchone()
                self.assertEqual((row["doi"], row["year"]), ("10.1/old", 2020))
                self.assertEqual(len(store.search_bm25(["bandwidth"])), 1)
            finally:
                store.close()

    def test_cli_index_command_and_persistent_database(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "note.md").write_text(MARKDOWN_SAMPLE, encoding="utf-8")
            db_path = root / "corpus.db"

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main(["index", str(root), "--db", str(db_path)])
            self.assertEqual(rc, 0)
            self.assertIn("Indexed 1 document", buf.getvalue())
            self.assertTrue(db_path.exists())

            verify = BurrowStore(db_path)
            try:
                rows = verify.conn.execute("SELECT doc_id, doi, year FROM documents").fetchall()
                self.assertEqual([(row[0], row[1], row[2]) for row in rows], [("MD-note", "10.5555/notes.42", 2025)])
            finally:
                verify.close()

    def test_cli_accepts_folder_as_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "note.md").write_text(MARKDOWN_SAMPLE, encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main(["--config", str(root), "--no-color", "doctor"])
            self.assertEqual(rc, 0)
            self.assertIn("1 abstracts indexed", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
