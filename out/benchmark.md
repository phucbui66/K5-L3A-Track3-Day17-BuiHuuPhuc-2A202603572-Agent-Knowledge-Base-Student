# Benchmark results

2 questions · generator = MODEL_STRONG (`gemini-3.5-flash-lite`) · judge = same model, judge cost excluded

prices (USD per 1M tokens in / out, as recorded per row): strong 0 / 0

| system | accuracy | gold-page recall | latency (s) | LLM calls | tokens in / out | cost / q (USD) | errors |
|---|---|---|---|---|---|---|---|
| flat | 50% | 50% | 12.48 | 0.5 | 382 / 17 | 0.0000 | 1 |

## Accuracy by question type

| type | flat |
|---|---|
| single_hop (n=2) | 50% |

## Per-question scores

| id | type | flat |
|---|---|---|
| q01 | single_hop | 0.0 |
| q02 | single_hop | 1.0 |

Prices come from PRICE_* in .env at run time (placeholders unless you set them); indexing cost is priced when the index is built. Latency = max(wall time, recorded LLM time): cache hits replay the original call latency.
