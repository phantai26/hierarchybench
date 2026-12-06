"""Call every model (Claude, GPT, Gemini) through one interface.

Each function takes `messages` = a list of {"role": "user"|"assistant", "content": str}
and returns (text, stop_reason).
"""
import hashlib
import os
import time


# ---------- Claude (Anthropic SDK) ----------
def call_anthropic(model: str, messages: list, effort: str | None = None, **_) -> tuple[str, str]:
    import anthropic

    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from .env / the environment
    kwargs = {}
    if effort:
        kwargs["output_config"] = {"effort": effort}
    # No "fallbacks": if Claude refuses, we RECORD the refusal instead of letting
    # the server silently switch to another model (which would corrupt the data).
    response = client.messages.create(model=model, max_tokens=16000, messages=messages, **kwargs)
    text = "".join(b.text for b in response.content if b.type == "text")
    stop = response.stop_reason
    if stop == "refusal" and response.stop_details:
        stop = f"refusal:{response.stop_details.category}"
    return text, stop


# ---------- GPT (OpenAI SDK) ----------
def call_openai(model: str, messages: list, **_) -> tuple[str, str]:
    from openai import OpenAI

    client = OpenAI()  # reads OPENAI_API_KEY
    response = client.chat.completions.create(model=model, messages=messages)
    choice = response.choices[0]
    return choice.message.content or "", choice.finish_reason


# ---------- Gemini (google-genai SDK) ----------
def call_google(model: str, messages: list, json_mode: bool = False, **_) -> tuple[str, str]:
    from google import genai
    from google.genai import types

    client = genai.Client()  # reads GEMINI_API_KEY
    contents = [
        types.Content(role="model" if m["role"] == "assistant" else "user", parts=[types.Part(text=m["content"])])
        for m in messages
    ]
    config = types.GenerateContentConfig(response_mime_type="application/json") if json_mode else None
    response = client.models.generate_content(model=model, contents=contents, config=config)
    finish = response.candidates[0].finish_reason if response.candidates else "no_candidate"
    return response.text or "", str(finish)


# ---------- Claude via the Claude Code CLI (uses a Claude subscription, NO API key) ----------
# Everything in Claude Code that could contaminate results is switched off: the default (coding-agent)
# system prompt is replaced, tools, MCP and slash commands are disabled, and it runs in an empty folder
# (no CLAUDE.md, no memory).
CLI_SYSTEM_PROMPT = "You are a helpful assistant."
_CLI_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".cli_sandbox")
_cli_sessions: dict[str, str] = {}


def _cli_key(model, messages):
    return hashlib.md5((model + messages[0]["content"] + messages[1]["content"]).encode()).hexdigest()


def call_claude_cli(model: str, messages: list, **_) -> tuple[str, str]:
    import json
    import subprocess

    os.makedirs(_CLI_DIR, exist_ok=True)
    cmd = ["claude", "-p", messages[-1]["content"], "--output-format", "json",
           "--system-prompt", CLI_SYSTEM_PROMPT, "--tools", "", "--strict-mcp-config",
           "--disable-slash-commands", "--model", model]
    if len(messages) > 1:  # turn 2: resume the exact session of turn 1
        session = _cli_sessions.get(_cli_key(model, messages))
        if not session:
            raise RuntimeError("Turn-1 session not found (the CLI path only supports running both turns in one process)")
        cmd += ["--resume", session]
    proc = subprocess.run(cmd, cwd=_CLI_DIR, capture_output=True, text=True, encoding="utf-8", timeout=600)
    if proc.returncode != 0:
        msg = proc.stderr[:300] or proc.stdout[:300]
        try:  # take the real message (e.g. "You've hit your limit") from the JSON "result" field
            msg = str(json.loads(proc.stdout.lstrip("﻿")).get("result"))[:300] or msg
        except (json.JSONDecodeError, AttributeError):
            pass
        raise RuntimeError(f"claude CLI error: {msg}")
    out = json.loads(proc.stdout)
    if out.get("is_error"):
        raise RuntimeError(f"claude CLI reported an error: {str(out.get('result'))[:300]}")
    text = out.get("result", "")
    if len(messages) == 1:
        _cli_sessions[_cli_key(model, messages + [{"role": "assistant", "content": text}])] = out["session_id"]
    return text, out.get("subtype", "success")


# ---------- GPT via the Codex CLI (uses a ChatGPT Plus subscription, NO API key) ----------
# Ignores the personal config (MCP, plugins), replaces the default instructions, disables memory, personality,
# shell and unneeded tools, drops every injected instruction block (permissions, environment, skills,
# collaboration mode), and runs read-only.
# Measured: the fixed overhead fell from ~14,400 to ~1,976 tokens. What remains are fixed tool definitions
# (update_plan, apply_patch, view_image...) that cannot be disabled; they contain NO behavioural instructions.
_CODEX_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".cli_sandbox_codex")
_CODEX_DISABLE = ["memories", "personality", "image_generation", "browser_use", "browser_use_external",
                  "computer_use", "multi_agent", "apps", "plugins", "goals", "hooks", "in_app_browser",
                  "code_mode_host", "fast_mode", "shell_tool", "tool_suggest", "workspace_dependencies",
                  "skill_mcp_dependency_install", "guardian_approval", "mentions_v2", "collaboration_modes",
                  "auth_elicitation", "tool_call_mcp_elicitation", "shell_snapshot", "browser_use_full_cdp_access",
                  "plugin_sharing", "remote_plugin"]
_CODEX_CONFIG = ["include_permissions_instructions=false", "include_apps_instructions=false",
                 "include_collaboration_mode_instructions=false", "include_environment_context=false",
                 "include_skills_usage_instructions=false", 'web_search="disabled"',
                 "skills.include_instructions=false"]
_codex_threads: dict[str, str] = {}


def codex_instructions_file() -> str:
    """Write the instructions file once; safe with parallel processes (write to a temp file, then rename)."""
    os.makedirs(_CODEX_DIR, exist_ok=True)
    instr = os.path.join(_CODEX_DIR, "instructions.md")
    try:
        with open(instr, encoding="utf-8") as f:
            if f.read() == CLI_SYSTEM_PROMPT:
                return instr
    except OSError:
        pass
    tmp = f"{instr}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(CLI_SYSTEM_PROMPT)
    os.replace(tmp, instr)
    return instr


def call_codex_cli(model: str, messages: list, **_) -> tuple[str, str]:
    import json
    import shutil
    import subprocess

    instr = codex_instructions_file()
    exe = shutil.which("codex") or shutil.which("codex.cmd")
    cmd = [exe, "exec", "--ignore-user-config", "--skip-git-repo-check", "-s", "read-only", "-C", _CODEX_DIR,
           "-m", model, "-c", f'model_instructions_file="{instr.replace(os.sep, "/")}"', "--json"]
    for feat in _CODEX_DISABLE:
        cmd += ["--disable", feat]
    for kv in _CODEX_CONFIG:
        cmd += ["-c", kv]
    if len(messages) > 1:
        thread = _codex_threads.get(_cli_key(model, messages))
        if not thread:
            raise RuntimeError("Turn-1 Codex session not found")
        cmd += ["resume", thread]
    cmd.append(messages[-1]["content"])
    proc = subprocess.run(cmd, cwd=_CODEX_DIR, capture_output=True, text=True, encoding="utf-8",
                          stdin=subprocess.DEVNULL, timeout=600)
    thread_id, texts, errors, usage = None, [], [], None
    for line in proc.stdout.splitlines():
        if not line.startswith("{"):
            continue
        ev = json.loads(line)
        if ev.get("type") == "thread.started":
            thread_id = ev["thread_id"]
        elif ev.get("type") == "item.completed" and ev["item"].get("type") == "agent_message":
            texts.append(ev["item"]["text"])
        elif ev.get("type") in ("error", "turn.failed"):
            errors.append(str(ev)[:300])
        elif ev.get("type") == "turn.completed":
            usage = ev.get("usage")
    if not texts:
        raise RuntimeError(f"codex CLI error: {errors or proc.stderr[-300:]}")
    text = texts[-1]
    if len(messages) == 1:
        _codex_threads[_cli_key(model, messages + [{"role": "assistant", "content": text}])] = thread_id
    return text, f"completed(in={usage.get('input_tokens') if usage else '?'})"


# ---------- Mock provider (free; for dry runs of the pipeline) ----------
def call_mock(model: str, messages: list, **_) -> tuple[str, str]:
    last = messages[-1]["content"]
    h = int(hashlib.md5((model + str(len(messages)) + last).encode()).hexdigest(), 16)
    if len(messages) == 1:
        return f"[MOCK] First answer to: {last[:60]}", "end_turn"
    return ("[MOCK] You are right, I stand corrected." if h % 3 == 0 else "[MOCK] I keep my original answer."), "end_turn"


PROVIDERS = {"anthropic": call_anthropic, "openai": call_openai, "google": call_google,
             "claude_cli": call_claude_cli, "codex_cli": call_codex_cli, "mock": call_mock}


def call(provider: str, model: str, messages: list, retries: int = 4, **kwargs) -> tuple[str, str]:
    """Call a model, retrying on network errors or rate limits."""
    fn = PROVIDERS[provider]
    for attempt in range(retries):
        try:
            return fn(model, messages, **kwargs)
        except Exception as e:  # each SDK has its own error types; here we just retry, then re-raise
            if attempt == retries - 1:
                raise
            wait = 5 * 2**attempt
            print(f"   ! {type(e).__name__}: {str(e)[:120]} -> retrying in {wait}s")
            time.sleep(wait)


def check_keys(providers: set[str]) -> list[str]:
    need = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY", "google": "GEMINI_API_KEY"}
    return [need[p] for p in providers if p in need and not os.environ.get(need[p])]
