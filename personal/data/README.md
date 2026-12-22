# Reading personal-agent comparisons

We look for assistants people use for recurring or delegated work: monitoring messages, remembering context, running routines and acting through connected accounts. A coding harness counts only when the author treats it as an alternative for assistant work. This includes DIY setups. It does not mean every product runs continuously out of the box.

## From the archive to 216 comparisons

1. **Search.** Screen attributed HN comment bodies from January 1, 2026 up to, but not including, December 22 at 17:00 UTC. We used the [adhikasp/hackernews snapshot](https://huggingface.co/datasets/adhikasp/hackernews/tree/6aa70c175e05b3102737754d270769c7d415cf0d) ([ODC-By](https://opendatacommons.org/licenses/by/1-0/)) and [HN Search](https://hn.algolia.com/api). Excluding placeholders left 3,695,362 indexed bodies. This is not a guarantee that every comment survives or is searchable.
2. **Find alternatives.** Look for product names and aliases in the body, parent and discussion title, using assistant and comparison language to disambiguate common words. This found 4,454 candidates. A second pass looked for other setups such as Codex, OpenCode and Pi alongside personal agents and found 772 additional comments. [Monthly counts](coverage.csv) count the source pool once. Sol shortlisted 2,004 of the 5,226 candidates.
3. **Read independently.** Luna saw standalone comments with neutral identifiers. Astra read the same shortlist with discussion context. Neither received old votes. A separate Astra pass checked 450 proposed comment–pair combinations without seeing the proposed outcomes. Each answer needed agreement between that check and at least one reader, with no conflicting verdict. A final editorial pass could remove pairs or individual answers, not add unsupported wins. These are model-assisted readings, not independent human annotations.
4. **Verify the source.** Check the public comment, author, UTC time, text, parent chain and story against the [HN API](https://github.com/HackerNews/API). Require an exact excerpt after whitespace normalization and a clear product identity. A title or parent can resolve “it”; the posting date alone cannot. Exclude unavailable or inconsistent sources. A source match verifies what was posted, not whether the account is correct.

Count the author's own comparison, including a stated preference or an assessment of a feature or risk. It need not be a controlled test or a hands-on trial of both agents. Mere co-use, another person's test, a hypothetical result, a product pitch, coding-only comparisons and price alone do not qualify. A list does not generate every possible matchup. An explicit favorite over several named alternatives can support several comparisons. The screen can miss unfamiliar names or indirect replies, and even agreeing readers can misinterpret a comment.

## One pair, four questions

[pairs_hn.jsonl](pairs_hn.jsonl) contains one row per comment and unordered pair. The context code is `b` for the body, `p` for a parent chain and `t` for the discussion topic. Each row links to a [saved source](../evidence/hn_raw.jsonl) and to one row in [judgments.jsonl](judgments.jsonl) via `pair_id`.

| View | Field | What does the author say? |
| --- | --- | --- |
| Choice | `preference` | Which did they select, recommend or switch to? A favorable feature alone is not a choice. |
| Capability | `capability` | Which could do more of the work, do it better or complete it more reliably? |
| Setup | `polish` | Which was easier to install, configure, maintain or use day to day? |
| Trust | `trust` | Which offered more acceptable privacy, control, access or safety for delegated work? This is a perception, not a security audit. |

An agent ID identifies the winner. `tie` means explicit parity, `mixed` means the answer varies, and `null` means no confirmed judgment. **All** takes the first winner or tie in the order above. In each specific view, only a winner or tie on that question counts. For example, [one author](https://news.ycombinator.com/item?id=47157309) chose ZeroClaw and thought it safer, but found OpenClaw easier to install. That gives ZeroClaw All, Choice and Trust, OpenClaw Setup, and neither a Capability vote.

[agents.json](agents.json) lists the products with accepted evidence. The dates and links record public availability evidence, not necessarily general access or the first-ever build. We reject pre-availability assignments. Clawdbot and Moltbot count as OpenClaw. A model running inside an agent is not a separate agent. The deployment groups describe typical use, not where every author's machine or model was hosted.

## From comments to ranks

- **Weight after filtering.** Divide one unit equally across each comment's eligible pairs in that view. Cap the total per exact HN author and unordered pair at one by scaling their contributions proportionally. Ties split credit. All has 216 comparisons from 186 comments and 175 units of weight. In the 90-day sensitivity check, decay each share with age from the review cutoff before applying the cap.
- **Fit all, rank only with support.** Fit a regularized Bradley–Terry model to every eligible comparison. Repeatedly remove agents with fewer than five distinct authors comparing them to other remaining agents, then rank the largest connected group. This filter uses no winners. Direct evidence remains visible outside that group. The default Conservative sort subtracts 1.96 times the model standard error from estimated Elo; it is not a confidence guarantee.
- **Check stability.** Keep the ranked group fixed, resample authors together and discard draws that disconnect it. Separately omit one discussion at a time and refit. Rank ranges and first-place shares use estimated Elo. The five main views use 2,000 draws each; the other fits use 1,000. A view without enough connected support can show direct comments without a ranking. For two ranked agents, subtract their estimated scores within each comparable draw to obtain the range for the gap. The path between agents with no head-to-head comments illustrates shared opponents; it does not create extra votes.

The [full results](../outputs/arena_results.json) cross five questions with two age settings and three deployment scopes. There are 39 comparisons within managed services, 133 within self-hosted or DIY setups and 44 across those groups. [Rebuild and check](../../README.md#reproduce) from the archived votes. The legacy seven-product search script does not reproduce this review.
