"""
pass2_reasoning.py — Pass 2 reasoning helper for external LLMs.

Builds the full prompt context and accepts a pasted LLM response.
No provider API calls are made by this module.
"""

import os
import sys
from typing import List

import yaml


_DEFAULT_MODEL = "external-llm"


def _load_vocabulary_text(data_dir: str) -> str:
    """Load vocabulary.yaml and format as a readable text block."""
    path = os.path.join(data_dir, "vocabulary.yaml")
    with open(path, "r", encoding="utf-8") as f:
        vocab = yaml.safe_load(f) or {}

    lines = []
    for category, primitives in vocab.items():
        lines.append(f"{category}:")
        for p in primitives:
            lines.append(f"  - {p}")
        lines.append("")
    return "\n".join(lines)


def _load_scaffold_prompt(data_dir: str) -> str:
    path = os.path.join(data_dir, "scaffold_prompt.txt")
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _format_seeds(seeds: List[str], hints: List[str]) -> str:
    if not seeds:
        return "None identified by keyword analysis."
    lines = ["Primitives:"]
    for s in seeds:
        lines.append(f"  - {s}")
    if hints:
        lines.append("\nContext hints from keyword matching:")
        for h in hints:
            lines.append(f"  * {h}")
    return "\n".join(lines)


def _collect_output_from_stdin() -> str:
    """Collect pasted LLM output from stdin until EOF."""
    print("\nPaste Pass 2 LLM output below, then send EOF.", flush=True)
    print("Windows: Ctrl+Z then Enter", flush=True)
    print("Unix/macOS: Ctrl+D", flush=True)

    lines = []
    try:
        while True:
            lines.append(input())
    except EOFError:
        pass

    output = "\n".join(lines).strip()
    if not output:
        raise RuntimeError(
            "No Pass 2 output was provided. Run with --no-llm or --context-only if needed."
        )
    return output


def run_llm(
    abuse_case: str,
    seeds: List[str],
    hints: List[str],
    data_dir: str,
    model: str = _DEFAULT_MODEL,
) -> str:
    """
    Pass 2: build scaffold prompt context and collect output from an external LLM.

    Returns raw LLM response text pasted by the user.
    """
    vocabulary_text = _load_vocabulary_text(data_dir)
    scaffold = _load_scaffold_prompt(data_dir)
    seeds_text = _format_seeds(seeds, hints)

    system_prompt = scaffold.replace("{vocabulary}", vocabulary_text).replace(
        "{seeds}", seeds_text
    )

    print(f"[*] Pass 2 provider: {model}", flush=True)
    print("[*] Use the context below with your external LLM and paste the response back.", flush=True)
    print("\n" + "=" * 70)
    print("SYSTEM PROMPT:")
    print(system_prompt)
    print("\nUSER PROMPT:")
    print(abuse_case)
    print("=" * 70)

    output_file = os.environ.get("DECOMPOSE_PASS2_OUTPUT_FILE", "").strip()
    if output_file:
        with open(output_file, "r", encoding="utf-8") as f:
            output = f.read().strip()
        if not output:
            raise RuntimeError(f"DECOMPOSE_PASS2_OUTPUT_FILE is empty: {output_file}")
        return output

    return _collect_output_from_stdin()
