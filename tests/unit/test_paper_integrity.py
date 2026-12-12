"""Paper-as-Code & IEEE compliance tests checking macros, abstract constraints, and LaTeX references (F18.4, F20)."""
from __future__ import annotations

import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAIN_TEX = ROOT / "manuscript" / "main.tex"
BIB_TEX = ROOT / "manuscript" / "references.bib"
NUMBERS_TEX = ROOT / "manuscript" / "generated" / "numbers.tex"
CLAIMS_CSV = ROOT / "docs" / "claims_ledger.csv"


def test_required_governance_and_repro_files_exist():
    for rel in (
        "docs/source_audit.csv",
        "docs/licences.md",
        "docs/claims_ledger.csv",
        "CITATION.cff",
        ".github/workflows/repro.yml",
        "data/benchmark/real_almanac_discrepancies.json",
        "data/benchmark/annotator_protocol_v1.md",
        "data/eop/dut1_window.json",
        "scripts/build_paper_numbers.py",
        "scripts/run_ast_mutation.py",
    ):
        assert (ROOT / rel).exists(), f"Missing required artifact: {rel}"


def test_claims_ledger_references_valid_macros():
    rows = list(csv.DictReader(CLAIMS_CSV.open(encoding="utf-8")))
    assert len(rows) >= 10
    if NUMBERS_TEX.exists():
        num_txt = NUMBERS_TEX.read_text(encoding="utf-8") + (NUMBERS_TEX.parent / "revision_numbers.tex").read_text(encoding="utf-8")
        defined_macros = set(re.findall(r"\\newcommand\{\\([A-Za-z]+)\}", num_txt))
        for r in rows:
            for m in r["metric_key_or_macro"].split("/"):
                assert m in defined_macros, f"Claim {r['claim_id']} references undefined macro \\{m}"
            assert (ROOT / r["evidence_source_path"]).exists(), f"Missing evidence source: {r['evidence_source_path']}"


def test_manuscript_latex_integrity_and_abstract_limits():
    tex = MAIN_TEX.read_text(encoding="utf-8")
    bib = BIB_TEX.read_text(encoding="utf-8")

    # 1. Abstract word limit <= 250 and zero raw literal benchmark decimals inside abstract
    m_abs = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", tex, re.S)
    assert m_abs is not None, "Missing abstract environment"
    abs_body = m_abs.group(1)
    # Strip LaTeX commands carefully while keeping macro tokens counted as single words
    abs_clean = re.sub(r"\\[a-zA-Z]+(?:\{[^}]*\})?", " X ", abs_body)
    words = re.findall(r"[A-Za-z0-9']+", abs_clean)
    assert len(words) <= 250, f"Abstract exceeds 250 words ({len(words)} words)"
    raw_bench_nums = re.findall(r"\b\d+\.\d+\b", abs_body)
    assert not raw_bench_nums, f"Abstract must use \\Num... macros rather than raw decimals: {raw_bench_nums}"
    assert not re.search(r"\.(?:json|py|yaml|csv|parquet)\b", abs_body), "Abstract must not leak internal repo filenames"

    # 2. Zero forbidden bare Fig. / Table hardcoded numbers AND zero leaked internal fix-plan IDs (N10, N11)
    bare_refs = re.findall(r"\b(?:Fig\.|Figure|Table)(?:~|\s)+(?:\d+|[IVX]+\b)", tex)
    assert not bare_refs, f"Bare hardcoded figure/table numbers found in main.tex: {bare_refs}"
    leaked_fix_ids = re.findall(r"\bF(?:0[1-9]|1\d|20)\b", "\n".join(re.findall(r"\\caption\{([^}]*)\}", tex)))
    assert not leaked_fix_ids, f"Leaked Fix Plan IDs inside captions: {leaked_fix_ids}"
    assert "\\section*{Code and Data Availability}" in tex, "Missing Code and Data Availability section (F19)"

    # 3. Every \ref{...} has a corresponding \label{...} across main.tex + tables + generated tables
    label_sources = [tex]
    for folder in (ROOT / "results" / "tables", ROOT / "manuscript" / "generated"):
        if folder.exists():
            for tp in folder.glob("*.tex"):
                label_sources.append(tp.read_text(encoding="utf-8"))
    joined_labels = "\n".join(label_sources)
    defined_labels = set(re.findall(r"\\label\{([^}]+)\}", joined_labels))
    used_refs = set(re.findall(r"\\(?:ref|eqref)\{([^}]+)\}", tex))
    missing_labels = sorted(used_refs - defined_labels)
    assert not missing_labels, f"Undefined LaTeX \\ref/\\eqref labels: {missing_labels}"

    # 4. Every \cite{...} key exists in references.bib
    bib_keys = set(re.findall(r"@\w+\{([^,]+),", bib))
    cite_groups = re.findall(r"\\cite(?:\[[^\]]*\])?\{([^}]+)\}", tex)
    cited_keys = {k.strip() for grp in cite_groups for k in grp.split(",")}
    missing_cites = sorted(cited_keys - bib_keys)
    assert not missing_cites, f"Missing BibTeX entries in references.bib: {missing_cites}"
    assert "lundberg2017shap" not in bib_keys and "lundberg2017shap" not in cited_keys

    # 5. Balanced last page check (IEEEtran native \IEEEtriggeratref or balance)
    assert ("\\IEEEtriggeratref{" in tex) or ("\\usepackage{balance}" in tex and "\\balance" in tex)

    # 6. Single-anonymized IEEE Access compliance & cusp wording guard
    for forbidden in ("Anonymous Authors", "Blind Review Draft", "double-blind", "will be populated upon acceptance"):
        assert forbidden.lower() not in tex.lower(), f"Forbidden anonymization string present in main.tex: {forbidden}"
    assert "sub-minute" not in tex.lower(), "m <= 0.017 deg is <= 2 min (~2.0 min), not sub-minute"


def test_reported_event_count_uses_measured_matches():
    from beyond_panchanga.reporting.tables_and_figures import _matched_event_count

    sweep = {"sweep": [{"w_days": 0.2, "matched_events": 8, "table_events": 10}]}
    assert _matched_event_count(sweep) == "8/10"


def test_every_macro_used_in_the_paper_is_generated():
    tex = MAIN_TEX.read_text(encoding="utf-8")
    generated = NUMBERS_TEX.read_text(encoding="utf-8") + (NUMBERS_TEX.parent / "revision_numbers.tex").read_text(encoding="utf-8")
    defined = set(re.findall(r"\\newcommand\{\\([A-Za-z]+)\}", generated))
    used = set(re.findall(r"\\((?:Num|Rev)[A-Z][A-Za-z]*)", tex))
    assert used and not used - defined, sorted(used - defined)


def test_every_bibliography_entry_is_cited():
    tables = "".join(f.read_text(encoding="utf-8") for f in (ROOT / "manuscript" / "generated").glob("rev_*.tex"))
    cited = {k.strip() for g in re.findall(r"\\cite\{([^}]+)\}", MAIN_TEX.read_text(encoding="utf-8") + tables) for k in g.split(",")}
    entries = set(re.findall(r"@\w+\{([^,]+),", BIB_TEX.read_text(encoding="utf-8")))
    assert entries == cited, f"uncited: {sorted(entries - cited)}; undefined: {sorted(cited - entries)}"
