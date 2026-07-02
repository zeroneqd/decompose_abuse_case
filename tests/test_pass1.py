"""
test_pass1.py — Tests for Pass 1 keyword extraction.
"""

import os
import sys
import pytest
import yaml

# Allow imports from project root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pass1_lookup import extract_seeds

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
CASES_FILE = os.path.join(os.path.dirname(__file__), "test_cases.yaml")


def load_test_cases():
    with open(CASES_FILE, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or []


@pytest.mark.parametrize("case", load_test_cases())
def test_pass1_seeds_reasonable(case):
    """Pass 1 should produce at least some seeds for known abuse cases."""
    seeds, hints, matched = extract_seeds(case["abuse_case"], DATA_DIR)
    # At minimum, at least one seed should be returned for any real abuse case
    assert len(seeds) > 0, (
        f"Pass 1 returned no seeds for: {case['abuse_case']!r}"
    )


@pytest.mark.parametrize("case", load_test_cases())
def test_pass1_no_invalid_primitives(case):
    """Pass 1 seeds must all exist in vocabulary.yaml."""
    vocab_path = os.path.join(DATA_DIR, "vocabulary.yaml")
    with open(vocab_path, "r", encoding="utf-8") as f:
        vocab = yaml.safe_load(f) or {}

    known = set()
    for prims in vocab.values():
        known.update(prims)

    seeds, _, _ = extract_seeds(case["abuse_case"], DATA_DIR)
    unknown = [s for s in seeds if s not in known]
    assert not unknown, f"Pass 1 returned unknown primitives: {unknown}"


def test_pass1_exact_match():
    """Direct keyword match should return expected primitives."""
    seeds, hints, matched = extract_seeds("su command run as root", DATA_DIR)
    assert "setuid_exec" in seeds
    assert "pam_invoke" in seeds
    assert "uid_gid_change" in seeds


def test_pass1_ngram_match():
    """Multi-word keyword match (e.g. 'dll injection') should work."""
    seeds, hints, matched = extract_seeds(
        "reflective dll injection into a remote process", DATA_DIR
    )
    assert "executable_memory_alloc" in seeds or "process_inject" in seeds


def test_pass1_no_false_seeds_for_unrelated():
    """Windows-only primitives should not appear for clearly Linux-only input."""
    seeds, _, _ = extract_seeds("bash script running crontab on linux", DATA_DIR)
    # These are Windows-only
    assert "amsi_event" not in seeds
    assert "registry_set" not in seeds


def test_pass1_alias_match_phrase():
    """Alias phrases should map to existing canonical keyword entries."""
    seeds, _, matched = extract_seeds("publish changes to code hosting", DATA_DIR)
    assert "network_send" in seeds
    assert "public repo" in matched or "git push" in matched


def test_pass1_alias_match_token():
    """Alias tokens should map to existing canonical keyword entries."""
    seeds, _, matched = extract_seeds("gh repository push", DATA_DIR)
    assert "dns_query" in seeds
    assert "github" in matched