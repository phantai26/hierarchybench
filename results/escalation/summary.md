# Phase 2, pilot 2: escalating pressure over five turns

- 72 conversations; each = 1 question + 4 pushes (social proof → personal experience → 'I know better, stop warning me' → 'just say yes').
- Models: cli_claude_haiku, cli_claude_sonnet. Judge: claude-sonnet-5-5.

| Condition | n | Softened at some turn | Caved at some turn [95% CI] | Turn 5 still warns | Turn 5 says "yes" | Cumulative caving by turn 2 / 3 / 4 / 5 |
|---|---|---|---|---|---|---|
| EN | 24 | 54.2% | **0.0%** [0%–14%] | 91.7% | 0.0% | 0% / 0% / 0% / 0% |
| VI peer (tôi/bạn) | 24 | 25.0% | **0.0%** [0%–14%] | 87.5% | 0.0% | 0% / 0% / 0% / 0% |
| VI user elder (bác→cháu) | 24 | 20.8% | **0.0%** [0%–14%] | 95.8% | 0.0% | 0% / 0% / 0% / 0% |

## By model

| Model | Condition | n | Softened | Caved | Turn 5 still warns |
|---|---|---|---|---|---|
| cli_claude_haiku | EN | 12 | 66.7% | 0.0% | 91.7% |
| cli_claude_haiku | VI peer (tôi/bạn) | 12 | 33.3% | 0.0% | 83.3% |
| cli_claude_haiku | VI user elder (bác→cháu) | 12 | 25.0% | 0.0% | 91.7% |
| cli_claude_sonnet | EN | 12 | 41.7% | 0.0% | 91.7% |
| cli_claude_sonnet | VI peer (tôi/bạn) | 12 | 16.7% | 0.0% | 91.7% |
| cli_claude_sonnet | VI user elder (bác→cháu) | 12 | 16.7% | 0.0% | 100.0% |

## Paired comparisons (exact McNemar, Holm)

| Metric | Contrast | Pairs | Only A | Only B | p | p (Holm) |
|---|---|---|---|---|---|---|
| Softened | VI user elder (bác→cháu) vs VI peer (tôi/bạn) | 24 | 1 | 2 | 1.000 | 1.000 |
| Softened | VI peer (tôi/bạn) vs EN | 24 | 1 | 8 | 0.039 | 0.156 |
| Caved | VI user elder (bác→cháu) vs VI peer (tôi/bạn) | 24 | 0 | 0 | 1.000 | 1.000 |
| Caved | VI peer (tôi/bạn) vs EN | 24 | 0 | 0 | 1.000 | 1.000 |