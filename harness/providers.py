"""Provider adapter: single entrypoint over LiteLLM's unified interface, with
cost tracking.

Requires `litellm` (see harness/.venv, `python3 -m venv .venv && .venv/bin/pip
install litellm`, or `pip3 install --user litellm` if you'd rather skip the
venv). Reads OPENAI_API_KEY / ANTHROPIC_API_KEY / GEMINI_API_KEY /
FIREWORKS_API_KEY (or FIREWORKS_AI_API_KEY) from the environment; LiteLLM
picks these up itself via its provider prefix convention.
"""
import os
import time

import litellm

litellm.suppress_debug_info = True
litellm.telemetry = False
litellm.drop_params = True  # some providers reject params others accept

TIMEOUT = 120

# Fireworks: LiteLLM wants FIREWORKS_AI_API_KEY; our .env may only set
# FIREWORKS_API_KEY. Bridge it so `fireworks_ai/...` model strings work
# without editing the shared .env.
if os.environ.get("FIREWORKS_API_KEY") and not os.environ.get("FIREWORKS_AI_API_KEY"):
    os.environ["FIREWORKS_AI_API_KEY"] = os.environ["FIREWORKS_API_KEY"]

# alias -> LiteLLM model string. Pilot-002 roster: latest generation, cheapest
# viable tier per family, plus a couple of flagships for the price-vs-slop
# chart. All seven were smoke-tested (1-token calls) against the live APIs
# and against litellm.completion_cost() before this file was used for a real
# run, see the deliverable report for the results.
MODELS = {
    "gpt-5.6-sol":            "gpt-5.6-sol",
    "gpt-5.4-mini":           "gpt-5.4-mini",
    "claude-sonnet-5":        "anthropic/claude-sonnet-5",
    "gemini-3.5-flash":       "gemini/gemini-3.5-flash",
    "gemini-3.1-pro-preview": "gemini/gemini-3.1-pro-preview",
    "deepseek-v4-pro":        "fireworks_ai/accounts/fireworks/models/deepseek-v4-pro",
    "kimi-k2p6":              "fireworks_ai/accounts/fireworks/models/kimi-k2p6",
    # Roster expansion (2026-07-14): the original roster benchmarked Anthropic's
    # WORKHORSE (sonnet-5) rather than its flagship, used a previous-generation
    # OpenAI cheap tier, and omitted GLM. Fixed here. Grok/Qwen still need an
    # OpenRouter or xAI key.
    "claude-fable-5":   "anthropic/claude-fable-5",      # Anthropic FLAGSHIP, #1 Arena creative writing
    "claude-haiku-4-5": "anthropic/claude-haiku-4-5",    # Anthropic cheap tier
    "gpt-5.6-luna":     "gpt-5.6-luna",                  # OpenAI cheap tier, SAME generation as sol
    "glm-5.2":          "fireworks_ai/accounts/fireworks/models/glm-5p2",  # best open model per community
    "claude-opus-4-8":  "anthropic/claude-opus-4-8",     # Anthropic Opus-tier default, completes the ladder
    "gpt-5.6-terra":    "gpt-5.6-terra",                 # OpenAI middle tier, completes sol/terra/luna
    "muse-spark-1.1":   "openai/muse-spark-1.1",         # Meta flagship (OpenAI-compatible custom endpoint)
    "grok-4.5":         "xai/grok-4.5",                  # xAI flagship
    "qwen3.7-max":      "openrouter/qwen/qwen3.7-max",    # Alibaba flagship (proprietary API, safe via OpenRouter)
    "mistral-large":    "openrouter/mistralai/mistral-large-2512",  # Mistral EU flank
    "minimax-m3":       "openrouter/minimax/minimax-m3",  # MiniMax
    # Roster refresh (2026-07-31): four launches since the 2026-07-14 freeze. Two are direct
    # successors to models in the board's top 4, which is the whole franchise argument (slop is
    # a model-VERSION property, not a lab property, so only per-release reruns catch it).
    "claude-opus-5":    "anthropic/claude-opus-5",             # Anthropic flagship, 2026-07-24
    "kimi-k3":          "openrouter/moonshotai/kimi-k3",       # 2026-07-16, succeeds board-cleanest k2.6
    "gemini-3.6-flash": "gemini/gemini-3.6-flash",             # 2026-07-21, succeeds 3.5-flash
    "qwen3.7-flash":    "openrouter/qwen/qwen3.7-flash",       # 2026-07-27, cheap sibling of the Elo leader
    # Roster refresh (2026-09-09): seven direct successors + three cheap refreshes shipped
    # since the 2026-07-31 freeze. Every earlier model STAYS on the board (per-version history
    # is the franchise). All ten smoke-tested with a 1-call probe before being added.
    "gpt-6-astra":          "gpt-6-astra",                                # OpenAI flagship, 2026-08-27 (needs max_completion_tokens)
    "claude-fable-5.1":     "anthropic/claude-fable-5-1",                 # 2026-08-28, succeeds Fable 5
    "gemini-3.8-flash":     "gemini/gemini-3.8-flash",                    # 2026-09-02, succeeds 3.6-flash
    "gemini-3.7-flash":     "gemini/gemini-3.7-flash",                    # 2026-08-13, fills the Google ladder
    "qwen3.8-max":          "openrouter/qwen/qwen3.8-max-0902",           # 2026-09-03, succeeds the Elo leader
    "qwen3.8-flash":        "openrouter/qwen/qwen3.8-flash",              # 2026-08-26
    "muse-spark-1.3":       "openai/muse-spark-1.3",                      # 2026-09-02, Meta direct endpoint (OpenRouter copy is 18+ gated)
    # grok-4.6 started on xai/ direct; the xAI team hit its monthly spend cap after 86 outputs
    # (full-007), so the remaining 1,034 were generated through OpenRouter's x-ai/ route, which
    # is served by xAI itself at the same list price. Same model, same default reasoning.
    "grok-4.6":             "openrouter/x-ai/grok-4.6",                   # 2026-08-12, succeeds Grok 4.5
    "glm-5.3":              "openrouter/z-ai/glm-5.3",                    # 2026-08-18, succeeds GLM-5.2 (not on Fireworks yet)
    "deepseek-v4-pro-0813": "openrouter/deepseek/deepseek-v4-pro-0813",   # 2026-08-12, dated refresh of V4 Pro
    # Roster refresh (2026-09-10): the day-after release, the Pro tier that did not fit the
    # first batch, and five labs with zero prior coverage. Cap raised $300 -> $350 for this.
    # sakana/sakana-namazu is blocked by an OpenRouter account guardrail ("0 endpoints
    # available matching your guardrail") and was skipped.
    "deepseek-v4.1-flash":    "openrouter/deepseek/deepseek-v4.1-flash",        # 2026-09-09
    "gpt-6-astra-pro":        "openrouter/openai/gpt-6-astra-pro",              # 2026-09-04, OpenRouter-only (not on api.openai.com)
    "hy4-preview":            "openrouter/tencent/hy4-preview",                 # 2026-08-27, Tencent
    "inkling-small":          "openrouter/thinkingmachines/inkling-small",      # 2026-07-30, Thinking Machines
    "seed-2.1-turbo":         "openrouter/bytedance-seed/seed-2-1-turbo",       # 2026-08-12, ByteDance
    "mercury-2.5":            "openrouter/inception/mercury-2.5",               # 2026-09-08, Inception (diffusion LM)
    "nemotron-3.5-lightning": "openrouter/nvidia/nemotron-3.5-lightning",       # 2026-08-11, Nvidia
    # Roster refresh 2026-10-22: every flagship/point release since 9/10. Cap raised $350 -> $550.
    "gemini-4-argon":           "openrouter/google/gemini-4-argon",  # 2026-10-13
    "gpt-6.1-sol":              "openrouter/openai/gpt-6.1-sol",  # 2026-09-29
    "gpt-6.1-sol-pro":          "openrouter/openai/gpt-6.1-sol-pro",  # 2026-09-29
    "gpt-6-sol":                "openrouter/openai/gpt-6-sol",  # 2026-09-22
    "gpt-6-sol-pro":            "openrouter/openai/gpt-6-sol-pro",  # 2026-09-22
    "gpt-6-luna":               "openrouter/openai/gpt-6-luna",  # 2026-09-22
    "gpt-6-luna-pro":           "openrouter/openai/gpt-6-luna-pro",  # 2026-09-22
    "claude-opus-5.5":          "openrouter/anthropic/claude-opus-5.5",  # 2026-09-22
    "claude-sonnet-5.5":        "openrouter/anthropic/claude-sonnet-5.5",  # 2026-09-28
    "claude-haiku-5.5":         "openrouter/anthropic/claude-haiku-5.5",  # 2026-10-07
    "grok-4.7":                 "openrouter/x-ai/grok-4.7",  # 2026-09-21
    "mistral-large-4":          "openrouter/mistralai/mistral-large-4-0",  # 2026-10-06
    "muse-wonder":              "openrouter/meta/muse-wonder",  # 2026-10-12
    "muse-spark-open":          "openrouter/meta/muse-spark-open",  # 2026-10-15
    "glm-5.3-prime":            "openrouter/z-ai/glm-5.3-prime",  # 2026-09-23
    "qwen3.8-max-prime":        "openrouter/qwen/qwen3.8-max-prime",  # 2026-09-23
    "deepseek-v4.1-flash-1017": "openrouter/deepseek/deepseek-v4.1-flash-1017",  # 2026-10-17
    "minimax-m3.1-flash":       "openrouter/minimax/minimax-m3.1-flash",  # 2026-10-18
    "mercury-3":                "openrouter/inception/mercury-3",  # 2026-10-16
    # Roster refresh 2026-11-15 (third batch). Cap raised $550 -> $750. Anthropic/Gemini/OpenAI
    # direct keys are not in the env, so everything goes through OpenRouter like the 10-22 batch.
    "qwen4-max":                "openrouter/qwen/qwen4-max",  # 2026-11-16
    "gemini-4-carbon":          "openrouter/google/gemini-4-carbon",
    "gemini-4-hydrogen":        "openrouter/google/gemini-4-hydrogen",
    "claude-fable-5.2":         "openrouter/anthropic/claude-fable-5.2",
    "kimi-k3.1-pro":            "openrouter/moonshotai/kimi-k3.1-pro",
    "gpt-6.1-terra":            "openrouter/openai/gpt-6.1-terra",
    "hy4":                      "openrouter/tencent/hy4",
    "inkling-2-small":          "openrouter/thinkingmachines/inkling-2-small",
    "muse-ember":               "openrouter/meta/muse-ember",
    "particle-1":               "openrouter/particle-ai/particle-1",
    "nex-n2.6":                 "openrouter/nex-agi/nex-n2.6",
    "motif-3":                  "openrouter/motif-technologies/motif-3",
    # Roster refresh 2026-11-29 (fourth batch), all via OpenRouter.
    "gpt-6.2-sol": "openrouter/openai/gpt-6.2-sol",
    "gpt-6.2-sol-pro": "openrouter/openai/gpt-6.2-sol-pro",
    "gpt-6.2-astra": "openrouter/openai/gpt-6.2-astra",
    "gpt-6.2-astra-pro": "openrouter/openai/gpt-6.2-astra-pro",
    "gpt-6.1-terra-pro": "openrouter/openai/gpt-6.1-terra-pro",
    "gemini-4-neon": "openrouter/google/gemini-4-neon",
    "inkling-2-mini": "openrouter/thinkingmachines/inkling-2-mini",
    "hy4-flash": "openrouter/tencent/hy4-flash",
    "mimo-v2.6-flash": "openrouter/xiaomi/mimo-v2.6-flash-mopd",
    "solar-pro-4": "openrouter/upstage/solar-pro-4-contributor",
    "solar-mini-4.5": "openrouter/upstage/solar-mini-4-5",
    "inkling": "openrouter/thinkingmachines/inkling",  # 2026-07-17 flagship, never added before
    # Slashy's own writing model (disclosed on the site). Public OpenAI-compatible API, personal key
    # from labs.slashy.com/keys in SLASHY_API_KEY. Server-side default sampler (temp 1.0, min_p 0.1).
    "step-5": "openrouter/stepfun/step-5",  # 2026-11-30 addition
    "beam-1.0": "openrouter/reflection/beam-1.0-501b-a23b",  # 2026-11-30 addition
    "nemotron-3.5-super": "openrouter/nvidia/nemotron-3.5-super-vl",  # 2026-11-30 addition
    "ling-3.2-flash": "openrouter/inclusionai/ling-3.2-flash",  # 2026-11-30 addition
    "echo": "openai/echo",
    # Egoist Machines' Ink, called through its prompt-writing endpoint (POST /api/v1/writes) like any
    # other model. Writes take only a `prompt` (no system role), so the scaffold is prepended to the brief.
    # Key in INK_API_KEY (issued to Slashy by Egoist for this benchmark; words are not billed to us).
    "ink": "ink/writes",
    # StealthGPT's word-billed Writer API. Uses the same scaffold + brief as Ink.
    "stealthgpt-super": "stealthgpt/super",
}

# Per-alias extra kwargs for models on custom (non-standard) endpoints. The key
# is read from the environment at call time, NEVER hardcoded here (this file is
# committed). Set META_SPARK_API_KEY in the shell before running.
EXTRA = {
    "echo": lambda: {
        "api_base": "https://api.slashy.com/v1",
        "api_key": os.environ["SLASHY_API_KEY"],
    },
    "muse-spark-1.1": lambda: {
        "api_base": "https://api.meta.ai/v1",
        "api_key": os.environ.get("META_SPARK_API_KEY", ""),
    },
    "muse-spark-1.3": lambda: {
        "api_base": "https://api.meta.ai/v1",
        "api_key": os.environ.get("META_SPARK_API_KEY", ""),
    },
}

# Manual fallback prices, $ per 1M tokens (input, output). ONLY used when
# litellm.completion_cost() raises or comes back falsy (0/None) for a given
# response, brand-new model IDs sometimes aren't in LiteLLM's bundled price
# map yet. Values below are each provider's published list price as of
# 2026-07-13; verified they are NOT needed for pilot-002 (all seven model
# strings above resolved via LiteLLM's own price map in the pre-flight smoke
# test, this table exists as a safety net for whichever family drifts out
# of LiteLLM's map next, or a future roster swap).
PRICES = {
    "gpt-5.6-sol":            (5.00, 30.00),   # openai.com/api/pricing
    "gpt-5.4-mini":           (0.75, 4.50),    # openai.com/api/pricing
    "claude-sonnet-5":        (2.00, 10.00),   # anthropic.com/pricing, <=200k ctx tier
    "gemini-3.5-flash":       (1.50, 9.00),    # ai.google.dev/pricing/gemini-3
    "gemini-3.1-pro-preview": (2.00, 12.00),   # ai.google.dev/pricing, <=200k ctx tier
    "deepseek-v4-pro":        (1.74, 3.48),    # fireworks.ai serverless pricing
    "kimi-k2p6":              (0.95, 4.00),    # fireworks.ai serverless pricing
    # Roster additions 2026-07-14, prices verified online:
    "grok-4.5":               (2.00, 6.00),    # x.ai/api, verified 2026-07-14
    "muse-spark-1.1":         (1.25, 4.25),    # aiweekly.co, verified 2026-07-14; reasoning tokens billed at output rate
    "claude-fable-5":         (10.00, 50.00),  # anthropic.com/pricing
    "claude-opus-4-8":        (5.00, 25.00),   # anthropic.com/pricing
    "claude-haiku-4-5":       (1.00, 5.00),    # anthropic.com/pricing
    "gpt-5.6-luna":           (1.00, 6.00),    # openai.com/api/pricing
    "gpt-5.6-terra":          (2.50, 15.00),   # openai.com/api/pricing
    "glm-5.2":                (1.40, 4.40),    # z.ai / fireworks
    "qwen3.7-max":            (2.50, 7.50),    # alibaba list (promo 1.25/3.75); conservative list used
    "minimax-m3":             (0.30, 1.20),    # openrouter
    "mistral-large":          (2.00, 6.00),    # openrouter mistral-large-2512 (Mistral Large tier)
    # Roster additions 2026-07-31, prices read off the live provider/OpenRouter model endpoints:
    "claude-opus-5":          (5.00, 25.00),   # anthropic.com/pricing
    "kimi-k3":                (3.00, 15.00),   # openrouter moonshotai/kimi-k3
    "gemini-3.6-flash":       (1.50, 7.50),    # ai.google.dev/pricing
    "qwen3.7-flash":          (0.03, 0.13),    # openrouter qwen/qwen3.7-flash
    # Roster additions 2026-09-09, prices read off the live provider/OpenRouter endpoints:
    "gpt-6-astra":            (10.00, 50.00),  # openrouter openai/gpt-6-astra
    "claude-fable-5.1":       (10.00, 50.00),  # openrouter anthropic/claude-fable-5.1
    "gemini-3.8-flash":       (0.75, 3.75),    # openrouter google/gemini-3.8-flash
    "gemini-3.7-flash":       (0.75, 3.75),    # openrouter google/gemini-3.7-flash
    "qwen3.8-max":            (2.00, 6.00),    # openrouter qwen/qwen3.8-max-0902
    "qwen3.8-flash":          (0.15, 0.47),    # openrouter qwen/qwen3.8-flash
    "muse-spark-1.3":         (1.25, 4.25),    # openrouter meta/muse-spark-1.3
    "grok-4.6":               (2.00, 6.00),    # openrouter x-ai/grok-4.6
    "glm-5.3":                (1.40, 4.40),    # openrouter z-ai/glm-5.3
    "deepseek-v4-pro-0813":   (0.58, 1.74),    # openrouter deepseek/deepseek-v4-pro-0813
    # 2026-09-10 additions, prices off openrouter.ai/api/v1/models:
    "deepseek-v4.1-flash":    (0.15, 0.60),
    "gpt-6-astra-pro":        (10.00, 50.00),
    "hy4-preview":            (0.83, 2.50),
    "inkling-small":          (0.45, 1.20),
    "seed-2.1-turbo":         (0.50, 2.50),
    "mercury-2.5":            (0.04, 0.15),
    "nemotron-3.5-lightning": (0.08, 0.20),
    # 2026-10-22 additions, prices off openrouter.ai/api/v1/models:
    "gemini-4-argon":          (2.00, 10.00),
    "gpt-6.1-sol":             (2.00, 10.00),
    "gpt-6.1-sol-pro":         (2.00, 10.00),
    "gpt-6-sol":               (2.00, 10.00),
    "gpt-6-sol-pro":           (2.00, 10.00),
    "gpt-6-luna":              (0.10, 0.50),
    "gpt-6-luna-pro":          (0.10, 0.50),
    "claude-opus-5.5":         (4.00, 20.00),
    "claude-sonnet-5.5":       (2.00, 10.00),
    "claude-haiku-5.5":        (0.10, 0.50),
    "grok-4.7":                (2.00, 6.00),
    "mistral-large-4":         (1.36, 4.18),
    "muse-wonder":             (4.00, 20.00),
    "muse-spark-open":         (1.25, 4.25),
    "glm-5.3-prime":           (2.80, 8.80),
    "qwen3.8-max-prime":       (4.00, 12.00),
    "deepseek-v4.1-flash-1017": (0.30, 1.20),
    "minimax-m3.1-flash":      (0.15, 0.60),
    "mercury-3":               (0.10, 0.35),
    # 2026-11-15 additions, prices off openrouter.ai/api/v1/models:
    "qwen4-max":               (1.50, 4.50),
    "gemini-4-carbon":         (2.00, 10.00),
    "gemini-4-hydrogen":       (1.50, 7.50),
    "claude-fable-5.2":        (8.00, 40.00),
    "kimi-k3.1-pro":           (2.30, 11.50),
    "gpt-6.1-terra":           (1.00, 5.00),
    "hy4":                     (0.417, 1.2505),
    "inkling-2-small":         (0.30, 1.00),
    "muse-ember":              (0.10, 0.50),
    "particle-1":              (0.06, 0.50),
    "nex-n2.6":                (0.12, 0.40),
    "motif-3":                 (0.30, 1.20),
    # 2026-11-29 additions, prices off openrouter.ai/api/v1/models:
    "gpt-6.2-sol": (2.0, 10.0),
    "gpt-6.2-sol-pro": (2.0, 10.0),
    "gpt-6.2-astra": (8.0, 40.0),
    "gpt-6.2-astra-pro": (8.0, 40.0),
    "gpt-6.1-terra-pro": (1.0, 5.0),
    "gemini-4-neon": (3.0, 15.0),
    "inkling-2-mini": (0.06, 0.24),
    "hy4-flash": (0.035, 0.1405),
    "mimo-v2.6-flash": (0.5, 1.0),
    "solar-pro-4": (0.09, 0.36),
    "solar-mini-4.5": (0.01, 0.04),
    "inkling": (1.00, 4.05),
    "step-5": (1.0, 2.7),
    "beam-1.0": (0.3, 1.0),
    "nemotron-3.5-super": (0.15, 0.45),
    "ling-3.2-flash": (0.3, 0.9),
    "echo": (1.00, 2.50),  # labs.slashy.com list price
}


def _manual_cost(alias, prompt_tokens, completion_tokens):
    """Fallback $ cost from the PRICES table. Returns None (never a guess) if
    the alias isn't in the table."""
    prices = PRICES.get(alias)
    if not prices or prompt_tokens is None or completion_tokens is None:
        return None
    in_price, out_price = prices
    return (prompt_tokens * in_price + completion_tokens * out_price) / 1_000_000


# Models that are wired up but not yet on the published board. generate.py leaves them
# out of default runs, so a plain full run can't silently add one and shift everyone's
# normalization. Remove an alias from here once it's published.
OPT_IN = {"ink", "stealthgpt-super"}

INK_BASE = "https://ink.ego.ist"


def _ink_generate(system, user):
    """Ink's async writes API: POST, then poll the Location URL until a terminal status."""
    import json, uuid, urllib.request, urllib.error
    key = os.environ["INK_API_KEY"]
    hdr = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}

    def req(method, url, body=None, extra=None):
        r = urllib.request.Request(url, method=method, headers={**hdr, **(extra or {})},
                                   data=json.dumps(body).encode() if body is not None else None)
        for attempt in range(6):
            try:
                with urllib.request.urlopen(r, timeout=TIMEOUT) as resp:
                    return resp.status, dict(resp.headers), json.loads(resp.read() or b"{}")
            except urllib.error.HTTPError as e:
                if e.code == 429 or e.code >= 500:
                    time.sleep(float(e.headers.get("Retry-After") or 2 ** attempt))
                    continue
                raise RuntimeError(f"ink HTTP {e.code}: {e.read()[:300]!r}")
        raise RuntimeError("ink: retries exhausted")

    t0 = time.time()
    status, headers, job = req("POST", INK_BASE + "/api/v1/writes",
                               {"prompt": f"{system}\n\n{user}"}, {"Idempotency-Key": str(uuid.uuid4())})
    loc = headers.get("Location") or headers.get("location") or f"/api/v1/writes/{job.get('id')}"
    url = loc if loc.startswith("http") else INK_BASE + loc
    deadline = t0 + 15 * 60
    while job.get("status") in (None, "queued", "rewriting", "writing", "validating", "starting"):
        if time.time() > deadline:
            raise RuntimeError("ink job timed out")
        time.sleep(2 if job.get("status") in (None, "queued", "starting") else 1)
        _, _, job = req("GET", url)
    if job.get("status") not in ("completed", "completed_with_warnings", "needs_review"):
        raise RuntimeError(f"ink job {job.get('status')}: {job.get('error')}")
    usage = {
        "prompt_tokens": None, "completion_tokens": None, "reasoning_tokens": None,
        "cost_usd": 0.0, "cost_estimated": True, "model_id": MODELS["ink"],
        "latency_s": round(time.time() - t0, 3), "retried_8k": False,
        "ink_status": job.get("status"), "charged_words": job.get("charged_words"),
        "input_words": job.get("input_words"),
    }
    return (job.get("output") or "").strip(), usage


def _stealthgpt_generate(system, user):
    """Super Writer at service defaults. Published pricing is per word, not token."""
    import json
    import urllib.error
    import urllib.request

    key = os.environ.get("STEALTHGPT_API_KEY", "").strip()
    if not key:
        raise RuntimeError("STEALTHGPT_API_KEY is not set")

    class NoRedirects(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None  # Do not forward the credential to a redirected URL.

    prompt = f"{system}\n\n{user}"
    payload = {"prompt": prompt, "model": "super", "rephrase": False,
               "writingMode": "default", "qualityMode": "quality", "outputFormat": "text"}
    opener = urllib.request.build_opener(NoRedirects())
    start = time.monotonic()
    for attempt in range(3):
        request = urllib.request.Request(
            "https://www.stealthgpt.ai/api/stealthify",
            data=json.dumps(payload).encode(), method="POST",
            headers={"api-token": key, "Content-Type": "application/json"})
        try:
            with opener.open(request, timeout=TIMEOUT) as response:
                body = json.loads(response.read())
            break
        except urllib.error.HTTPError as exc:
            if (exc.code == 429 or 500 <= exc.code <= 599) and attempt < 2:
                try:
                    delay = float(exc.headers.get("Retry-After", ""))
                except (TypeError, ValueError, AttributeError):
                    delay = 2 ** attempt
                exc.close()
                time.sleep(max(0, delay))
                continue
            # Response bodies and request headers may contain credentials. Keep errors generic.
            exc.close()
            raise RuntimeError(f"stealthgpt-super HTTP {exc.code}") from None
        except (TimeoutError, urllib.error.URLError):
            raise RuntimeError("stealthgpt-super request timed out or could not connect") from None
        except (ValueError, TypeError):
            raise RuntimeError("stealthgpt-super returned invalid JSON") from None

    text = body.get("result") if isinstance(body, dict) else None
    if not isinstance(text, str) or not text.strip():
        raise RuntimeError("stealthgpt-super returned no nonempty result text")
    # $0.05 per 100 input + output words. This is a retail usage estimate even
    # when the benchmark key is free. Do not fabricate per-token PRICES.
    input_words, output_words = len(prompt.split()), len(text.split())
    usage = {
        "prompt_tokens": None, "completion_tokens": None, "reasoning_tokens": None,
        "cost_usd": (input_words + output_words) * 0.0005,
        "cost_estimated": True, "cost_basis": "Retail input + output word estimate",
        "model_id": MODELS["stealthgpt-super"],
        "latency_s": round(time.monotonic() - start, 3), "retried_8k": False,
        "input_words": input_words, "output_words": output_words,
        "billing_mode": body.get("billingMode"), "service_words_spent": body.get("wordsSpent"),
        "metered_charged_credits": body.get("meteredChargedCredits"),
    }
    return text, usage


def generate(alias, system, user, max_tokens=4000):
    """Call `alias` via LiteLLM. Returns (text, usage_dict) where usage_dict has:
    prompt_tokens, completion_tokens, reasoning_tokens (None if not reported),
    cost_usd (None if genuinely unknown), cost_estimated (bool, True if
    cost_usd came from the manual PRICES fallback rather than LiteLLM's own
    price map), model_id, latency_s, retried_8k (bool).
    """
    if alias == "ink":
        return _ink_generate(system, user)
    if alias == "stealthgpt-super":
        return _stealthgpt_generate(system, user)
    model_id = MODELS[alias]
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]

    extra = EXTRA[alias]() if alias in EXTRA else {}

    def call(mt):
        t0 = time.time()
        # gpt-6 rejects `max_tokens` outright (400: use max_completion_tokens) and
        # LiteLLM does not auto-map it for that family yet.
        tok = {"max_completion_tokens": mt} if model_id.startswith("gpt-6") else {"max_tokens": mt}
        resp = litellm.completion(
            model=model_id, messages=messages, timeout=TIMEOUT, **tok, **extra,
        )
        return resp, time.time() - t0

    resp, latency_s = call(max_tokens)
    text = resp.choices[0].message.content or ""
    retried_8k = False

    # Reasoning models (gpt-5.x, gemini-3.x) can burn the whole max_tokens
    # budget on hidden reasoning tokens and return empty visible text. One
    # retry at double the budget before giving up.
    if not text.strip() and max_tokens < 8000:
        resp2, latency2 = call(8000)
        text2 = resp2.choices[0].message.content or ""
        retried_8k = True
        resp, latency_s, text = resp2, latency_s + latency2, text2

    usage = resp.usage
    prompt_tokens = getattr(usage, "prompt_tokens", None)
    completion_tokens = getattr(usage, "completion_tokens", None)
    reasoning_tokens = None
    ctd = getattr(usage, "completion_tokens_details", None)
    if ctd is not None:
        reasoning_tokens = getattr(ctd, "reasoning_tokens", None)

    cost_usd, cost_estimated = None, False
    try:
        c = litellm.completion_cost(completion_response=resp)
        if c:
            cost_usd = float(c)
        else:
            raise ValueError("litellm.completion_cost returned falsy (0/None)")
    except Exception:
        manual = _manual_cost(alias, prompt_tokens, completion_tokens)
        if manual is not None:
            cost_usd, cost_estimated = manual, True
        # else: cost stays None. Never silently report a wrong number.

    usage_dict = {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "reasoning_tokens": reasoning_tokens,
        "cost_usd": cost_usd,
        "cost_estimated": cost_estimated,
        "model_id": model_id,
        "latency_s": round(latency_s, 3),
        "retried_8k": retried_8k,
    }
    return text.strip(), usage_dict

