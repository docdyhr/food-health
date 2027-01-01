# Food & Health

A personal, evidence-graded knowledge base on how food affects health: which
foods, how much, how to prepare them, and which combinations (pairings) change
what the body absorbs.

The atomic unit is the **claim**: one statement, one evidence grade, its
sources. Foods, pairings and goals are pages that link to claims. A page never
states a health effect that is not backed by a claim file.

## Layout

| Folder | One file per | Example |
|---|---|---|
| `claims/` | Statement with dose, evidence tier, sources | `broccoli-mustard-sulforaphane.md` |
| `foods/` | Food: preparation, amounts, linked claims | `eggs.md` |
| `pairings/` | Combination A + B: mechanism, enhances or inhibits | `yogurt-honey.md` |
| `categories/` | Group of food pages: best supported foods first, what did not hold up | `superfoods.md` |
| `goals/` | Target (organ or aim): ranked claims, who should not | `kidneys.md` |
| `templates/` | Blank file for each of the above | |
| `scripts/` | `validate.py` checks every file, `build_site.py` builds the website | |

[PRIORITIES.md](PRIORITIES.md) ranks the pairings by likely health impact.
[PAIRINGS.md](PAIRINGS.md) is a generated overview of every pairing with its
evidence. Field definitions and allowed values are in [SCHEMA.md](SCHEMA.md).
Rules for AI-assisted research sessions are in [CLAUDE.md](CLAUDE.md).

## Evidence tiers

| Tier | Meaning |
|---|---|
| 0 | Ungraded: recorded, no source checked yet |
| 1 | Lab or animal study |
| 2 | Human study of absorption or a biomarker |
| 3 | Observational (cohorts, and meta-analyses of them) |
| 4 | Randomized trial with a clinical outcome |
| 5 | Meta-analysis of randomized trials, or a guideline |

A tier says how strong the *kind* of evidence is. It does not say the effect is
large or that it matters for health. Read `outcome` and `direction` with it.

## Daily use

```sh
python3 scripts/validate.py            # check every file
python3 scripts/validate.py --index    # also write build/claims.csv and PAIRINGS.md
python3 scripts/build_site.py          # write the website to site/
open site/index.html
```

The script needs only the Python standard library.

To add knowledge: copy a file from `templates/`, fill it in, run the validator.
To query: load `build/claims.csv` into DuckDB, or ask an AI session to read the
repo.

## Status

Started 27 Dec 2026. Content so far: eggs and tomato paste (imported from
notes), 22 pairings from a first literature pass, and since 30 Dec 2026 the
[Superfoods](categories/superfoods.md) category with 12 foods. Since 1 Jan 2027 the
[Food as medicine](categories/food-as-medicine.md) category adds 12 foods and
spices used as remedies. Most claims are
graded from abstracts only. Goals cover the major organs and health
protocols. Most are still stubs with research questions.

## Not medical advice

This is a personal research notebook. It does not replace a doctor, and several
foods here interact with medicines or are wrong for people with kidney disease,
diabetes or other conditions. Every claim file has a `cautions` field for that
reason.
