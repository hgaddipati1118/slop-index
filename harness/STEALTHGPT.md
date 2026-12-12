# StealthGPT Super

Super is available through StealthGPT's Writer API and remains opt-in while
the benchmark operator evaluates inclusion. Adding this provider does not
modify the published board, arena pairs or existing votes.

Set `STEALTHGPT_API_KEY` in the environment with a dedicated benchmark key.
The committed `.run-keys.env.example` has an empty placeholder. Never place a
credential in source code, an issue, a pull request, a result file or a log.
StealthGPT can provide the operator with a separate revocable key privately.
No key has been sent to a maintainer. Internal reference samples remain
private. This submission includes code and aggregate results.

## Limited written benchmark permission

StealthGPT grants Slashy a limited written exception to Section 9 of the
[StealthGPT Terms of Service](https://www.stealthgpt.ai/tos) solely to run and
audit The Slop Index and publish aggregate benchmark results. All other
restrictions remain in effect.

The outputs may not be used directly or indirectly to train, fine-tune,
distill, extract or imitate any model, or supplied to third parties for those
purposes. Redistributing raw outputs requires separate written permission.
Please confirm acceptance before a dedicated API key is provided privately.
This permission governs API access and outputs separately from the
repository's MIT-licensed code.

## Run

The current methodology uses 112 scenarios and ten samples per scenario.
Run the adapter through the existing generator and mechanical scorer.

```bash
python3 harness/generate.py --models stealthgpt-super --samples 10 --run-id super-evaluation --dry-run
python3 harness/generate.py --models stealthgpt-super --samples 10 --run-id super-evaluation
python3 harness/score.py --run-id super-evaluation
```

The generator retains its existing project budget checks. The Super preflight
estimate is $0.12 per generation, rounded above the $0.114 mean retail value in
the internal 1,120-output reference run. The API key can be free while the
recorded cost remains an estimate of published retail usage value.

## Request and processing

The adapter sends the unchanged upstream system scaffold, a blank line and
the unchanged user prompt in the API's single `prompt` field. It calls
`POST https://www.stealthgpt.ai/api/stealthify` with `model: super`,
`rephrase: false`, `writingMode: default`, `qualityMode: quality` and
`outputFormat: text`. The API's default Super processing removes em dashes.
This behavior matters because the benchmark counts the em-dash glyph.

The adapter returns the first nonempty successful result without editing it.
The shared upstream generator applies its existing outer-whitespace strip
when writing every provider's output. The Writer endpoint has no token-limit
parameter corresponding to `max_tokens`, so the service defaults and supplied
brief determine output length. HTTP 429 and 5xx errors can be retried, while
the adapter never requests a batch and selects a preferred response.

## Word billing

The published Super rate is $0.05 per 100 input plus output words. The adapter
records an estimated retail `cost_usd` based on whitespace-delimited words,
with `cost_estimated: true`, and retains the actual service billing mode,
plan words spent and metered charged credits separately. Service word counts
can differ from the estimate and include the Super plan multiplier. No
per-token price is invented, so `build_bench.py` leaves token-price fields
null for this provider.

## Offline checks

```bash
python3 -m unittest discover -s harness/tests -p 'test_stealthgpt_provider.py' -v
```

These tests use synthetic credentials and mocked HTTP responses. No live
credential or network request is needed.
