# CLAUDE.md — OS Primitive Decomposition Tool

## What This Project Does

Two-pass system that translates abuse case descriptions into OS-level primitives.

- **Pass 1 (Code):** Keyword lookup. Extract known words from abuse case, map to seed primitives via local dictionary. No LLM. Fast, deterministic.
- **Pass 2 (LLM):** Build abuse case + seed primitives + vocabulary + scaffold prompt context for an external LLM. LLM reasons about OS mechanics, adds missing primitives, removes incorrect seeds, builds full execution chain.

Verified outputs are saved and fed back into Pass 1 dictionary over time.

## Architecture

```
abuse case (text)
    │
    ▼
┌──────────────────────┐
│  Pass 1: Keyword     │  Code only. No LLM.
│  Lookup              │  keyword_map.yaml → seed primitives
└──────────┬───────────┘
           │ seeds: [process_create, setuid_exec, pam_invoke, ...]
           ▼
┌──────────────────────┐
│  Pass 2: LLM        │  External LLM context exchange.
│  Reasoning           │  vocabulary.yaml + scaffold prompt + seeds + abuse case
└──────────┬───────────┘
           │ structured output
           ▼
┌──────────────────────┐
│  Output + Optional   │  Display result.
│  Save to Library     │  If verified, update keyword_map.yaml
└──────────────────────┘
```

## File Structure

```
project/
├── CLAUDE.md                  # This file
├── decompose.py               # Main entry point / CLI
├── pass1_lookup.py            # Keyword extraction + primitive seed lookup
├── pass2_reasoning.py         # External LLM context + response intake
├── output_formatter.py        # Format final output for display
├── library.py                 # Save/load/search verified examples
├── data/
│   ├── vocabulary.yaml        # Primitive vocabulary (the closed set)
│   ├── keyword_map.yaml       # Keyword → primitive mappings for Pass 1
│   ├── scaffold_prompt.txt    # System prompt for Pass 2 LLM call
│   └── examples/              # Verified decomposition outputs (growing library)
│       ├── 20260613_python_bash_su.txt
│       └── ...
├── tests/
│   ├── test_pass1.py
│   ├── test_pass2.py
│   └── test_cases.yaml        # Known abuse cases with expected primitives
└── requirements.txt           # pyyaml
```

## Key Data Files

### vocabulary.yaml

Flat list of all valid primitives grouped by category. This is the ONLY set of primitives the system may output. LLM is instructed to select from this list only.

```yaml
process:
  - process_create
  - process_access
  - process_inject
  - process_terminate
  - remote_thread_create
  - thread_context_modify
  - process_suspend_resume

file:
  - file_create
  - file_read
  - file_modify
  - file_delete
  - file_rename
  - file_timestamp_modify
  - ads_access
  - link_create
  - file_permission_modify

image:
  - image_load
  - driver_load
  - driver_unload

registry:
  - registry_create
  - registry_set
  - registry_read
  - registry_delete
  - registry_permission_modify

network:
  - network_connect
  - network_listen
  - dns_query
  - network_send
  - network_receive
  - raw_socket

auth:
  - credential_validation
  - credential_read
  - logon_session_create
  - kerberos_ticket_request
  - token_request
  - auth_package_invoke
  - pam_invoke
  - ssh_key_access
  - cert_auth

privilege:
  - uid_gid_change
  - setuid_exec
  - privilege_enable
  - token_impersonate
  - token_create
  - uac_event
  - privilege_elevation_command
  - run_as_other_identity

ipc:
  - pipe_create
  - pipe_connect
  - stdio_pipe
  - shared_memory
  - mailslot
  - com_object_create
  - wmi_invoke
  - rpc_call
  - dbus_message
  - unix_socket

schedule:
  - scheduled_task_create
  - service_modify
  - wmi_subscription_create
  - systemd_unit_modify
  - autostart_register
  - gpo_modify
  - launchd_register

logging:
  - auth_log_event
  - session_record
  - audit_tamper
  - etw_tamper
  - amsi_event

directory:
  - ldap_query
  - ad_object_modify
  - ad_replication
  - cloud_api_call
  - container_api_call

memory:
  - executable_memory_alloc
  - memory_protection_change
  - remote_memory_read
  - remote_memory_write
```

### keyword_map.yaml

Maps keywords/phrases found in abuse case text to seed primitives. Each keyword can map to multiple primitives. Includes context hints the LLM should consider.

```yaml
# Binaries / commands
su:
  primitives: [process_create, setuid_exec, uid_gid_change, pam_invoke, credential_validation, auth_log_event, session_record]
  hints: "su is setuid root. Uses PAM for auth. pam_rootok.so skips password if caller is UID 0."

sudo:
  primitives: [process_create, privilege_elevation_command, credential_validation, pam_invoke, auth_log_event, uid_gid_change]
  hints: "sudo reads /etc/sudoers. Uses PAM. Caches credentials for timeout period."

ssh:
  primitives: [process_create, network_connect, credential_validation, logon_session_create, session_record, auth_log_event]
  hints: "SSH may use key-based auth (ssh_key_access) or password (credential_validation). Creates new login session."

python:
  primitives: [process_create]
  hints: "Python interpreter. May load shared libraries. Can execute inline (-c), from file, or from stdin pipe."

bash:
  primitives: [process_create]
  hints: "Shell. Parent process for commands. May pipe between processes (stdio_pipe, pipe_create)."

powershell:
  primitives: [process_create, amsi_event]
  hints: "PowerShell triggers AMSI scan. ScriptBlock logging (4104). May load .NET CLR (image_load)."

rundll32:
  primitives: [process_create, image_load]
  hints: "LOLBIN. Loads specified DLL and calls export function. Execution proxy."

mimikatz:
  primitives: [process_create, process_access, credential_read, privilege_enable]
  hints: "Requires SeDebugPrivilege. Accesses LSASS process memory. Reads credentials from LSASS."

certutil:
  primitives: [process_create, network_connect, file_create]
  hints: "LOLBIN. Can download files (-urlcache), decode Base64 (-decode)."

schtasks:
  primitives: [process_create, scheduled_task_create]
  hints: "Creates scheduled tasks. Remote creation uses RPC (rpc_call, network_connect)."

sc:
  primitives: [process_create, service_modify]
  hints: "Service control. Can create/modify/start/stop services. Remote use = rpc_call."

wmic:
  primitives: [process_create, wmi_invoke]
  hints: "WMI command line. process call create = remote exec. /format: = XSL script exec."

reg:
  primitives: [process_create, registry_set]
  hints: "Registry command line tool. Operation depends on subcommand (add/delete/query)."

crontab:
  primitives: [process_create, scheduled_task_create, file_modify]
  hints: "Modifies cron schedule. File written to /var/spool/cron/."

systemctl:
  primitives: [process_create, systemd_unit_modify]
  hints: "Manages systemd units. enable/start/stop/restart services."

# Actions / verbs
inject:
  primitives: [process_inject, remote_memory_write, executable_memory_alloc]
  hints: "Code injection implies writing to remote process memory and allocating executable memory."

dump:
  primitives: [process_access, remote_memory_read, file_create]
  hints: "Memory dump = open process handle + read memory + write to file."

execute:
  primitives: [process_create]
  hints: "Generic execution. Check context for what is being executed."

spawn:
  primitives: [process_create]
  hints: "fork()+execve() on Linux. CreateProcess on Windows."

download:
  primitives: [network_connect, dns_query, file_create]
  hints: "Network connection + file write. DNS query if target is hostname."

exfiltrate:
  primitives: [file_read, network_connect, network_send]
  hints: "Read local data + send over network."

persist:
  primitives: [autostart_register]
  hints: "Generic persistence. Determine mechanism: registry, service, scheduled task, cron, etc."

escalate:
  primitives: [privilege_enable]
  hints: "Generic privilege escalation. Determine mechanism: exploit, token, setuid, UAC bypass, etc."

lateral:
  primitives: [network_connect, logon_session_create]
  hints: "Lateral movement. Determine protocol: SMB, WinRM, SSH, RDP, DCOM, WMI."

# Targets / objects
lsass:
  primitives: [process_access, remote_memory_read, credential_read]
  hints: "LSASS process. Access requires SeDebugPrivilege or SYSTEM. Contains cached credentials."

registry:
  primitives: [registry_read]
  hints: "Generic registry access. Determine operation: read, write, create, delete."

# Connectors / patterns
pipe:
  primitives: [pipe_create, stdio_pipe]
  hints: "Shell pipe (|) = implicit pipe_create + stdio_pipe between processes."

redirect:
  primitives: [file_create]
  hints: "Shell redirect (>) = file_create for output."

setuid:
  primitives: [setuid_exec, uid_gid_change]
  hints: "Setuid binary execution. Effective UID changes on execve()."

token:
  primitives: [token_impersonate]
  hints: "Token manipulation. Could be duplication, impersonation, or creation."
```

This file grows over time. When a verified decomposition reveals a keyword→primitive mapping not yet in the dictionary, add it.

### scaffold_prompt.txt

The LLM system prompt for Pass 2. Contains:

1. Role definition
1. Primitive vocabulary reference (loaded from vocabulary.yaml at runtime)
1. Step-by-step procedure (WHILE loop for chain, YES/NO checklist per action, cross-chain analysis)
1. Output format specification

The scaffold_prompt.txt is the SYSTEM prompt template, with placeholders `{vocabulary}` and `{seeds}` substituted at runtime.

Critical addition for Pass 2 — insert this after the vocabulary in the prompt:

```
PRE-IDENTIFIED SEED PRIMITIVES:
{seeds}

These seeds were identified by keyword analysis. They are a STARTING POINT only.
- Seeds may be WRONG. Remove any that don't apply after reasoning.
- Seeds are INCOMPLETE. Add all missing primitives you discover.
- Do NOT blindly accept seeds. Verify each one against the execution chain.
```

## Implementation Details

### pass1_lookup.py

```
Input:  abuse case string
Output: list of seed primitives + list of hints

Logic:
1. Tokenize abuse case (lowercase, split on whitespace and punctuation)
2. For each token, check keyword_map.yaml
3. Also check 2-word and 3-word ngrams (e.g., "dll injection", "pass the hash")
4. Collect all matched primitives (deduplicated)
5. Collect all hints from matched keywords
6. Return seeds + hints
```

No fuzzy matching. Exact keyword match only. Keep it simple and deterministic. Fuzzy matching leads to false seeds which mislead the LLM.

### pass2_reasoning.py

```
Input:  abuse case string, seed primitives, hints, vocabulary
Output: structured decomposition text

Logic:
1. Load scaffold_prompt.txt
2. Substitute {vocabulary} with contents of vocabulary.yaml
3. Substitute {seeds} with formatted seed primitives + hints
4. Send SYSTEM + USER context to external LLM
  - provider/model is user-selected
  - system: scaffold prompt with substitutions
  - user: abuse case text
5. Return response text
```

### output_formatter.py

Validates and cleans LLM output:

1. Check all emitted primitives exist in vocabulary.yaml — flag/remove any that don’t
1. Deduplicate primitive summary section
1. Ensure output follows expected format sections (EXECUTION CHAIN, CROSS-CHAIN ANALYSIS, PRIMITIVE SUMMARY)
1. If output is malformed, return raw output with warning

### library.py

Manages verified examples:

1. `save(abuse_case, output)` → write to `data/examples/` with timestamp filename
1. `search(abuse_case)` → simple keyword overlap search across example filenames/content, return best match if score > threshold
1. `update_keyword_map(new_keywords)` → append new keyword→primitive mappings to keyword_map.yaml

### decompose.py (main CLI)

```
Usage:
  python decompose.py "abuse case description"
  python decompose.py --interactive
  python decompose.py -f input.txt
  python decompose.py --model external-llm "abuse case"

Flow:
  1. Parse args
  2. Load vocabulary.yaml, keyword_map.yaml
  3. Run Pass 1: extract seeds from abuse case
  4. Print seeds for visibility: "Seeds: [process_create, setuid_exec, ...]"
  5. Run Pass 2: send to LLM with seeds
  6. Run output validation (check primitives against vocabulary)
  7. Display formatted output
  8. Prompt: "Save as verified example? (y/n)"
  9. If yes, save + prompt: "Add new keyword mappings? (y/n)"
```

## Coding Guidelines

- Python 3.9+ compatible (no `str | None` union syntax, use `Optional[str]`)
- Only external dependency: `pyyaml`
- Use `pyyaml` for YAML parsing (`pip install pyyaml`)
- All file paths relative to project root
- YAML files are the source of truth — no hardcoded primitives or keywords in Python code
- Keep functions small and single-purpose
- Print progress indicators for LLM calls (they take 30-120s)

## Testing

`tests/test_cases.yaml` contains abuse cases with expected minimum primitives:

```yaml
- abuse_case: "python script executed from bash shell spawning su"
  platform: linux
  must_include:
    - process_create
    - setuid_exec
    - uid_gid_change
    - pam_invoke
    - auth_log_event
  must_not_include:
    - registry_set
    - registry_create
    - amsi_event

- abuse_case: "rundll32 loading comsvcs.dll to dump LSASS memory"
  platform: windows
  must_include:
    - process_create
    - image_load
    - process_access
    - remote_memory_read
    - file_create
    - privilege_enable
  must_not_include:
    - pam_invoke
    - uid_gid_change
```

Run tests:

```bash
python -m pytest tests/ -v
```

Test checks: Pass 1 produces reasonable seeds. Pass 2 output contains all `must_include` primitives. No `must_not_include` primitives appear. All emitted primitives exist in vocabulary.yaml.

## Iteration Workflow

1. Run abuse case through tool
1. Review output — correct any errors manually
1. Save verified output to examples/
1. If new keyword→primitive mapping discovered, add to keyword_map.yaml
1. If new primitive needed, add to vocabulary.yaml (rare — vocabulary is stable)
1. Run test suite to check for regressions

## Model Configuration

Default label: `external-llm`

Use `--model` as a provider/session label or edit the default at top of `decompose.py`.

The tool itself does not call model APIs; it prints SYSTEM/USER context and accepts pasted Pass 2 output.