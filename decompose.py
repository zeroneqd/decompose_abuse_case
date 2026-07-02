"""
decompose.py — Main CLI entry point for the OS Primitive Decomposition Tool.

Usage:
  python decompose.py "abuse case description"
  python decompose.py --interactive
  python decompose.py -f input.txt
    python decompose.py --model external-llm "abuse case"
  python decompose.py --no-llm "abuse case"     # Pass 1 only
  python decompose.py --context-only "abuse case" # Print full LLM context for Copilot
"""

import argparse
import os
import sys
from typing import Optional

# Project root = directory containing this script
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")

DEFAULT_MODEL = "external-llm"


def _parse_args():
    parser = argparse.ArgumentParser(
        description="Decompose an abuse case into OS-level primitives."
    )
    parser.add_argument(
        "abuse_case",
        nargs="?",
        help="Abuse case description string.",
    )
    parser.add_argument(
        "--interactive", "-i",
        action="store_true",
        help="Run in interactive mode (read abuse case from stdin prompt).",
    )
    parser.add_argument(
        "-f", "--file",
        metavar="FILE",
        help="Read abuse case from a text file.",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=(
            "External LLM label for Pass 2 context exchange "
            f"(default: {DEFAULT_MODEL})."
        ),
    )
    parser.add_argument(
        "--no-llm",
        action="store_true",
        help="Run Pass 1 only (keyword seed extraction, no LLM).",
    )
    parser.add_argument(
        "--context-only",
        action="store_true",
        help="Print full LLM context (seeds + vocabulary + scaffold) for use by an external LLM such as GitHub Copilot. No API call is made.",
    )
    return parser.parse_args()


def _get_abuse_case(args) -> str:
    if args.file:
        with open(args.file, "r", encoding="utf-8") as f:
            return f.read().strip()
    if args.interactive:
        print("Enter abuse case description (Ctrl+D / Ctrl+Z+Enter when done):")
        lines = []
        try:
            while True:
                line = input()
                lines.append(line)
        except EOFError:
            pass
        return "\n".join(lines).strip()
    if args.abuse_case:
        return args.abuse_case.strip()
    print("[!] No abuse case provided. Use positional argument, -i, or -f.", file=sys.stderr)
    sys.exit(1)


def print_context(abuse_case: str) -> None:
    """
    Print the full LLM context block (seeds + vocabulary + scaffold prompt)
    so an external LLM (e.g. GitHub Copilot) can perform Pass 2 reasoning.
    """
    import yaml
    from pass1_lookup import extract_seeds
    from pass2_reasoning import _load_vocabulary_text, _load_scaffold_prompt, _format_seeds

    seeds, hints, matched_keywords = extract_seeds(abuse_case, DATA_DIR)
    vocabulary_text = _load_vocabulary_text(DATA_DIR)
    scaffold = _load_scaffold_prompt(DATA_DIR)
    seeds_text = _format_seeds(seeds, hints)

    system_prompt = scaffold.replace("{vocabulary}", vocabulary_text).replace(
        "{seeds}", seeds_text
    )

    print("=" * 70)
    print("ABUSE CASE:")
    print(abuse_case)
    print()
    print("PASS 1 MATCHED KEYWORDS:", matched_keywords)
    print("PASS 1 SEEDS:", seeds)
    print()
    print("--- FULL LLM CONTEXT (system prompt) ---")
    print(system_prompt)
    print("=" * 70)


def run(abuse_case: str, model: str = DEFAULT_MODEL, no_llm: bool = False) -> Optional[str]:
    """
    Full pipeline: Pass 1 + optional Pass 2.

    Returns output string (or None if Pass 2 failed).
    """
    from pass1_lookup import extract_seeds
    from output_formatter import display, validate_and_format
    from library import search, save, prompt_new_keyword_mappings

    # Check for similar existing example
    existing = search(abuse_case, DATA_DIR)
    if existing:
        print("\n[*] Found similar verified example in library:")
        print("-" * 40)
        print(existing[:500] + ("..." if len(existing) > 500 else ""))
        print("-" * 40)
        use_existing = input("Use this as reference? (y/n): ").strip().lower()
        if use_existing == "y":
            print(existing)
            return existing

    # Pass 1
    seeds, hints, matched_keywords = extract_seeds(abuse_case, DATA_DIR)

    print(f"\n[Pass 1] Matched keywords: {matched_keywords}")
    print(f"[Pass 1] Seeds: {seeds}")
    if hints:
        print("[Pass 1] Hints:")
        for h in hints:
            print(f"  * {h}")

    if no_llm:
        print("\n[--no-llm] Stopping after Pass 1.")
        return None

    # Pass 2
    from pass2_reasoning import run_llm

    try:
        output = run_llm(abuse_case, seeds, hints, DATA_DIR, model=model)
    except Exception as e:
        print(f"[!] Pass 2 failed: {e}", file=sys.stderr)
        return None

    # Display validated output
    display(output, DATA_DIR)

    # Prompt to save
    save_choice = input("Save as verified example? (y/n): ").strip().lower()
    if save_choice == "y":
        filename = save(abuse_case, output, DATA_DIR)
        print(f"[+] Saved to data/examples/{filename}")

        kw_choice = input("Add new keyword mappings? (y/n): ").strip().lower()
        if kw_choice == "y":
            prompt_new_keyword_mappings(DATA_DIR)

    return output


def main():
    args = _parse_args()
    abuse_case = _get_abuse_case(args)
    if args.context_only:
        print_context(abuse_case)
    else:
        run(abuse_case, model=args.model, no_llm=args.no_llm)


if __name__ == "__main__":
    main()
