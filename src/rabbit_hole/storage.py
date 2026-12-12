"""SQLite WAL event log, FTS5 corpus index, and canonical JSON-LD export."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .corpus import CorpusDocument
from .models import BurrowState
from .policy import sha256_json

JSONLD_CONTEXT: dict[str, Any] = {
    "@vocab": "https://schema.org/",
    "rh": "https://rabbit-hole.dev/ns/",
    "prov": "http://www.w3.org/ns/prov#",
    "run_id": "prov:Activity",
    "question": "rh:researchQuestion",
    "subquestions": "rh:burrowMap",
    "clusters": "rh:evidenceClusters",
    "decisions": "rh:frontierDecisions",
    "moderating_variables": "rh:moderatingVariables",
    "unsearched_exclusions": "rh:unsearchedExclusions",
    "doi": "identifier",
    "quote": "citation",
}


class BurrowStore:
    """SQLite WAL-backed provenance log and FTS5 BM25 search index."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self.db_path = str(db_path)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self._fts5_available = True
        self._init_schema()

    def _init_schema(self) -> None:
        cur = self.conn.cursor()
        if self.db_path != ":memory:":
            cur.execute("PRAGMA journal_mode=WAL;")
        cur.execute("PRAGMA synchronous=NORMAL;")
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS documents (
                doc_id TEXT PRIMARY KEY,
                doi TEXT NOT NULL,
                title TEXT NOT NULL,
                year INTEGER NOT NULL,
                domain TEXT NOT NULL,
                regime TEXT NOT NULL,
                moderator TEXT NOT NULL,
                stance TEXT NOT NULL,
                retracted INTEGER NOT NULL,
                abstract TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL,
                ts_utc TEXT NOT NULL,
                event_type TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                payload_sha256 TEXT NOT NULL
            )
            """
        )
        try:
            self._create_fts_table(cur)
            columns = {row[1] for row in cur.execute("PRAGMA table_info(documents_fts)").fetchall()}
            if "doi" not in columns or "year" not in columns:
                cur.execute("DROP TABLE documents_fts")
                self._create_fts_table(cur)
                rows = cur.execute(
                    """
                    SELECT doc_id, doi, title, domain, regime, moderator, abstract, year
                    FROM documents
                    """
                ).fetchall()
                for row in rows:
                    cur.execute(
                        """
                        INSERT INTO documents_fts (doc_id, doi, title, domain, regime, moderator, abstract, year)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        tuple(row),
                    )
        except sqlite3.OperationalError:
            self._fts5_available = False
        self.conn.commit()

    @staticmethod
    def _create_fts_table(cur: sqlite3.Cursor) -> None:
        cur.execute(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts USING fts5(
                doc_id UNINDEXED,
                doi,
                title,
                domain,
                regime,
                moderator,
                abstract,
                year
            )
            """
        )

    def close(self) -> None:
        self.conn.close()

    def index_corpus(self, docs: list[CorpusDocument], *, replace: bool = True) -> int:
        """Index documents into both relational table and FTS5 virtual table."""
        cur = self.conn.cursor()
        if replace:
            cur.execute("DELETE FROM documents")
            if self._fts5_available:
                cur.execute("DELETE FROM documents_fts")
        for doc in docs:
            if not replace:
                cur.execute("DELETE FROM documents WHERE doc_id = ?", (doc.doc_id,))
                if self._fts5_available:
                    cur.execute("DELETE FROM documents_fts WHERE doc_id = ?", (doc.doc_id,))
            cur.execute(
                """
                INSERT INTO documents (
                    doc_id, doi, title, year, domain, regime, moderator, stance, retracted, abstract
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    doc.doc_id,
                    doc.doi,
                    doc.title,
                    doc.year,
                    doc.domain,
                    doc.regime,
                    doc.moderator,
                    doc.stance,
                    int(doc.retracted),
                    doc.abstract,
                ),
            )
            if self._fts5_available:
                cur.execute(
                    """
                    INSERT INTO documents_fts (doc_id, doi, title, domain, regime, moderator, abstract, year)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        doc.doc_id,
                        doc.doi,
                        doc.title,
                        doc.domain,
                        doc.regime,
                        doc.moderator,
                        doc.abstract,
                        doc.year,
                    ),
                )
        self.conn.commit()
        return len(docs)

    def add_documents(self, docs: list[CorpusDocument]) -> int:
        """Append or upsert documents without clearing the existing corpus index."""
        return self.index_corpus(docs, replace=False)

    def index_folder(
        self,
        folder: str | Path,
        *,
        recursive: bool = True,
        include_pdf: bool = True,
        replace: bool = False,
    ) -> list[CorpusDocument]:
        """Scan a local folder and upsert its BibTeX, Markdown, and PDF records."""
        from .indexer import scan_folder

        documents = scan_folder(folder, recursive=recursive, include_pdf=include_pdf)
        self.index_corpus(documents, replace=replace)
        return documents

    def reset_corpus(self) -> None:
        """Remove all indexed documents from the relational and FTS5 tables."""
        cur = self.conn.cursor()
        cur.execute("DELETE FROM documents")
        if self._fts5_available:
            cur.execute("DELETE FROM documents_fts")
        self.conn.commit()

    def search_bm25(
        self,
        terms: list[str],
        *,
        date_min: int = 1900,
        date_max: int = 2100,
        excluded_domains: list[str] | None = None,
        limit: int = 10,
    ) -> list[tuple[CorpusDocument, float]]:
        """Run deterministic FTS5 BM25 search with date and domain filters."""
        cleaned = ["".join(ch for ch in t.lower() if ch.isalnum() or ch == "-") for t in terms]
        cleaned = [t for t in cleaned if len(t) >= 2]
        if not cleaned:
            return []

        excluded = set(excluded_domains or [])
        cur = self.conn.cursor()

        if self._fts5_available:
            # Quote each token for FTS5 OR matching to prevent syntax errors on hyphens.
            fts_query = " OR ".join(f'"{tok}"' for tok in cleaned)
            rows = cur.execute(
                """
                SELECT d.*, bm25(documents_fts) AS rank_score
                FROM documents_fts
                JOIN documents d ON d.doc_id = documents_fts.doc_id
                WHERE documents_fts MATCH ?
                  AND d.year BETWEEN ? AND ?
                ORDER BY rank_score ASC, d.doc_id ASC
                LIMIT ?
                """,
                (fts_query, date_min, date_max, limit * 2),
            ).fetchall()
            results: list[tuple[CorpusDocument, float]] = []
            for row in rows:
                if row["domain"] in excluded:
                    continue
                doc = self._row_to_doc(row)
                # SQLite bm25() is negative (more negative = better match); convert to positive score.
                score = round(max(0.001, -float(row["rank_score"])), 6)
                results.append((doc, score))
            return results[:limit]

        # Deterministic fallback if SQLite was compiled without FTS5.
        rows = cur.execute(
            "SELECT * FROM documents WHERE year BETWEEN ? AND ? ORDER BY doc_id ASC",
            (date_min, date_max),
        ).fetchall()
        scored: list[tuple[CorpusDocument, float]] = []
        for row in rows:
            if row["domain"] in excluded:
                continue
            doc = self._row_to_doc(row)
            haystack = f"{doc.title} {doc.domain} {doc.regime} {doc.moderator} {doc.abstract}".lower()
            hits = sum(haystack.count(tok) for tok in cleaned)
            if hits > 0:
                scored.append((doc, float(hits)))
        scored.sort(key=lambda item: (-item[1], item[0].doc_id))
        return scored[:limit]

    def log_event(self, run_id: str, event_type: str, payload: dict[str, Any]) -> str:
        """Append a SHA-256-sealed event to the SQLite WAL event log."""
        digest = sha256_json(payload)
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        cur = self.conn.cursor()
        cur.execute(
            """
            INSERT INTO events (run_id, ts_utc, event_type, payload_json, payload_sha256)
            VALUES (?, ?, ?, ?, ?)
            """,
            (run_id, ts, event_type, json.dumps(payload, sort_keys=True), digest),
        )
        self.conn.commit()
        return digest

    def fetch_events(self, run_id: str) -> list[dict[str, Any]]:
        """Retrieve ordered audit events for a run."""
        cur = self.conn.cursor()
        rows = cur.execute(
            "SELECT event_id, run_id, ts_utc, event_type, payload_json, payload_sha256 FROM events WHERE run_id = ? ORDER BY event_id ASC",
            (run_id,),
        ).fetchall()
        return [
            {
                "event_id": row["event_id"],
                "run_id": row["run_id"],
                "ts_utc": row["ts_utc"],
                "event_type": row["event_type"],
                "payload": json.loads(row["payload_json"]),
                "payload_sha256": row["payload_sha256"],
            }
            for row in rows
        ]

    @staticmethod
    def _row_to_doc(row: sqlite3.Row) -> CorpusDocument:
        return CorpusDocument(
            doc_id=row["doc_id"],
            doi=row["doi"],
            title=row["title"],
            year=int(row["year"]),
            domain=row["domain"],
            regime=row["regime"],
            moderator=row["moderator"],
            stance=row["stance"],
            retracted=bool(row["retracted"]),
            abstract=row["abstract"],
        )


def export_jsonld(state: BurrowState) -> dict[str, Any]:
    """Export canonical JSON-LD with @context and provenance digest."""
    body = state.to_dict()
    digest = sha256_json(body)
    return {
        "@context": JSONLD_CONTEXT,
        "@type": "rh:BurrowInvestigation",
        "@id": f"urn:rabbit-hole:run:{state.run_id}",
        "rh:provenanceSha256": digest,
        **body,
    }
