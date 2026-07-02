"""
test_pass2.py — Integration tests for Pass 2 LLM output validation.

These tests require a configured external LLM workflow.
Skip with: pytest tests/test_pass2.py --skip-llm (or set SKIP_LLM=1 env var).
"""

import os
import sys
import pytest
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from output_formatter import validate_and_format, _extract_summary_primitives

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
CASES_FILE = os.path.join(os.path.dirname(__file__), "test_cases.yaml")

SKIP_LLM = os.environ.get("SKIP_LLM", "0") == "1"


def load_test_cases():
    with open(CASES_FILE, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or []


def load_vocab():
    path = os.path.join(DATA_DIR, "vocabulary.yaml")
    with open(path, "r", encoding="utf-8") as f:
        vocab = yaml.safe_load(f) or {}
    known = set()
    for prims in vocab.values():
        known.update(prims)
    return known


@pytest.mark.skipif(SKIP_LLM, reason="SKIP_LLM=1 set, skipping LLM integration tests")
@pytest.mark.parametrize("case", load_test_cases())
def test_pass2_must_include(case):
    """Pass 2 output must contain all required primitives for known cases."""
    from pass1_lookup import extract_seeds
    from pass2_reasoning import run_llm

    seeds, hints, _ = extract_seeds(case["abuse_case"], DATA_DIR)
    output = run_llm(case["abuse_case"], seeds, hints, DATA_DIR)

    summary_prims = _extract_summary_primitives(output)

    missing = [p for p in case["must_include"] if p not in summary_prims]
    assert not missing, (
        f"Missing required primitives for {case['abuse_case']!r}: {missing}\n"
        f"Got: {summary_prims}"
    )


@pytest.mark.skipif(SKIP_LLM, reason="SKIP_LLM=1 set, skipping LLM integration tests")
@pytest.mark.parametrize("case", load_test_cases())
def test_pass2_must_not_include(case):
    """Pass 2 output must not contain prohibited primitives."""
    from pass1_lookup import extract_seeds
    from pass2_reasoning import run_llm

    seeds, hints, _ = extract_seeds(case["abuse_case"], DATA_DIR)
    output = run_llm(case["abuse_case"], seeds, hints, DATA_DIR)

    summary_prims = _extract_summary_primitives(output)

    present = [p for p in case["must_not_include"] if p in summary_prims]
    assert not present, (
        f"Prohibited primitives present for {case['abuse_case']!r}: {present}"
    )


@pytest.mark.skipif(SKIP_LLM, reason="SKIP_LLM=1 set, skipping LLM integration tests")
@pytest.mark.parametrize("case", load_test_cases())
def test_pass2_no_unknown_primitives(case):
    """All primitives in Pass 2 output must exist in vocabulary.yaml."""
    from pass1_lookup import extract_seeds
    from pass2_reasoning import run_llm

    known = load_vocab()
    seeds, hints, _ = extract_seeds(case["abuse_case"], DATA_DIR)
    output = run_llm(case["abuse_case"], seeds, hints, DATA_DIR)

    _, unknown = validate_and_format(output, DATA_DIR)
    assert not unknown, (
        f"Unknown primitives in output for {case['abuse_case']!r}: {unknown}"
    )


def test_validate_and_format_clean_output():
    """validate_and_format should pass a well-formed output without warnings."""
    clean_output = """EXECUTION CHAIN:
1. process_create — bash spawns su subprocess
2. setuid_exec — su binary has setuid root bit, effective UID changes to 0
3. pam_invoke — su invokes PAM stack for authentication
4. credential_validation — PAM validates supplied password
5. uid_gid_change — process UID/GID changed to target user
6. auth_log_event — PAM writes to /var/log/auth.log
7. session_record — PAM session module records session open

CROSS-CHAIN ANALYSIS:
None

PRIMITIVE SUMMARY:
- process_create
- setuid_exec
- pam_invoke
- credential_validation
- uid_gid_change
- auth_log_event
- session_record
"""
    formatted, unknown = validate_and_format(clean_output, DATA_DIR)
    assert not unknown, f"Unexpected unknown primitives: {unknown}"


def test_validate_and_format_detects_unknown():
    """validate_and_format should catch primitives not in vocabulary."""
    bad_output = """EXECUTION CHAIN:
1. process_create — spawns process

CROSS-CHAIN ANALYSIS:
None

PRIMITIVE SUMMARY:
- process_create
- fake_primitive_xyz
"""
    formatted, unknown = validate_and_format(bad_output, DATA_DIR)
    assert "fake_primitive_xyz" in unknown


def test_validate_and_format_warns_sparse_exploit_summary():
    """Exploit-like outputs with very short summaries should emit a warning."""
    sparse_output = """EXECUTION CHAIN:
1. privilege_enable — exploit succeeds

CROSS-CHAIN ANALYSIS:
None

PRIMITIVE SUMMARY:
- privilege_enable
"""
    formatted, unknown = validate_and_format(sparse_output, DATA_DIR)
    assert "fewer than 3 entries" in formatted
    assert not unknown
