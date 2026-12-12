"""Bundled 24-abstract interdisciplinary benchmark corpus and local loader."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class CorpusDocument:
    """Single abstract record in the local evidence corpus."""

    doc_id: str
    doi: str
    title: str
    year: int
    domain: str
    regime: str
    moderator: str
    stance: str
    retracted: bool
    abstract: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "doc_id": self.doc_id,
            "doi": self.doi,
            "title": self.title,
            "year": self.year,
            "domain": self.domain,
            "regime": self.regime,
            "moderator": self.moderator,
            "stance": self.stance,
            "retracted": self.retracted,
            "abstract": self.abstract,
        }


BENCHMARK_CORPUS: list[CorpusDocument] = [
    CorpusDocument(
        doc_id="DOC-01",
        doi="10.1145/3610001.3610011",
        title="Sparse Verification Improves Factual Precision on Edge NPUs Under 8GB",
        year=2024,
        domain="systems-ml",
        regime="edge-npu-8gb",
        moderator="memory-bandwidth",
        stance="supporting",
        retracted=False,
        abstract=(
            "We evaluate neurosymbolic verification on quantized 4-bit models running on edge NPUs "
            "with 8GB unified memory. Across 1,400 multi-hop queries, symbolic span binding reduced "
            "unsupported citations by 41.2% while adding only 18ms median latency because index "
            "lookups stay L2-resident when memory bandwidth exceeds 68 GB/s."
        ),
    ),
    CorpusDocument(
        doc_id="DOC-02",
        doi="10.1145/3610001.3610012",
        title="Cache Thrashing Reverses Retrieval Gains on Legacy Dual-Core Laptops",
        year=2023,
        domain="systems-ml",
        regime="legacy-cpu-4gb",
        moderator="memory-bandwidth",
        stance="contrasting",
        retracted=False,
        abstract=(
            "On 4GB dual-core laptops with 21 GB/s DDR3 bandwidth, dense reranking plus symbolic "
            "graph traversal increased tail latency by 3.4x and dropped throughput below baseline. "
            "Memory bandwidth bottlenecks, rather than model parameter count, explained 78% of "
            "the observed variance in end-to-end query time."
        ),
    ),
    CorpusDocument(
        doc_id="DOC-03",
        doi="10.1109/TPAMI.2024.100421",
        title="Datacenter H100 Clusters Mask Retrieval Overhead via Batched Prefetch",
        year=2024,
        domain="systems-ml",
        regime="datacenter-h100",
        moderator="memory-bandwidth",
        stance="conditional",
        retracted=False,
        abstract=(
            "In datacenter H100 deployments with HBM3 bandwidth above 3 TB/s, active retrieval "
            "hops overlap asynchronously with KV-cache prefetching. Reported accuracy gains of "
            "19.4% hold only when batch sizes stay below 32; larger batches saturate PCIe lanes."
        ),
    ),
    CorpusDocument(
        doc_id="DOC-04",
        doi="10.1038/s41591-024-02911-4",
        title="Subgroup Stratification Resolves Sepsis Alert Precision Discrepancies",
        year=2024,
        domain="clinical-ai",
        regime="icu-adult-cohort",
        moderator="cohort-acuity",
        stance="supporting",
        retracted=False,
        abstract=(
            "Multi-center ICU trials showed contradictory false-alarm rates for retrieval-augmented "
            "sepsis alerts until stratified by cohort acuity. In high-acuity surgical ICUs, "
            "condition-bound evidence graphs raised positive predictive value from 0.54 to 0.79."
        ),
    ),
    CorpusDocument(
        doc_id="DOC-05",
        doi="10.1038/s41591-023-02408-9",
        title="Low-Acuity Ward Cohorts Exhibit Over-Alerting Without Temporal Exclusion",
        year=2023,
        domain="clinical-ai",
        regime="ward-low-acuity",
        moderator="cohort-acuity",
        stance="contrasting",
        retracted=False,
        abstract=(
            "When deployed in general medical wards with low baseline sepsis prevalence, unpruned "
            "literature retrieval triggered 2.6x more false positives than rule-based baselines. "
            "Cohort acuity and baseline prevalence act as the primary moderating variables."
        ),
    ),
    CorpusDocument(
        doc_id="DOC-06",
        doi="10.1016/j.jbi.2024.104590",
        title="RETRACTED: Universal 99% Accuracy Claimed for Unbounded Graph RAG",
        year=2024,
        domain="clinical-ai",
        regime="unstratified-mixed",
        moderator="none-reported",
        stance="supporting",
        retracted=True,
        abstract=(
            "RETRACTED NOTICE: This article was retracted due to data leakage between training "
            "splits and test abstracts. Original claims of 99.1% universal precision without "
            "regime stratification could not be reproduced by independent auditors."
        ),
    ),
    CorpusDocument(
        doc_id="DOC-07",
        doi="10.18653/v1/2024.acl-long.412",
        title="Reciprocal Rank Fusion Outperforms Single-Index BM25 on Cross-Domain Queries",
        year=2024,
        domain="information-retrieval",
        regime="multi-domain-corpus",
        moderator="vocabulary-drift",
        stance="supporting",
        retracted=False,
        abstract=(
            "Combining lexical BM25 rankings with symbolic concept-overlap scores via Reciprocal "
            "Rank Fusion (k=60) improved recall@10 by 14.8% on interdisciplinary queries where "
            "terminology drifts between clinical and hardware engineering papers."
        ),
    ),
    CorpusDocument(
        doc_id="DOC-08",
        doi="10.18653/v1/2023.emnlp-main.188",
        title="Near-Duplicate Abstract Clusters Inflate Apparent Confidence in Greedy Search",
        year=2023,
        domain="information-retrieval",
        regime="multi-domain-corpus",
        moderator="corpus-redundancy",
        stance="contrasting",
        retracted=False,
        abstract=(
            "Greedy breadth-first expansion repeatedly retrieves syndicated preprints and workshop "
            "summaries of the same study. Without a novelty penalty for near-duplicate clusters, "
            "agents mistake redundant citations for independent replication."
        ),
    ),
    CorpusDocument(
        doc_id="DOC-09",
        doi="10.1145/3580305.3599321",
        title="Duplicate Preprint Echoes in Systems ML Benchmarks (Replication Note)",
        year=2024,
        domain="information-retrieval",
        regime="multi-domain-corpus",
        moderator="corpus-redundancy",
        stance="contrasting",
        retracted=False,
        abstract=(
            "A replication audit of 12 retrieval benchmarks confirmed that near-duplicate workshop "
            "papers inflate apparent support by 31% unless penalized by cluster overlap. "
            "Marginal information gain drops below 0.05 after the second redundant branch."
        ),
    ),
    CorpusDocument(
        doc_id="DOC-10",
        doi="10.1145/3580305.3599399",
        title="Redundant Workshop Summaries Yield Zero Marginal Evidence Gain",
        year=2024,
        domain="information-retrieval",
        regime="multi-domain-corpus",
        moderator="corpus-redundancy",
        stance="contrasting",
        retracted=False,
        abstract=(
            "Extending search depth past three hops on redundant workshop corpora produces zero "
            "new moderating variables while consuming 62% of the query budget. Stopping on "
            "marginal-gain saturation preserves precision and cuts token spend."
        ),
    ),
    CorpusDocument(
        doc_id="DOC-11",
        doi="10.1093/bioinformatics/btae104",
        title="Character-Span Anchoring Prevents Quote Drift in Biomedical Synthesis",
        year=2024,
        domain="bioinformatics",
        regime="full-text-abstracts",
        moderator="span-granularity",
        stance="supporting",
        retracted=False,
        abstract=(
            "Binding every synthesized claim to exact start and end character offsets reduced "
            "paraphrase distortion from 27% to 3.1% across 500 systematic review tables. "
            "Reviewers verified span-anchored quotes 4.2x faster than unindexed summaries."
        ),
    ),
    CorpusDocument(
        doc_id="DOC-12",
        doi="10.1093/bioinformatics/btae219",
        title="Outdated Pre-2018 Assays Confound Modern Proteomics Meta-Analyses",
        year=2024,
        domain="bioinformatics",
        regime="legacy-assay-pre2018",
        moderator="date-cutoff",
        stance="contrasting",
        retracted=False,
        abstract=(
            "Including pre-2018 mass-spectrometry abstracts without explicit date-exclusion rules "
            "introduced systematic calibration bias. Enforcing a 2020-2026 inclusion window "
            "eliminated the spurious contradiction between two benchmark cohorts."
        ),
    ),
    CorpusDocument(
        doc_id="DOC-13",
        doi="10.1609/aaai.v38i10.28911",
        title="Expected Information Gain Stopping Beats Fixed-Depth Search in DAG QA",
        year=2024,
        domain="neurosymbolic-ai",
        regime="budgeted-dag-search",
        moderator="stopping-criterion",
        stance="supporting",
        retracted=False,
        abstract=(
            "Scoring frontier subquestions by Expected Information Gain over unresolved gaps "
            "halted fruitless branches 2.8 hops earlier than fixed-depth baselines while retaining "
            "96.5% of ground-truth moderating factors."
        ),
    ),
    CorpusDocument(
        doc_id="DOC-14",
        doi="10.1609/aaai.v38i12.29104",
        title="Prerequisite DAG Decomposition Uncovers Hidden Confounders in Conflicting Trials",
        year=2024,
        domain="neurosymbolic-ai",
        regime="budgeted-dag-search",
        moderator="dag-decomposition",
        stance="supporting",
        retracted=False,
        abstract=(
            "Decomposing broad questions into prerequisite subquestions forces explicit checks for "
            "hardware regime, cohort acuity, and date cutoffs before aggregating outcomes. "
            "Flat single-shot retrieval missed 64% of moderating variables."
        ),
    ),
    CorpusDocument(
        doc_id="DOC-15",
        doi="10.1145/3637528.3671801",
        title="Thermal Throttling Degrades Sustained Edge Inference After 90 Seconds",
        year=2024,
        domain="systems-ml",
        regime="edge-mobile-fanless",
        moderator="thermal-envelope",
        stance="contrasting",
        retracted=False,
        abstract=(
            "In fanless mobile enclosures, sustained retrieval-and-rerank loops trigger thermal "
            "throttling after 90 seconds, cutting NPU clock speeds by 44%. Short-burst budgeted "
            "queries avoid the thermal cliff."
        ),
    ),
    CorpusDocument(
        doc_id="DOC-16",
        doi="10.1145/3637528.3671915",
        title="Quantized INT4 Index Lookup Preserves Recall Under 68 GB/s Bandwidth",
        year=2024,
        domain="systems-ml",
        regime="edge-npu-8gb",
        moderator="memory-bandwidth",
        stance="supporting",
        retracted=False,
        abstract=(
            "Using INT4 compressed posting lists alongside SQLite FTS5 kept memory traffic under "
            "12 MB per hop, enabling sub-25ms retrieval on 8GB edge devices without cache eviction."
        ),
    ),
    CorpusDocument(
        doc_id="DOC-17",
        doi="10.1001/jamanetworkopen.2024.11209",
        title="Pediatric Cohort Validation Reveals Age-Dependent Calibration Shift",
        year=2024,
        domain="clinical-ai",
        regime="pediatric-cohort",
        moderator="cohort-acuity",
        stance="conditional",
        retracted=False,
        abstract=(
            "Models calibrated on adult ICU literature under-predicted deterioration in pediatric "
            "cohorts by 18%. Conditioning evidence clusters on age and cohort acuity restored "
            "calibration slope to 0.97."
        ),
    ),
    CorpusDocument(
        doc_id="DOC-18",
        doi="10.1001/jamanetworkopen.2023.44812",
        title="RETRACTED: Zero-Shot Literature Triage Without Human Audit",
        year=2023,
        domain="clinical-ai",
        regime="unstratified-mixed",
        moderator="none-reported",
        stance="supporting",
        retracted=True,
        abstract=(
            "RETRACTED NOTICE: Withdrawn by authors after discovering fabricated DOI references "
            "in 14% of automated triage outputs. Retraction flags must block downstream synthesis."
        ),
    ),
    CorpusDocument(
        doc_id="DOC-19",
        doi="10.1162/tacl_a_00651",
        title="Hyperedge Claim Binding Separates Incompatible Experimental Regimes",
        year=2024,
        domain="neurosymbolic-ai",
        regime="multi-regime-synthesis",
        moderator="regime-conditioning",
        stance="supporting",
        retracted=False,
        abstract=(
            "Representing findings as condition-bound hyperedges prevents false consensus by "
            "keeping edge-hardware results separate from datacenter H100 benchmarks and "
            "highlighting the exact moderating variable that explains the split."
        ),
    ),
    CorpusDocument(
        doc_id="DOC-20",
        doi="10.1162/tacl_a_00678",
        title="Unconditioned Majority Voting Fails When Studies Split Across Hardware Regimes",
        year=2024,
        domain="neurosymbolic-ai",
        regime="multi-regime-synthesis",
        moderator="regime-conditioning",
        stance="contrasting",
        retracted=False,
        abstract=(
            "Simple vote counting across 20 papers produced a 50-50 tie because half tested on "
            "8GB edge NPUs and half on 4GB legacy CPUs. Regime-conditioned clustering resolved "
            "the tie into two coherent, reproducible rules."
        ),
    ),
    CorpusDocument(
        doc_id="DOC-21",
        doi="10.1145/3626772.3657701",
        title="SQLite FTS5 BM25 Provides Deterministic Sub-Millisecond Local Retrieval",
        year=2024,
        domain="information-retrieval",
        regime="local-sqlite-fts5",
        moderator="determinism",
        stance="supporting",
        retracted=False,
        abstract=(
            "SQLite FTS5 with BM25 weighting delivers deterministic, zero-dependency local search "
            "across tens of thousands of abstracts in under 2 milliseconds per query."
        ),
    ),
    CorpusDocument(
        doc_id="DOC-22",
        doi="10.1145/3626772.3657819",
        title="Exclusion Logs Prevent Silent Scope Creep in Rapid Evidence Reviews",
        year=2024,
        domain="information-retrieval",
        regime="systematic-review",
        moderator="inclusion-criteria",
        stance="supporting",
        retracted=False,
        abstract=(
            "Recording unsearched exclusions alongside verified quotes lets downstream reviewers "
            "audit exactly which date ranges, domains, and retracted records were filtered out."
        ),
    ),
    CorpusDocument(
        doc_id="DOC-23",
        doi="10.1109/MICRO.2023.00045",
        title="L2 Residency Thresholds Govern Sparse Index Speedup on Arm NPUs",
        year=2023,
        domain="systems-ml",
        regime="edge-npu-8gb",
        moderator="memory-bandwidth",
        stance="supporting",
        retracted=False,
        abstract=(
            "Profiling Arm Ethos NPUs showed a sharp phase transition at 64 GB/s effective memory "
            "bandwidth: above the threshold, sparse symbolic indexing is 2.1x faster than dense."
        ),
    ),
    CorpusDocument(
        doc_id="DOC-24",
        doi="10.1016/j.artint.2024.104112",
        title="Neurosymbolic Budget Guards Curb Runaway Multi-Hop Tool Loops",
        year=2024,
        domain="neurosymbolic-ai",
        regime="budgeted-dag-search",
        moderator="stopping-criterion",
        stance="supporting",
        retracted=False,
        abstract=(
            "Enforcing hard hop and query budgets paired with Expected Information Gain pruning "
            "eliminated infinite retrieval loops in 100% of adversarial multi-hop test cases."
        ),
    ),
]


def load_corpus(corpus_path: Path | None = None) -> list[CorpusDocument]:
    """Load the bundled 24-abstract benchmark corpus, a JSON file, or a local folder."""
    if corpus_path is None:
        return list(BENCHMARK_CORPUS)

    corpus_path = Path(corpus_path)
    if corpus_path.is_dir():
        from .indexer import scan_folder

        docs = scan_folder(corpus_path)
        if not docs:
            raise ValueError(f"No .bib, .md, or .pdf documents found in folder: {corpus_path}")
        return docs

    suffix = corpus_path.suffix.lower()
    if suffix == ".bib":
        from .indexer import parse_bibtex_file

        docs = parse_bibtex_file(corpus_path)
        if not docs:
            raise ValueError(f"No BibTeX entries found in: {corpus_path}")
        return docs
    if suffix in {".md", ".markdown"}:
        from .indexer import parse_markdown_file

        return [parse_markdown_file(corpus_path)]
    if suffix == ".pdf":
        from .indexer import parse_pdf_file

        document = parse_pdf_file(corpus_path)
        if document is None:
            raise ValueError(f"No PDF extractor available for: {corpus_path}")
        return [document]

    raw = json.loads(corpus_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("Custom corpus JSON must be a list of document objects.")
    docs: list[CorpusDocument] = []
    for idx, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ValueError(f"Corpus entry at index {idx} must be a JSON object.")
        docs.append(
            CorpusDocument(
                doc_id=str(item.get("doc_id", f"USER-{idx + 1:02d}")),
                doi=str(item.get("doi", "10.0000/local")),
                title=str(item.get("title", "Untitled")),
                year=int(item.get("year", 2024)),
                domain=str(item.get("domain", "general")),
                regime=str(item.get("regime", "unspecified")),
                moderator=str(item.get("moderator", "unspecified")),
                stance=str(item.get("stance", "neutral")),
                retracted=bool(item.get("retracted", False)),
                abstract=str(item.get("abstract", "")),
            )
        )
    return docs
