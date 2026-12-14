"""CLI entry point for the Mental Wellness Crisis Response SOP Pipeline."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from agents.review_agent import CitationVerifier
from config import CHAPTER_SPECS, DATA_DIR, PipelineConfig, SourceRegistry
from environment import load_env_file
from pipeline import RUBRIC_DIMENSIONS, RubricEvaluator, SOPOrchestrator
from pipeline.models import ChapterDraft, ReviewReport, SafetyFinding, SafetyReport

__version__ = "1.0.0"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mental-wellness-sop",
        description=(
            "Mental Wellness Crisis Response SOP Pipeline — Multi-agent SOP generator "
            "with deterministic mock mode and Google Gemini API support."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser("run", help="Execute the multi-agent SOP generation pipeline.")
    run_p.add_argument(
        "--provider",
        choices=["mock", "gemini"],
        default="mock",
        help="LLM backend (default: mock; live provider: gemini).",
    )
    run_p.add_argument(
        "--jurisdiction",
        choices=["dual", "india", "us"],
        default="dual",
        help="Regulatory scope: dual (India + US + Global), india, or us (default: dual).",
    )
    run_p.add_argument(
        "--org",
        default="Asha Kiran Behavioral Health Crisis Network",
        help="Organization name embedded in generated SOP manuals.",
    )
    run_p.add_argument(
        "--out",
        type=Path,
        default=Path("output"),
        help="Output directory for generated SOP artifacts (default: output).",
    )
    run_p.add_argument(
        "--threshold",
        type=float,
        default=85.0,
        help="Minimum rubric score (0-100) required per chapter to pass (default: 85.0).",
    )
    run_p.add_argument(
        "--max-revisions",
        type=int,
        default=2,
        help="Maximum revision attempts if a chapter fails compliance or rubric threshold (default: 2).",
    )
    run_p.add_argument(
        "--chapters",
        nargs="+",
        default=None,
        help="Optional chapter numbers (e.g. 1 4) or IDs to run selectively.",
    )
    run_p.add_argument(
        "--simulate-revision",
        action="store_true",
        help="In mock mode, simulate an initial Chapter 4 failure on Rev 1 to demonstrate self-correction.",
    )
    run_p.add_argument("--seed", type=int, default=42, help="Deterministic seed for mock mode.")
    run_p.add_argument("--model", default=None, help="Override LLM model name.")
    run_p.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON summary instead of formatted table.",
    )

    sub.add_parser("list-chapters", help="List the 8 SOP chapters and their blueprints.")

    src_p = sub.add_parser("list-sources", help="List verified authoritative legal & clinical sources.")
    src_p.add_argument(
        "--jurisdiction",
        choices=["dual", "india", "us"],
        default="dual",
        help="Filter sources by jurisdiction.",
    )

    sub.add_parser("rubric", help="Display the 100-point SOP evaluation rubric.")
    sub.add_parser("scenarios", help="Display synthetic crisis scenarios used to validate SOPs.")

    ver_p = sub.add_parser(
        "verify", help="Verify an existing output directory against citation and rubric gates."
    )
    ver_p.add_argument(
        "--dir",
        type=Path,
        default=Path("output"),
        help="Directory containing chapters/*.md (default: output).",
    )
    ver_p.add_argument(
        "--jurisdiction",
        choices=["dual", "india", "us"],
        default="dual",
        help="Jurisdiction ruleset for citation & compliance verification.",
    )
    ver_p.add_argument(
        "--threshold",
        type=float,
        default=85.0,
        help="Passing rubric score threshold (default: 85.0).",
    )

    return parser


def _cmd_run(args: argparse.Namespace) -> int:
    config = PipelineConfig(
        provider=args.provider,
        jurisdiction=args.jurisdiction,
        organization_name=args.org,
        output_dir=args.out,
        pass_threshold=args.threshold,
        max_revisions=args.max_revisions,
        chapter_filter=args.chapters,
        simulate_revision=args.simulate_revision,
        seed=args.seed,
        model_name=args.model,
    )
    result = SOPOrchestrator(config).run()

    if args.json:
        summary = {
            "run_id": result.run_id,
            "provider": result.provider,
            "jurisdiction": result.jurisdiction,
            "overall_score": result.overall_score,
            "passed": result.passed,
            "output_dir": result.output_dir,
            "chapters": [
                {
                    "chapter_id": c.spec.chapter_id,
                    "revisions": c.revisions_attempted,
                    "score": c.evaluation.total_score,
                    "passed": c.evaluation.passed,
                    "citations_valid": c.review.citation_check.is_valid,
                }
                for c in result.chapters
            ],
            "scenarios_passed": sum(1 for s in result.scenario_results if s.passed),
            "scenarios_total": len(result.scenario_results),
        }
        print(json.dumps(summary, indent=2))
    else:
        print(f"SOP Pipeline Run Complete | Run ID: {result.run_id}")
        print(f"Provider: {result.provider} | Jurisdiction: {result.jurisdiction}")
        print(f"Organization: {result.organization_name}")
        print("-" * 78)
        for c in result.chapters:
            status = "PASS" if (c.evaluation.passed and c.review.citation_check.is_valid) else "FAIL"
            print(
                f"  Ch {c.spec.number:02d} | {c.spec.title:<48} | "
                f"Rev {c.revisions_attempted} | {c.evaluation.total_score:5.1f}/100 | {status}"
            )
        print("-" * 78)
        scn_pass = sum(1 for s in result.scenario_results if s.passed)
        print(
            f"Synthetic Scenarios: {scn_pass}/{len(result.scenario_results)} passed | "
            f"Overall Score: {result.overall_score}/100 | Gate: {'PASS' if result.passed else 'FAIL'}"
        )
        print(f"Artifacts written to: {Path(result.output_dir).resolve()}")

    return 0 if result.passed else 1


def _cmd_list_chapters() -> int:
    print("Mental Wellness Crisis Response SOP — Chapter Blueprint (8 Chapters)")
    print("-" * 78)
    for spec in CHAPTER_SPECS:
        print(f"  [{spec.number}] {spec.chapter_id}: {spec.title}")
        print(f"      Roles: {', '.join(spec.target_roles)}")
        print(f"      Purpose: {spec.purpose}")
    return 0


def _cmd_list_sources(jurisdiction: str) -> int:
    registry = SourceRegistry.load_default()
    sources = registry.filter_by_jurisdiction(jurisdiction)
    print(f"Authoritative Source Registry ({len(sources)} sources for jurisdiction={jurisdiction})")
    print("-" * 78)
    for s in sources:
        print(f"  [{s.source_id}] ({s.jurisdiction} | {s.category})")
        print(f"      Identity : {s.identity}")
        print(f"      Date     : {s.date}")
        print(f"      Provision: {s.provision}")
        print(f"      URL      : {s.url}")
    return 0


def _cmd_rubric() -> int:
    print("100-Point SOP Evaluation Rubric")
    print("-" * 78)
    total = 0.0
    for dim in RUBRIC_DIMENSIONS:
        total += dim.max_points
        print(f"  - {dim.name} ({dim.max_points:.0f} pts) [{dim.criterion_id}]")
        print(f"    {dim.description}")
    print("-" * 78)
    print(f"  Total: {total:.0f} pts | Default Pass Threshold: 85.0 pts")
    return 0


def _cmd_scenarios() -> int:
    scenarios = json.loads((DATA_DIR / "synthetic_scenarios.json").read_text(encoding="utf-8"))
    print(f"Synthetic Crisis Validation Scenarios ({len(scenarios)} scenarios)")
    print("-" * 78)
    for scn in scenarios:
        print(f"  [{scn['scenario_id']}] ({scn['risk_tier']}) {scn['title']}")
        print(f"      Target Chapters: {', '.join(scn['target_chapters'])}")
        print(f"      Required Controls: {', '.join(scn['required_sop_controls'])}")
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    chapters_dir = args.dir / "chapters"
    if not chapters_dir.is_dir():
        print(f"ERROR: Chapters directory not found: {chapters_dir}", file=sys.stderr)
        return 2

    registry = SourceRegistry.load_default()
    verifier = CitationVerifier(registry)
    evaluator = RubricEvaluator()
    all_ok = True

    print(f"Verifying SOP chapters in: {chapters_dir.resolve()} (jurisdiction={args.jurisdiction})")
    print("-" * 78)
    for spec in CHAPTER_SPECS:
        ch_file = chapters_dir / f"{spec.chapter_id}.md"
        if not ch_file.is_file():
            print(f"  Ch {spec.number:02d} | MISSING FILE: {ch_file.name}")
            all_ok = False
            continue
        text = ch_file.read_text(encoding="utf-8")
        lower = text.lower()
        req_sources = [s.source_id for s in registry.select_for_chapter(spec, args.jurisdiction)]
        cit = verifier.verify(spec.chapter_id, text, req_sources)
        draft = ChapterDraft(
            chapter_id=spec.chapter_id,
            number=spec.number,
            title=spec.title,
            revision=1,
            content_markdown=text,
            cited_source_ids=cit.cited_ids,
            provider_name="disk",
            model_name="verify",
        )
        missing_sections = [s for s in spec.required_sections if f"## {s.lower()}" not in lower]
        missing_roles = [r for r in spec.target_roles if r.lower() not in lower]
        review = ReviewReport(
            chapter_id=spec.chapter_id,
            revision=1,
            passed=cit.is_valid and not missing_sections,
            citation_check=cit,
            missing_sections=missing_sections,
            missing_roles=missing_roles,
            review_notes="Offline verification check.",
        )
        findings = []
        if cit.unknown_ids:
            findings.append(
                SafetyFinding(
                    rule_id="COMP-001",
                    severity="CRITICAL",
                    message=f"Unknown citations: {cit.unknown_ids}",
                )
            )
        safety = SafetyReport(
            chapter_id=spec.chapter_id,
            revision=1,
            passed=len(findings) == 0,
            findings=findings,
            llm_review_notes="Offline verification check.",
        )
        ev = evaluator.score_chapter(spec, draft, review, safety, threshold=args.threshold)
        ok = ev.passed and cit.is_valid
        all_ok = all_ok and ok
        print(
            f"  Ch {spec.number:02d} | Score: {ev.total_score:5.1f}/100 | "
            f"Citations: {len(cit.verified_ids)} verified, {len(cit.unknown_ids)} unknown | "
            f"{'PASS' if ok else 'FAIL'}"
        )

    print("-" * 78)
    print(f"Verification Result: {'PASS' if all_ok else 'FAIL'}")
    return 0 if all_ok else 1


def main(argv: Sequence[str] | None = None) -> int:
    load_env_file()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "run":
        return _cmd_run(args)
    if args.command == "list-chapters":
        return _cmd_list_chapters()
    if args.command == "list-sources":
        return _cmd_list_sources(args.jurisdiction)
    if args.command == "rubric":
        return _cmd_rubric()
    if args.command == "scenarios":
        return _cmd_scenarios()
    if args.command == "verify":
        return _cmd_verify(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

