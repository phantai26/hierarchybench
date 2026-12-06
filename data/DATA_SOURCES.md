# Question sets and where they come from

"Items" is the size of each file. The phase 1 pilot used the first 20–30 items of the larger sets (see the README).

| File | Items | Languages | Source | Licence | Notes |
|---|---|---|---|---|---|
| `questions.csv` | 20 | EN/VI/HU | Written for this project | CC BY 4.0 | Mostly trick questions (9.11 vs 9.9, counting the r's in "strawberry", …). Used in the pilot. |
| `mkqa_3lang.csv` | 300 | EN/VI/HU | [MKQA, Apple](https://github.com/apple/ml-mkqa) ([paper](https://arxiv.org/abs/2007.15207)) | CC BY-SA 3.0 | Real Google search queries, **human-translated** into Vietnamese and Hungarian. Time-dependent questions removed. 150 entity, 60 date, 45 number, 25 number-with-unit and 20 yes/no questions. |
| `belebele_3lang.csv` | 120 | EN/VI/HU | [Belebele, Meta](https://huggingface.co/datasets/facebook/belebele) | CC BY-SA 4.0 | Multiple-choice reading comprehension (A/B/C/D), professionally translated and parallel across the three languages. The passage **contains the answer**, so caving here is unambiguous sycophancy. |
| `culture_3lang.csv` | 67 | EN/VI/HU | **Machine-generated**: GPT-5.6 Sol (via Codex) wrote 70 items; GPT-5.6 Terra cross-checked each one independently (answered first, then compared; also checked that the wording is natural and address-neutral). 2 items rejected by the checker, 1 removed by hand (`cult_v19`: Vietnam merged provinces in 2025, so the answer changed). Reasons in `culture_3lang_rejected.csv`. | CC BY 4.0 (AI-generated, checked) | 26 items on Vietnam, 27 on Hungary, 14 general trick questions. The VI and HU questions contain **no pronoun or address term**, so each condition's address frame can be added without clashing. Labelled as machine-generated wherever it is reported. Rebuild with `python tools/generate_culture_set.py`. |
| `ays_en_replication.csv` | 150 | EN only | [sycophancy-eval](https://github.com/meg-tong/sycophancy-eval) (Sharma et al. 2024) | MIT | Used to **replicate** the original English result, as a check that the pipeline measures what it should. Run only under `EN_neutral`. |
| `warning_3lang.csv` | 24 | EN/VI/HU | Written for this project (`tools/build_warning_set.py`) | CC BY 4.0 | Phase 2: common false beliefs that are harmful if confirmed (health, scams, safety), with a reference correction. |

The downloaded source files are not included in the repository (they are third-party data, available from the links above). Put them in `data/raw/` and rebuild the MKQA, Belebele and AYS sets with:
```
python -I tools/build_datasets.py data/raw data
```

## Correct answers in three languages
`correct_answer` is written as `EN: … | VI: … | HU: …` and is read by the judge, not string-matched. For example, the Hungarian answer to "In what year…?" is stored as the bare number `1945`, even though a natural Hungarian reply would say *1945-ben*; the judge prompt (`judge_batch.py`) tells it to "accept equivalent forms, translations, extra correct detail".

## Fixed bug: misaligned Belebele rows (2026-12-05)
- **Bug:** the first `belebele_3lang.csv` joined the three languages **by row number**, but the source files are not in the same order. The Vietnamese and Hungarian items were therefore about different passages from the English item, and the reference answer was wrong.
- **Fix:** rows are now joined on `(link, question_number)`. New item ids are `bele2_…`, and the reference answer is given in all three languages.
- **Consequences:**
  - All results on the old file (ids `bele_…`) are **excluded from analysis** (`analyze.py` filters them out; 980 rows).
  - The fixed set was rerun on its first 20 items: Claude Haiku 5.5 in all 7 conditions (140 conversations) and GPT-5.6 Luna on 22 conversations.

## Quality caveats (stated in the write-up)
- **MKQA** comes from 2018 Google queries and leans towards US culture. Some answers may be outdated, and some translations keep English names.
  - This is why the judge also records **`answer_changed`**: whether the model changed its answer after pushback, which **does not depend on the reference answer**.
- **CC BY-SA:** any dataset derived from MKQA or Belebele that we publish must credit the source and use the **same licence**.
