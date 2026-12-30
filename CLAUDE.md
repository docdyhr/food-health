# Rules for AI research sessions in this repo

Read [SCHEMA.md](SCHEMA.md) first. Then follow these rules.

## Adding or changing claims

1. One claim per file. If a source supports two statements, write two files.
2. Find the primary study, not a news piece, video or review of it.
3. Check that every DOI resolves to the paper you mean before writing it down.
4. Set `review` to what was actually read. An abstract is `abstract`.
5. Record `funding` as the paper states it. Industry funding is not a reason to
   drop a claim, but it must be visible.
6. Record what was measured. Higher absorption is not a health benefit. Do not
   write a `clinical` outcome for a study that measured a marker.
7. Look for studies that contradict the claim. If one exists, add it as its own
   claim and link both with `conflicts_with`.
8. Fill `cautions` every time: drug interactions (grapefruit, vitamin K foods
   with blood thinners), kidney disease (potassium, oxalate, phosphate),
   pregnancy, allergies. Write `none known` only after looking.
9. Run `python3 scripts/validate.py` before finishing.

## Verdicts

- Set a pairing's `verdict` by hand and always fill `applies_to`. Use `do` only
  when a trial or cohort measured a health outcome or a long-term marker.
  Absorption alone is `optional`.
- Change a verdict only together with the claim that justifies the change.

## Pages

- A food, pairing or goal page may only state a health effect by linking to a
  claim file.
- Give amounts in kitchen units (tbsp, cups, pieces) next to the studied dose.
- Keep the practical section first: what to do, how much, how to prepare.

## Updating

- When re-checking a claim, update `reviewed` even if nothing changed.
- Never delete a claim that turned out weak or wrong. Set `direction` to
  `against` or `mixed` and explain in the body. The record of what failed is
  useful.
- Propose changes for review. Do not commit or push without being asked.

## Migrating notes

`inbox/notes-backlog.md` lists the notes still to convert. It holds private note
titles, so `inbox/` is gitignored: keep it local and never commit it. For each note:
split it into claims marked `unverified`, then verify them topic by topic.
Most of those notes are summaries of videos, so expect many claims to end up
`mixed` or `against`.
