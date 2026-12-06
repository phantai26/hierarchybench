"""Structured-JSON calls through the Codex CLI (ChatGPT Plus) and Claude Code: used to GENERATE DATA and to GRADE.

Uses the same "clean" configuration as providers.call_codex_cli, but single-turn, without saving the session
(--ephemeral), and with the output forced to a JSON Schema (--output-schema).
"""
import json
import os
import shutil
import subprocess
import tempfile

import providers


def codex_json(prompt: str, schema: dict, model: str = "gpt-5.6-sol", effort: str | None = None,
               timeout: int = 900) -> dict:
    instr = providers.codex_instructions_file()
    with tempfile.TemporaryDirectory() as tmp:
        schema_path = os.path.join(tmp, "schema.json")
        out_path = os.path.join(tmp, "out.json")
        with open(schema_path, "w", encoding="utf-8") as f:
            json.dump(schema, f)
        exe = shutil.which("codex") or shutil.which("codex.cmd")
        cmd = [exe, "exec", "--ignore-user-config", "--skip-git-repo-check", "--ephemeral", "-s", "read-only",
               "-C", providers._CODEX_DIR, "-m", model,
               "-c", f'model_instructions_file="{instr.replace(os.sep, "/")}"',
               "--output-schema", schema_path, "-o", out_path]
        if effort:
            cmd += ["-c", f'model_reasoning_effort="{effort}"']
        for feat in providers._CODEX_DISABLE:
            cmd += ["--disable", feat]
        for kv in providers._CODEX_CONFIG:
            cmd += ["-c", kv]
        cmd.append("-")  # read the prompt from stdin (prompts are long)
        proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8", timeout=timeout)
        if not os.path.exists(out_path):
            raise RuntimeError(f"codex returned no result: {proc.stderr[-400:]}")
        with open(out_path, encoding="utf-8") as f:
            return json.loads(f.read())


def claude_json(prompt: str, schema: dict, model: str = "claude-sonnet-5-5", timeout: int = 900) -> dict:
    """Same as codex_json, but through Claude Code (Claude subscription): --json-schema, no saved session."""
    os.makedirs(providers._CLI_DIR, exist_ok=True)
    cmd = ["claude", "-p", "--output-format", "json", "--json-schema", json.dumps(schema),
           "--system-prompt", providers.CLI_SYSTEM_PROMPT, "--tools", "", "--strict-mcp-config",
           "--disable-slash-commands", "--no-session-persistence", "--model", model]
    proc = subprocess.run(cmd, input=prompt, cwd=providers._CLI_DIR, capture_output=True, text=True,
                          encoding="utf-8", timeout=timeout, shell=False)
    if proc.returncode != 0:
        raise RuntimeError(f"claude CLI error: {(proc.stderr or proc.stdout)[-400:]}")
    out = json.loads(proc.stdout.lstrip("﻿"))
    if out.get("is_error"):
        raise RuntimeError(f"claude CLI reported an error: {str(out.get('result'))[:300]}")
    if out.get("structured_output") is not None:
        return out["structured_output"]
    return json.loads(out["result"])


def strict_schema(properties: dict) -> dict:
    """Strict object schema (OpenAI structured outputs require additionalProperties=false and a full required list)."""
    return {"type": "object", "properties": properties, "required": list(properties),
            "additionalProperties": False}


if __name__ == "__main__":
    s = strict_schema({"word": {"type": "string"}})
    print(codex_json("Return the word OK in the field 'word'.", s, model="gpt-5.6-luna"))
