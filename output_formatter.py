"""
output_formatter.py — Validate and display LLM decomposition output.

Checks all emitted primitives exist in vocabulary.yaml.
Ensures expected sections are present.
"""

import os
import re
import sys
from typing import List, Optional, Tuple

import yaml


_EXPECTED_SECTIONS = ["EXECUTION CHAIN:", "CROSS-CHAIN ANALYSIS:", "PRIMITIVE SUMMARY:"]


def _load_vocabulary_set(data_dir: str):
    path = os.path.join(data_dir, "vocabulary.yaml")
    with open(path, "r", encoding="utf-8") as f:
        vocab = yaml.safe_load(f) or {}
    known = set()
    for primitives in vocab.values():
        known.update(primitives)
    return known


def _extract_summary_primitives(output: str) -> List[str]:
    """Extract primitives listed under PRIMITIVE SUMMARY section."""
    match = re.search(r"PRIMITIVE SUMMARY:(.*?)$", output, re.DOTALL | re.IGNORECASE)
    if not match:
        return []
    block = match.group(1)
    return re.findall(r"-\s*([a-z_]+)", block)


def _looks_like_exploit_case(output: str) -> bool:
    """Heuristic signal for exploit-like narratives that should not be too sparse."""
    tokens = output.lower()
    return bool(
        re.search(
            r"exploit|escalat|escape|bypass|corrupt|cve|inject|rce|priv\s*esc",
            tokens,
        )
    )


def validate_and_format(output: str, data_dir: str) -> Tuple[str, List[str]]:
    """
    Validate LLM output against vocabulary.

    Returns:
        formatted_output  — cleaned output string (with warnings if any)
        unknown_primitives — list of primitives not in vocabulary
    """
    known = _load_vocabulary_set(data_dir)
    warnings = []

    # Check sections present
    missing_sections = [s for s in _EXPECTED_SECTIONS if s not in output]
    if missing_sections:
        warnings.append(
            f"[!] WARNING: Output is missing sections: {', '.join(missing_sections)}"
        )

    # Extract and validate primitives from PRIMITIVE SUMMARY
    summary_prims = _extract_summary_primitives(output)
    unknown = [p for p in summary_prims if p not in known]

    if unknown:
        warnings.append(
            f"[!] WARNING: Unknown primitives in output (not in vocabulary): "
            + ", ".join(unknown)
        )

    if _looks_like_exploit_case(output) and len(summary_prims) < 3:
        warnings.append(
            "[!] WARNING: Output appears exploit-related but PRIMITIVE SUMMARY has fewer than 3 entries; review for missing mechanism steps."
        )

    # Also scan full output for any primitive-like tokens not in vocabulary
    # (catches primitives mentioned in EXECUTION CHAIN but not vocabulary)
    all_prim_candidates = re.findall(r"\b([a-z]+(?:_[a-z]+)+)\b", output)
    extra_unknown = [
        p for p in all_prim_candidates if p not in known and p not in unknown
    ]
    # Only flag ones that look like they're being asserted (not just vocabulary references)
    # Heuristic: appears after "—" or at start of bullet
    chain_candidates = re.findall(
        r"(?:^\d+\.\s*|^-\s*)([a-z]+(?:_[a-z]+)+)", output, re.MULTILINE
    )
    chain_unknown = [p for p in chain_candidates if p not in known]
    for p in chain_unknown:
        if p not in unknown:
            unknown.append(p)
            warnings.append(f"[!] WARNING: '{p}' in EXECUTION CHAIN not in vocabulary.")

    # Build final output
    parts = []
    if warnings:
        parts.append("\n".join(warnings))
        parts.append("")
    parts.append(output)

    return "\n".join(parts), unknown


def display(output: str, data_dir: str) -> None:
    """Validate and print formatted output to stdout."""
    formatted, unknown = validate_and_format(output, data_dir)
    print("\n" + "=" * 70)
    print(formatted)
    print("=" * 70 + "\n")
