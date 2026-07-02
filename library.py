"""
library.py — Save, load, and search verified decomposition examples.

Also handles updating keyword_map.yaml with new keyword→primitive mappings.
"""

import os
import re
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import yaml


def _examples_dir(data_dir: str) -> str:
    path = os.path.join(data_dir, "examples")
    os.makedirs(path, exist_ok=True)
    return path


def save(abuse_case: str, output: str, data_dir: str) -> str:
    """
    Save a verified decomposition to the examples library.

    Returns the filename written.
    """
    examples = _examples_dir(data_dir)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    # Sanitize abuse case for use in filename (first 40 chars, alphanumeric + underscore)
    slug = re.sub(r"[^a-z0-9]+", "_", abuse_case.lower())[:40].strip("_")
    filename = f"{timestamp}_{slug}.txt"
    filepath = os.path.join(examples, filename)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(f"ABUSE CASE:\n{abuse_case}\n\n")
        f.write(output)

    return filename


def search(abuse_case: str, data_dir: str, threshold: int = 2) -> Optional[str]:
    """
    Search the examples library for a similar abuse case.

    Uses simple keyword overlap scoring.
    Returns the best matching example content if score >= threshold, else None.
    """
    examples = _examples_dir(data_dir)
    query_tokens = set(re.findall(r"[a-z0-9]+", abuse_case.lower()))

    best_score = 0
    best_content: Optional[str] = None

    for fname in os.listdir(examples):
        if not fname.endswith(".txt"):
            continue
        fpath = os.path.join(examples, fname)
        with open(fpath, "r", encoding="utf-8") as f:
            content = f.read()

        # Score based on keyword overlap in the ABUSE CASE header line
        header_match = re.search(r"ABUSE CASE:\n(.+)", content)
        if not header_match:
            continue
        example_tokens = set(re.findall(r"[a-z0-9]+", header_match.group(1).lower()))
        score = len(query_tokens & example_tokens)

        if score > best_score:
            best_score = score
            best_content = content

    if best_score >= threshold:
        return best_content
    return None


def update_keyword_map(
    new_mappings: Dict[str, Dict], data_dir: str
) -> None:
    """
    Append new keyword→primitive mappings to keyword_map.yaml.

    new_mappings format:
        {
            "keyword": {
                "primitives": ["prim1", "prim2"],
                "hints": "context hint string"
            }
        }
    """
    path = os.path.join(data_dir, "keyword_map.yaml")
    with open(path, "r", encoding="utf-8") as f:
        existing = yaml.safe_load(f) or {}

    added = []
    for keyword, entry in new_mappings.items():
        if keyword not in existing:
            existing[keyword] = entry
            added.append(keyword)
        else:
            # Merge primitives without duplicates
            current_prims = existing[keyword].get("primitives", [])
            for p in entry.get("primitives", []):
                if p not in current_prims:
                    current_prims.append(p)
            existing[keyword]["primitives"] = current_prims
            if entry.get("hints") and not existing[keyword].get("hints"):
                existing[keyword]["hints"] = entry["hints"]

    with open(path, "w", encoding="utf-8") as f:
        yaml.dump(existing, f, default_flow_style=False, allow_unicode=True, sort_keys=True)

    if added:
        print(f"[+] Added {len(added)} new keyword(s) to keyword_map.yaml: {', '.join(added)}")
    else:
        print("[+] Merged new primitives into existing keyword entries.")


def prompt_new_keyword_mappings(data_dir: str) -> None:
    """
    Interactive prompt to add new keyword→primitive mappings discovered
    from a verified decomposition.
    """
    print("\nAdd new keyword → primitive mappings to keyword_map.yaml.")
    print("Enter one keyword per prompt. Leave blank to finish.\n")

    new_mappings: Dict[str, Dict] = {}

    while True:
        keyword = input("Keyword (or Enter to finish): ").strip().lower()
        if not keyword:
            break

        prims_input = input(f"  Primitives for '{keyword}' (comma-separated): ").strip()
        primitives = [p.strip() for p in prims_input.split(",") if p.strip()]
        if not primitives:
            print("  No primitives entered, skipping.")
            continue

        hints = input(f"  Hint for '{keyword}' (optional, Enter to skip): ").strip()
        new_mappings[keyword] = {"primitives": primitives, "hints": hints}
        print(f"  Queued: {keyword} → {primitives}")

    if new_mappings:
        update_keyword_map(new_mappings, data_dir)
    else:
        print("No new mappings added.")
