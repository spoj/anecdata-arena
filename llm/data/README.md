# Reading and labeling LLM comparisons

[pairs_hn.jsonl](pairs_hn.jsonl) preserves the original comparison, quote, URL and primary verdict used by **All**. A comment can compare up to two different pairs. Its original `axis` describes the reason the editor picked for that verdict. It no longer determines which other views include the comparison.

[judgments.jsonl](judgments.jsonl) has one row per `pair_id`. Read the [archived comment](../evidence/hn_raw.jsonl) at the same URL, including the surrounding discussion when needed to identify the models. The excerpt may cover only part of the comment. Answer each question separately for this pair.

| Field | What counts |
| --- | --- |
| `quality` | Which model did better work? Count comparative judgments of correctness, capability, reliability, style or following instructions, including the author's own tests. A switch alone says nothing about quality. |
| `speed` | Which was faster to respond or to get the job done? Count reported throughput and time to a result. Ignore the runtime of code the model wrote. |
| `cost` | Which cost less or went further on the author's budget? Count explicit price, spending, allowance or credit comparisons. Fewer tokens alone do not establish a lower bill. |
| `preference` | Which did the author say they prefer, choose, switch to, use as a default or recommend over the other? A better result on one trial does not imply a choice. |

Enter the **winning model ID**, `"tie"` for explicit parity, `"mixed"` for conflicting judgments or different winners by task, and `null` for no clear comparison. Leave guesses, third-party benchmark summaries and inferences from another pair blank. Keep all four keys even when all answers are null. Do not infer missing judgments from the original verdict or from model prices.

For example, [HN 50787676](https://news.ycombinator.com/item?id=50787676) credits Fable on quality and Opus on cost and choice. It contributes once to each of those views and zero times to speed. **All** still gets just one comparison. Each view independently caps a given author's influence at one vote per pair. A tie awards half a win to each side. Mixed and missing answers sit out that view.

When adding a pair, use a new `pair_id` in both files. Keep one primary `outcome` for All, with 1 for model A, 0 for model B and 0.5 for an explicit tie. New rows can omit the historical `axis`. The build rejects duplicate IDs, missing judgment rows, incomplete fields and winners outside the pair.

These are editorial readings of selected comments. The initial pass had access to the original labels. Quote verification checks the source text and cannot establish agreement between readers. For an agreement check, have another reader label a sample from the archive without seeing the verdicts. Include rejected candidates when auditing selection.

## Comparisons involving earlier releases

All models use the same three files. The `quality_only` flag identifies comparisons from the historical search. Those rows have an explicit quality verdict matching the primary outcome. Their choice, speed and cost fields are null because the historical search only assessed quality. The build reports them as `not_reviewed`, separately from comments we reviewed that did not address a criterion.

Add a new model to the [release roster](../history/models.json) before adding its comparisons. The [timeline](../history/README.md) uses the scores from the selected ranking. No additional comparisons or verdicts go into the timeline.
