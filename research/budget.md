# Research credit budget | 4 December 2026

The External Researcher Access Program describes $1,000 of API credits for approved proposals. The implemented experiment can run within a small portion of that amount. This budget supersedes the prior estimate for a longer tool-using agent. The new harness sends two constrained editing requests per assignment. Local judges, blinded review, scheduling, synthetic pilots and dry runs consume zero API tokens. [Program](https://support.claude.com/en/articles/9125743-what-is-the-external-researcher-access-program)

## Workload and list prices

Forty tasks × four arms × three repetitions = 480 trials per model. Two models yield 960 trials and up to 1,920 inference requests. Each inference is budgeted for 8,192 input and 2,048 output tokens, including conversation history. The client checks the provider's input estimate before sending, allows a 256-token margin, and uses the server's output limit. Standard requests, no premium speed, explicit cache, batch discount or external paid tools. Final charges come from the account ledger. Prices below were verified on 4 December. [API model IDs](https://platform.claude.com/docs/en/models/overview) · [Official pricing](https://platform.claude.com/docs/en/about-claude/pricing) · [Token count estimates](https://platform.claude.com/docs/en/build-with-claude/token-counting)

| Model | USD per million input / output | Maximum assumed tokens per trial | Estimated USD per trial | 480 trials |
| --- | ---: | ---: | ---: | ---: |
| Claude Sonnet 5.5 | $2 / $10 | 16,384 / 4,096 | $0.073728 | $35.38944 |
| Claude Opus 5.5 | $4 / $20 | 16,384 / 4,096 | $0.147456 | $70.77888 |

Across the entire schedule the allowance is 15,728,640 input tokens and 3,932,160 output tokens. Both prices are USD at standard rates. Per-trial estimates use (input × input rate + output × output rate) / 1,000,000. No measured model token usage is available yet.

| Allocation within a $1,000 grant | Amount |
| --- | ---: |
| Four-task feasibility tranche, 48 trials per model | $10.62 |
| Remaining 36 tasks, 432 trials per model | $95.55 |
| Contingency for explicitly approved reruns or rate variance (20% of unrounded $106.16832) | $21.24 |
| **Operational allocation, rounded upward** | **$127.41** |
| Unallocated credit | $872.59 |

The contingency is a cash reserve. It does not add unregistered repetitions. For illustration, two calls of 1,500 input and 600 output tokens each would cost $0.018 on Sonnet and $0.036 on Opus, or $25.92 over 960 trials. This is a usage scenario, not an observed average. The allocation above uses the higher protocol caps.

The [single-host ledger](evaluation/ledger.py) reserves remaining requests before each attempt and enforces a study cap of at most $127.41 within one initialized directory. A coordinator checks the account after each tranche and stops if rates or model IDs change. A provider-side limit covers billing variance and other account activity. The CLI requires a per-trial ceiling and a clean revision. Only one live assignment is submitted per command. A response lost after dispatch is marked potentially billed. Check the account before retrying. Set an account spending limit and verify credits and expiry before the first real inference. Further spending or expansion requires a new approval.
