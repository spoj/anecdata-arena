# Reading and labeling LLM comparisons

[pairs_hn.jsonl](pairs_hn.jsonl) preserves the original comparison, quote, URL and primary verdict used by **All**. A comment can compare any number of distinct pairs. Keep one row per unordered pair per HN comment. Its original `axis` describes the reason the editor picked for that verdict. It no longer determines which other views include the comparison.

[judgments.jsonl](judgments.jsonl) has one row per `pair_id`. Read the [archived comment](../evidence/hn_raw.jsonl) at the same URL, including the surrounding discussion when needed to identify the models. The excerpt may cover only part of the comment. Answer each question separately for this pair.

| Field | What counts |
| --- | --- |
| `quality` | Which model did better work? Count comparative judgments of correctness, capability, reliability, style or following instructions, including the author's own tests. A switch alone says nothing about quality. |
| `speed` | Which was faster to respond or to get the job done? Count reported throughput and time to a result. Ignore the runtime of code the model wrote. |
| `cost` | Which cost less or went further on the author's budget? Count explicit price, spending, allowance or credit comparisons. Fewer tokens alone do not establish a lower bill. |
| `preference` | Which did the author say they prefer, choose, switch to, use as a default or recommend over the other? A better result on one trial does not imply a choice. |

Enter the **winning model ID**, `"tie"` for explicit parity, `"mixed"` for conflicting judgments or different winners by task, and `null` for no clear comparison. Leave guesses, third-party benchmark summaries and inferences from another pair blank. Keep all four keys even when all answers are null. Do not infer missing judgments from the original verdict or from model prices.

For example, [HN 50787676](https://news.ycombinator.com/item?id=50787676) credits Fable on quality and Opus on cost and choice. It is eligible in those views and in **All**, but not in Speed. In each view a comment's eligible pairs split one unit of starting weight equally. Mixed and missing answers get no share in that criterion. If one author's weights for a pair add up to more than one, we scale those weights down proportionally to one; unused weight is not redistributed. A tie splits its weight equally between the models. Direct tallies count comparisons before weighting.

When adding a pair, use a new `pair_id` in both files. Keep one primary `outcome` for All, with 1 for model A, 0 for model B and 0.5 for an explicit tie. New rows can omit the historical `axis`. The build rejects duplicate IDs, repeated pairs on one comment (even in reverse order), noncanonical HN item URLs, missing judgment rows, incomplete fields and winners outside the pair.

These are editorial readings of selected comments. The initial pass had access to the original labels. Quote verification checks the source text and cannot establish agreement between readers. For an agreement check, have another reader label a sample from the archive without seeing the verdicts. Include rejected candidates when auditing selection.

## Coverage and release identity

All models use the same comparison, judgment and evidence files. The flags below describe the scope of the review. They carry no extra weight.

- `quality_only` marks 426 comparisons we assessed for quality alone. Their primary outcome matches the quality verdict. The other questions have null values and count as `not_reviewed`, separate from an author who gave no answer.
- `reviewed_backfill` marks 57 earlier comparisons involving DeepSeek or Qwen that we revisited for choice, speed and cost. The original primary and quality verdicts stand.
- `reviewed_family` marks 461 additional comparisons involving Qwen, DeepSeek or Kimi. We checked all four questions. The primary outcome must appear among the judgments.

For these additions we checked the thread, date, author and exact excerpts against the archived Hacker News comment. Context can identify a release when the author replies directly to another comment or refers to the subject of a launch thread. Omit a comparison if the version remains ambiguous.

When the author of a test names the winner in a comment, their own report can identify the opponents. The build checks that `report_url` matches the submitted story or a link in the archived comment. We check authorship separately. We use the report to resolve names and explain the result, not to infer extra votes for speed or price. For [RadAIBench](https://news.ycombinator.com/item?id=50917778) we used the [author’s results](https://radaibench.org/articles/why-impressive-radiology-ai-scores-fall-apart-on-real-ct-reports/) to identify the two closest runners-up on full CT reports. The two comparisons share one author and one discussion. Replies repeating those results add no votes.

For [KradleBench](https://news.ycombinator.com/item?id=50953733), the author named Helium as the best **Google** model. We compared it with the next two Google models on the [overall scoreboard](https://www.kradle.ai/bench), Hydrogen and Neon, not with the leaders from other labs. For [DuoBench](https://news.ycombinator.com/item?id=50953739), we counted the close result against Neon as a tie because the author [agreed](https://news.ycombinator.com/item?id=50954297) when a reader described it as Neon quality.

For [RMRFBench](https://news.ycombinator.com/item?id=50958794), the author identified Helium as the winner. We took the next two entries on the [published leaderboard](https://www.rmrfbench.com/index.html#impact), Neon and Hydrogen. All three ran at high effort and tied on server survival. Clean completions broke the tie. Carbon had the same result as Hydrogen but appeared next in the table. For the December 19 snapshot we stopped at two comparisons and did not count other effort settings separately.

We distinguish Qwen model sizes and separate Max, Coder, Coder Next and Flash Next. The original 235B includes its July updates. Kimi K2 includes the 0905 revision. K2 Thinking is separate. K3.1 Pro includes the faster serving option. DeepSeek V3 includes 0324, R1 includes 0528, V3.1 includes Terminus, V4 Pro includes 0813 and V4 Flash includes 0731. We exclude R1 distillations, V3.2 Exp and Speciale. We track the September V4.1 Flash, October 1017 and December 1214 releases separately. The [roster](../history/models.json) links each entry to a release source.

Add a new model to the [release roster](../history/models.json) before adding its comparisons. The [timeline](../history/README.md) uses the scores from the selected ranking. No additional comparisons or verdicts go into the timeline.
