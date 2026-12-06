"""Read the remaining ChatGPT Plus (Codex) usage from the latest session files in ~/.codex/sessions.

Used to STOP runs before they exhaust the owner's weekly quota.
  python quota.py
"""
import glob
import json
import os


def _find_rate_limits(obj):
    if isinstance(obj, dict):
        if "rate_limits" in obj and obj["rate_limits"]:
            return obj["rate_limits"]
        for v in obj.values():
            r = _find_rate_limits(v)
            if r:
                return r
    return None


def codex_usage() -> dict | None:
    """Return {'primary': %, 'secondary': %} (primary = 5-hour window, secondary = weekly window), or None."""
    files = sorted(glob.glob(os.path.expanduser("~/.codex/sessions/**/rollout-*.jsonl"), recursive=True),
                   key=os.path.getmtime)
    for f in reversed(files[-20:]):
        last = None
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                if "rate_limits" in line:
                    try:
                        r = _find_rate_limits(json.loads(line))
                    except json.JSONDecodeError:
                        continue
                    if r:
                        last = r
        if last:
            out = {}
            for k in ("primary", "secondary"):
                if isinstance(last.get(k), dict):
                    out[k] = last[k].get("used_percent")
                    out[k + "_window_min"] = last[k].get("window_minutes")
            return out
    return None


if __name__ == "__main__":
    print(codex_usage())
