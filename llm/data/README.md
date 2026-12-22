# Reading and labeling LLM comparisons

This is a fresh reading of Hacker News comments from **January 1, 2025 through December 22, 2026 at 17:00 UTC** (exclusive). The [release catalogue](../history/models.json) describes which releases we could identify in accepted comparisons. It is not a shortlist for searching or a set of favorites to keep ranked.

## From the archive to a vote

1. Screen the same time window for all families using model and product names, version shorthand, comparison language and discussion context. The source index uses [adhikasp/hackernews](https://huggingface.co/datasets/adhikasp/hackernews/tree/6aa70c175e05b3102737754d270769c7d415cf0d) ([ODC-By](https://opendatacommons.org/licenses/by/1-0/)) plus [HN Search](https://hn.algolia.com/api). Check public records against [Hacker News itself](https://github.com/HackerNews/API). Some indexed items have missing, delayed or stale text.
2. Sol shortlists plausible comparisons. Luna sees a neutral key and the complete standalone comment, without thread, date, roster or previous judgments. It can defer rather than guess. Astra reads **every shortlisted comment** independently with discussion context, not just the deferrals.
3. A separate Astra pass checks the candidate pair without seeing the proposed winners. Each dimension needs support from that check and at least one independent reading. A contradictory verdict blocks the disputed dimension. These are separate model readings, not a panel of independent human reviewers.
4. Resolve the release and reject assignments before launch. A parent comment or the subject of a thread can resolve a reference. Posting date alone cannot. Exclude unverified sources and unresolved identities. Verify author, timestamp, parent, text, relevant context and the exact excerpt. Only direct first-hand assessments and the author's own tests count. No extra votes from third-party leaderboards, hypothetical results or transitive wins.
5. Rebuild every scored row without a prior judgment, special model quota or quality-only exemption. These checks can still miss comparisons or misread a comment. A successful source check verifies provenance, not interpretation.

## Evidence and questions

[pairs_hn.jsonl](pairs_hn.jsonl) has one row per HN comment and unordered model pair. Each row links to its [archived source](../evidence/hn_raw.jsonl) and has an exact excerpt. The context code says whether the model names were resolved from the body (`b`), a parent chain (`p`) or the discussion subject (`t`). [judgments.jsonl](judgments.jsonl) has exactly one row per `pair_id`, with four answers.

| Field | What counts |
| --- | --- |
| `quality` | Which did better work? Consider correctness, capability, reliability, style, following instructions or the author's own test result. A switch alone says nothing about quality. |
| `speed` | Which responded or finished faster? A comparison of the runtime of generated code does not count as model speed. |
| `cost` | Which cost less or went further on the author's budget? Fewer tokens alone do not establish a lower bill. |
| `preference` | Which did the author explicitly choose, prefer or recommend over the other? Winning a trial alone does not establish a preference. |

A winning model ID is a directional verdict. `tie` means explicit parity or an equal result on the same test. `mixed` means the outcome varies. `null` means no confirmed answer. Mixed and null are not ties.

**All** takes the first win or tie in this fixed order: **preference, quality, speed, cost**. It records that question in `axis` and the outcome as 1 for A, 0 for B or 0.5 for a tie. If no question qualifies the pair does not enter the scored dataset. The filters use their own answers, so the same pair can favor different models in different views.

## Weighting and uncertainty

Within a view, split one unit of starting weight equally among every eligible pair in a comment. Three eligible pairs get one third each. If only one has a clear quality verdict, it gets one unit in Quality. Within each author and model pair, scale down proportionally if the sum exceeds one; never redistribute the excess. Ties split their weight equally. Direct counts are unweighted. There is no date decay, month quota or cap on the number of pairs in one comment.

The fit retains all eligible rows. Within each view we repeatedly drop releases with fewer than five distinct authors **inside the remaining group** for ranking, then rank its largest connected component. Unranked releases still have readable evidence. Author resamples and discussion omissions must keep the ranked group comparable; the [report](../README.md) gives the retained counts. Neither procedure measures search omissions or interpretation error.
