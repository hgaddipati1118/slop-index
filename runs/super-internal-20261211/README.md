# StealthGPT Super internal reference run

This directory contains 1,120 first-response samples from 112 unchanged upstream scenarios, with ten samples per scenario. The source commit is 6cc469b881efe5a3ed0c4b4becc6f420dfa7b237.

| Calculation | Result | Internal position among current models | Internal position across all versions |
|---|---:|---:|---:|
| Unmodified offline scorer | 11.23 / 100 | 1 of 54 | 1 of 88 |
| Website mechanical component | 13.58 / 60 | 2 of 54 | 2 of 88 |

Lower means less measured slop. Positions compare Super with frozen published values from the source commit, including 53 current models and 87 total versions before adding Super. The website calculation uses four equally weighted, normalized axes with Super included in the normalization pool. No human arena votes were collected. These internal comparisons do not establish an official leaderboard position or a full score including human votes.

## Protocol and limits

Generation used the Writer API with model super, rephrase false, writingMode default, qualityMode quality and outputFormat text. The unchanged upstream system scaffold and user brief were joined by a blank line, matching the existing single-prompt integration pattern.

Every scheduled sample retains its first successful response. No reranking, best-of selection or client-side text editing was used. All 1,120 requests completed with HTTP 200, without replacement generations.

Super's default service processing removes em dashes. This is disclosed because the benchmark counts the em-dash glyph. There are 233 outputs below their target length band, 175 above it and three identical full-text extra copies. The upstream conciseness metric does not penalize short outputs.

Mechanical scores capture surface writing patterns. They do not establish factual accuracy, meaning preservation, writing quality or detector performance.

## Public data and reproduction

outputs.jsonl retains all original prompts, output texts, scenario identifiers, sample indexes, domains, categories and target bands. Its decoded text values are unchanged. Account-specific service metadata, operational timestamps and request journals are excluded. Generic usage costs represent estimated retail usage value.

provenance.json records matching canonical input-and-text hashes before and after sanitization, the public output hash, source hashes and request parameters.

From the repository root, run the following command with Python 3.

    python3 harness/score.py --run-id super-internal-20261211

The original console output is retained in scorer.log. Its single-model sensitivity section is not a comparative rank analysis.

For an independent fresh run, set STEALTHGPT_API_KEY privately in the environment and use the opt-in provider.

    python3 harness/generate.py --models stealthgpt-super --samples 10 --run-id super-independent

No credential is included in these results.
