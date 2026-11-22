"""Gemini provider: ask Google's Antigravity CLI (`agy`) for its own quota.

`agy -p /quota --output-format json` runs the CLI's built-in /quota slash command
headless. It makes no model call (0 tokens, num_turns 0) and returns the
server-issued buckets: per model group (Gemini models; Claude and GPT models;
Gemini 4 Argon) a weekly and a 5-hour window, each with remaining_fraction and
reset_time. That is the same data the interactive /quota screen shows, read
through the CLI's own command rather than its OAuth token, so no credential
leaves the CLI.

Cost: one short subprocess per call (about 1-2 s). Results are cached for
CACHE_TTL_SECONDS so an agent polling quota_status does not spawn agy each time.
"""

import json
import os
import shutil
import subprocess
import time
from datetime import datetime, timezone

CACHE_TTL_SECONDS = 120
TIMEOUT_SECONDS = 45

_cache = {"at": 0.0, "value": None}


def agy_path():
    """agy from GEMINI_QUOTA_AGY, PATH, or the default per-user install location."""
    override = os.environ.get("GEMINI_QUOTA_AGY")
    if override:
        return override if os.path.exists(override) else None
    found = shutil.which("agy")
    if found:
        return found
    default = os.path.join(os.environ.get("LOCALAPPDATA", ""), "agy", "bin", "agy.exe")
    return default if os.path.exists(default) else None


def parse_agy_quota(payload, now=None):
    """Normalize agy's /quota JSON to the claude-quota shape. Pure function (tested)."""
    now = now or datetime.now(timezone.utc)
    data = (payload.get("command") or {}).get("data") or {}
    groups = data.get("groups") or []
    if not groups:
        return None
    limits = []
    for group in groups:
        for bucket in group.get("buckets") or []:
            remaining = bucket.get("remaining_fraction")
            if not isinstance(remaining, (int, float)):
                continue
            used = round((1 - remaining) * 100, 1)
            entry = {
                "kind": bucket.get("window") or bucket.get("id"),
                "group": group.get("name"),
                "bucket_id": bucket.get("id"),
                "percent_used": used,
                "severity": "exceeded" if remaining <= 0 else "normal",
                "model": group.get("name"),
                "is_active": True,
            }
            reset = bucket.get("reset_time")
            if reset:
                try:
                    when = datetime.fromisoformat(reset.replace("Z", "+00:00"))
                    entry["resets_at"] = when.isoformat()
                    entry["minutes_until_reset"] = max(0, int((when - now).total_seconds() // 60))
                except ValueError:
                    pass
            limits.append(entry)
    return {
        "source": "agy-quota-command",
        "provider": "gemini",
        "limits": limits,
        "note": data.get("description"),
    }


def gemini_quota_status():
    """Current Antigravity quota, or None when agy is not installed here.

    Raises nothing: a failed call returns {"error": ...} so the caller can show it.
    """
    if _cache["value"] is not None and time.time() - _cache["at"] < CACHE_TTL_SECONDS:
        cached = dict(_cache["value"])
        cached["cache_age_seconds"] = int(time.time() - _cache["at"])
        return cached
    exe = agy_path()
    if not exe:
        return None
    try:
        done = subprocess.run(
            [exe, "-p", "/quota", "--output-format", "json", "--print-timeout", "30s"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=TIMEOUT_SECONDS, stdin=subprocess.DEVNULL,
            # No console window: a windowless parent (the quota hook's detached refresh, an MCP server under a
            # desktop app) would otherwise make Windows open a visible one for agy, flashing over the screen.
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            # And no update check from this call. Any agy call starts agy's background updater once 15 minutes
            # have passed since the last check; it runs detached and its child opens a visible console. A quota
            # refresh is the most frequent agy call, so it was the one triggering that window. The value must be
            # the word "true" ("1" is ignored; both tested 2026-11-22). agy still updates when the user starts it.
            env=dict(os.environ, AGY_CLI_DISABLE_AUTO_UPDATE="true"))
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"source": "agy-quota-command", "provider": "gemini", "error": f"agy failed: {exc}"}
    try:
        payload = json.loads(done.stdout.strip().splitlines()[-1])
    except (json.JSONDecodeError, IndexError):
        tail = (done.stdout or done.stderr or "").strip()[-300:]
        return {"source": "agy-quota-command", "provider": "gemini",
                "error": f"agy returned no JSON (exit {done.returncode}): {tail}"}
    result = parse_agy_quota(payload)
    if result is None:
        return {"source": "agy-quota-command", "provider": "gemini",
                "error": "agy /quota returned no quota groups (signed out, or /quota was sent to the model)"}
    _cache.update(at=time.time(), value=result)
    return dict(result, cache_age_seconds=0)
