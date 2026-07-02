"""
pass1_lookup.py — Keyword extraction and primitive seed lookup.

No LLM. Deterministic keyword matching against keyword_map.yaml.
"""

import re
import os
from typing import Dict, List, Tuple

import yaml


def _load_yaml_map(data_dir: str, filename: str) -> Dict:
    path = os.path.join(data_dir, filename)
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _load_keyword_map(data_dir: str) -> Dict:
    return _load_yaml_map(data_dir, "keyword_map.yaml")


def _load_keyword_aliases(data_dir: str) -> Dict:
    return _load_yaml_map(data_dir, "keyword_aliases.yaml")


def _tokenize(text: str) -> List[str]:
    """Lowercase and split on whitespace/punctuation into tokens."""
    return re.findall(r"[a-z0-9_]+", text.lower())


def _ngrams(tokens: List[str], n: int) -> List[str]:
    """Generate space-joined n-grams from token list."""
    return [" ".join(tokens[i : i + n]) for i in range(len(tokens) - n + 1)]


def _expand_alias_candidates(candidates: List[str], aliases: Dict) -> List[str]:
    """Expand candidate strings using alias map while preserving deterministic order."""
    expanded = list(candidates)
    seen = set(expanded)

    for candidate in candidates:
        mapped = aliases.get(candidate)
        if not mapped:
            continue
        mapped_values = mapped if isinstance(mapped, list) else [mapped]
        for value in mapped_values:
            if value not in seen:
                expanded.append(value)
                seen.add(value)

    return expanded


def extract_seeds(
    abuse_case: str, data_dir: str
) -> Tuple[List[str], List[str], List[str]]:
    """
    Pass 1: extract seed primitives and hints from abuse case text.

    Returns:
        seeds   — deduplicated list of seed primitive names
        hints   — list of hint strings from matched keywords
    """
    keyword_map = _load_keyword_map(data_dir)
    keyword_aliases = _load_keyword_aliases(data_dir)
    tokens = _tokenize(abuse_case)

    # Build candidate match strings: unigrams up to 5-grams.
    # Keep order deterministic: short-to-long n-grams in appearance order.
    candidates: List[str] = []
    candidates.extend(tokens)
    candidates.extend(_ngrams(tokens, 2))
    candidates.extend(_ngrams(tokens, 3))
    candidates.extend(_ngrams(tokens, 4))
    candidates.extend(_ngrams(tokens, 5))

    # Deduplicate while preserving order.
    ordered_candidates: List[str] = []
    seen = set()
    for c in candidates:
        if c not in seen:
            ordered_candidates.append(c)
            seen.add(c)

    all_candidates = _expand_alias_candidates(ordered_candidates, keyword_aliases)

    matched_primitives: List[str] = []
    matched_hints: List[str] = []
    matched_keywords: List[str] = []

    for candidate in all_candidates:
        if candidate in keyword_map:
            entry = keyword_map[candidate]
            for prim in entry.get("primitives", []):
                if prim not in matched_primitives:
                    matched_primitives.append(prim)
            hint = entry.get("hints", "")
            if hint and hint not in matched_hints:
                matched_hints.append(hint)
            if candidate not in matched_keywords:
                matched_keywords.append(candidate)

    return matched_primitives, matched_hints, matched_keywords
