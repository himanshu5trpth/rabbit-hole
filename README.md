<p align="center">
  <img src="assets/logo.png" alt="Rabbit Hole logo" width="220" />
</p>

<h1 align="center">Rabbit Hole</h1>

<p align="center"><em>Go deeper, not just further.</em></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT License" /></a>
  <a href="https://github.com/himanshu5trpth/rabbit-hole/releases"><img src="https://img.shields.io/badge/release-v0.1.0-purple.svg" alt="Release v0.1.0" /></a>
  <a href="#platform-packages"><img src="https://img.shields.io/badge/platforms-Claude%20%7C%20Antigravity%20%7C%20Codex%20%7C%20CLI-38e2d0.svg" alt="Supported Platforms" /></a>
  <a href=".github/workflows/ci.yml"><img src="https://img.shields.io/badge/CI-unittest%20%2B%20smoke-248a5b.svg" alt="CI Status" /></a>
</p>

Rabbit Hole (`rabbit` / `/rabbit`) is a neurosymbolic active-retrieval and evidence-synthesis engine for Python 3.11+ with zero mandatory third-party dependencies. Instead of running flat, unbudgeted keyword searches that drown in duplicate preprints, Rabbit Hole decomposes a research question into a prerequisite `Subquestion` DAG, searches with SQLite FTS5 BM25 and Reciprocal Rank Fusion (RRF), anchors every claim to exact character-span quotes, isolates retracted papers, and stops automatically when Expected Information Gain saturates.

## Why it matters and who benefits

Most literature-search agents confuse volume with progress. They pull dozens of near-duplicate workshop abstracts, average incompatible hardware or clinical cohorts into a false consensus, and silently drop citations to retracted work.

- **Researchers and clinicians** get condition-bound `EvidenceCluster` hyperedges that separate conflicting regimes (such as edge NPUs vs. legacy CPUs, or high-acuity ICUs vs. general wards) and surface the exact moderating variable explaining the split.
- **Developers and AI engineers** get deterministic, seeded retrieval over a zero-dependency SQLite WAL + FTS5 engine, a stdio MCP 2026 JSON-RPC 2.0 server, and SHA-256-bound `ActionIntent` file guards.
- **Students and systematic reviewers** get verifiable `[start:end]` character-span quotes, explicit exclusion logs (`date < cutoff`, `retracted`), and a dark-mode interactive HTML **Burrow Frontier & Receipt Dossier**.

## How it works

<p align="center">
  <img src="assets/overview.png" alt="Rabbit Hole Quick Overview" width="880" />
</p>

1. **Burrow Map (`ask`)**: Breaks a research question into a prerequisite `Subquestion` DAG with explicit date/domain rules and strict hop/query budgets.
2. **Evidence Trail (`expand`, `trace`)**: Runs SQLite FTS5 BM25 + symbolic concept-graph ranking fused via RRF (`k=60`), flags retracted DOIs, and binds exact character-span quotes into conditioned `EvidenceCluster` hyperedges.
3. **Dead End Detector (`prune`)**: Scores frontier nodes by `EIG = (importance * gap_coverage * novelty) / cost`, penalizes near-duplicate branches, and halts on marginal-gain saturation or budget limits.
4. **Rabbit Receipts (`export`)**: Outputs verified quotes, conflicting clusters, unsearched exclusions, and next highest-gain questions.

## See it run

<p align="center">
  <img src="assets/demo.gif" alt="Rabbit Hole CLI and Dossier walkthrough" width="880" />
</p>

Full captured terminal output: [assets/demo-transcript.txt](assets/demo-transcript.txt).

## Platform packages

| Host / Runtime | Entry Point | Discovery / Manifest |
| --- | --- | --- |
| **Claude** | `/rabbit` | `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `skills/rabbit/SKILL.md` |
| **Antigravity** | `/rabbit` | `plugin.json`, `.agents/plugins/marketplace.json`, `skills/rabbit/SKILL.md` |
| **ChatGPT / Codex** | `rabbit` / MCP | `plugin.json`, `skills/rabbit-hole/SKILL.md`, `src/rabbit_hole/mcp_server.py` |
| **CLI / Direct ZIP** | `rabbit` / `rabbit.cmd` | `rabbit-hole/SKILL.md`, `pyproject.toml`, `src/rabbit_cli.py` |

## Install

### Claude
```bash
claude plugin marketplace add https://github.com/himanshu5trpth/rabbit-hole.git
claude plugin install rabbit-hole
```

### Antigravity
```bash
git clone https://github.com/himanshu5trpth/rabbit-hole.git ~/.gemini/antigravity/plugins/rabbit-hole
```
Or point Antigravity's plugin loader at the repository's `.agents/plugins/marketplace.json`.

### ChatGPT / Codex
```bash
git clone https://github.com/himanshu5trpth/rabbit-hole.git
cd rabbit-hole
python3 -m pip install -e .
rabbit install-host codex
```

### Local pip or Direct ZIP
```bash
git clone https://github.com/himanshu5trpth/rabbit-hole.git
cd rabbit-hole
pip install -e .
```
Or download the ZIP archive from GitHub and run `./rabbit --help` (Linux/macOS) or `rabbit.cmd --help` (Windows).

## Quick start

```bash
# Check SQLite FTS5, corpus integrity, and safety policy
rabbit --no-color doctor

# Run the 24-abstract benchmark and render the dark-mode HTML Dossier
rabbit demo --format html --output dossier.html

# Trace a custom question and verify exact character spans
rabbit trace "Does sparse retrieval improve precision across edge and GPU regimes?"
rabbit verify

# Scan local BibTeX, Markdown notes, and optional PDFs into an FTS5 index
rabbit index ./notes --db burrow.db
```

## Local folder indexing

`rabbit index <folder>` scans recursively for `.bib`, `.md`, and `.pdf` files and writes them into the SQLite FTS5 corpus index. BibTeX entries are parsed into one document per entry with title, DOI, year, and abstract metadata. Markdown notes use YAML frontmatter plus body text, and metadata is recovered from DOI and year patterns when frontmatter is absent. PDF text extraction is optional: it uses `pypdf`/`PyPDF2` when installed, otherwise the `pdftotext` binary, and skips PDFs when neither is available. No third-party dependency is required.

Use `--include-benchmark` to keep the bundled 24 abstracts alongside local documents, `--no-pdf` to skip PDFs, and `--no-recursive` for top-level scans only. A folder can also be passed directly as `--config PATH` to run retrieval over local notes.

## Detailed workflow

<p align="center">
  <img src="assets/architecture.png" alt="Rabbit Hole Full Component Architecture" width="940" />
</p>

1. **Input & Policy Gate**: Every CLI command or MCP tool call enters in read-only mode. File writes require an explicit `--output` path contained within the workspace root and a SHA-256-verified `ActionIntent`.
2. **Burrow Map & Dual Ranker**: `ask` builds an acyclic prerequisite DAG (`Q1` -> `Q2`/`Q5` -> `Q3`/`Q4`). Each hop queries SQLite FTS5 BM25 and the symbolic concept graph, fusing both lists with Reciprocal Rank Fusion (`k=60`).
3. **Span Anchoring & Retraction Guard**: Candidate abstracts yield exact `[start:end]` character spans verified against the source text. Retracted DOIs are isolated from supporting confidence and recorded under `unsearched_exclusions`.
4. **Dead End Detector & Outputs**: `prune` computes Expected Information Gain with a near-duplicate Jaccard penalty. When marginal gain saturates or budgets cap out, `export` emits Terminal Text, JSON, canonical JSON-LD (`@context` + `rh:provenanceSha256`), Markdown, or the interactive HTML Dossier.

## Commands and options

Global options: `--help`, `--version`, `--config PATH`, `--output PATH`, `--format {text,json,jsonld,markdown,html}`, `--verbose`, `--quiet`, `--dry-run`, `--no-color`.

| Subcommand | Purpose |
| --- | --- |
| `doctor` | Verify SQLite FTS5, 24-abstract corpus, and safety policy |
| `demo` | Run the 24-abstract benchmark investigation |
| `inspect [DOC_ID]` | List corpus abstracts or inspect a single document |
| `index <folder>` | Scan local `.bib`, `.md`, and optional `.pdf` files into FTS5 |
| `ask "<question>"` | Build a Burrow Map prerequisite DAG |
| `expand "<question>" --qid Q1` | Expand a single subquestion node |
| `trace "<question>"` | Run budgeted RRF retrieval and bind EvidenceClusters |
| `prune "<question>"` | Rank frontier nodes by Expected Information Gain |
| `verify` | Verify character-span offsets, DAG acyclicity, and retraction isolation |
| `export` | Export Rabbit Receipts (defaults to `jsonld`) |
| `mcp` | Start stdio MCP 2026 JSON-RPC 2.0 server |
| `install-host {claude,antigravity,codex}` | Print host MCP/plugin configuration snippet |

## Testing

```bash
python -m unittest discover -s tests -v
```

## License

MIT License. Copyright (c) 2026 Himanshu Tripathi. See [LICENSE](LICENSE).
