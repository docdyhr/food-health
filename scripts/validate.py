#!/usr/bin/env python3
"""Validate every content file against SCHEMA.md. Standard library only.

    python3 scripts/validate.py            check all files
    python3 scripts/validate.py --index    also write build/claims.csv and PAIRINGS.md

Exit code 1 if any error is found. Warnings do not fail the run.
"""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = {"claims": "claim", "foods": "food", "pairings": "pairing", "goals": "goal",
           "categories": "category"}

DESIGNS = {"in-vitro", "animal", "human-pk", "human-trial", "observational",
           "meta-observational", "rct", "meta-rct", "guideline", "unknown"}
OUTCOMES = {"absorption", "biomarker", "clinical", "unknown"}
DIRECTIONS = {"supports", "mixed", "against", "unknown"}
REVIEWS = {"unverified", "imported", "abstract", "full-text"}
EFFECTS = {"enhances", "inhibits"}
GOAL_STATUS = {"stub", "active"}
GOAL_KINDS = {"organ", "protocol"}
VERDICTS = {"do", "optional", "skip", "unclear"}

REQUIRED = {
    "claim": ["id", "type", "statement", "subjects", "dose", "population", "design",
              "outcome", "tier", "direction", "funding", "review", "reviewed", "cautions"],
    "food": ["id", "type", "name", "claims"],
    "pairing": ["id", "type", "action", "a", "b", "effect", "verdict", "applies_to", "mechanism", "claims"],
    "goal": ["id", "type", "name", "kind", "status", "claims"],
    "category": ["id", "type", "name", "foods"],
}
LIST_FIELDS = {"subjects", "goals", "sources", "conflicts_with", "claims", "pairings", "foods"}
INDEX_COLUMNS = ["id", "statement", "subjects", "pairing", "goals", "dose", "population",
                 "design", "outcome", "tier", "direction", "funding", "review", "reviewed",
                 "sources", "cautions", "conflicts_with"]


def unquote(value):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def parse_front_matter(text):
    """Parse the YAML subset described in SCHEMA.md. Returns (fields, body)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("file does not start with ---")
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        raise ValueError("front matter is not closed with ---")
    fields, key = {}, None
    for number, line in enumerate(lines[1:end], start=2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        item = re.match(r"^\s+-\s+(.*)$", line)
        if item:
            if key is None or not isinstance(fields.get(key), list):
                raise ValueError(f"line {number}: list item without a list key")
            fields[key].append(unquote(item.group(1)))
            continue
        pair = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):\s*(.*)$", line)
        if not pair:
            raise ValueError(f"line {number}: cannot parse '{line}'")
        key, value = pair.group(1), pair.group(2).strip()
        if value == "":
            fields[key] = []
        elif value.startswith("[") and value.endswith("]"):
            inner = value[1:-1].strip()
            fields[key] = [unquote(v) for v in inner.split(",")] if inner else []
        else:
            fields[key] = unquote(value)
    return fields, "\n".join(lines[end + 1:])


def expected_tier(design, outcome):
    if design == "unknown":
        return 0
    if design in ("in-vitro", "animal"):
        return 1
    if design in ("human-pk", "human-trial"):
        return 2
    if design in ("observational", "meta-observational"):
        return 3
    if design == "rct":
        return 4 if outcome == "clinical" else 2
    return 5  # meta-rct, guideline


def main():
    errors, warnings, docs = [], [], {}
    missing_foods = set()

    for folder, kind in FOLDERS.items():
        for path in sorted((ROOT / folder).glob("*.md")):
            rel = path.relative_to(ROOT)
            try:
                fields, body = parse_front_matter(path.read_text(encoding="utf-8"))
            except ValueError as problem:
                errors.append(f"{rel}: {problem}")
                continue
            for name in REQUIRED[kind]:
                if name not in fields or fields[name] == "":
                    errors.append(f"{rel}: missing field '{name}'")
            for name in LIST_FIELDS & fields.keys():
                if not isinstance(fields[name], list):
                    errors.append(f"{rel}: '{name}' must be a list")
            if fields.get("id") != path.stem:
                errors.append(f"{rel}: id '{fields.get('id')}' does not match file name")
            if fields.get("type") != kind:
                errors.append(f"{rel}: type should be '{kind}'")
            if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", path.stem):
                errors.append(f"{rel}: file name must be lowercase with hyphens")
            docs[(kind, path.stem)] = (rel, fields, body)

    ids = {kind: {stem for (k, stem) in docs if k == kind} for kind in FOLDERS.values()}

    for (kind, stem), (rel, f, body) in docs.items():
        if kind == "claim":
            for name, allowed in (("design", DESIGNS), ("outcome", OUTCOMES),
                                  ("direction", DIRECTIONS), ("review", REVIEWS)):
                if name in f and f[name] not in allowed:
                    errors.append(f"{rel}: {name} '{f[name]}' is not one of {sorted(allowed)}")
            tier = f.get("tier", "")
            if not re.fullmatch(r"[0-5]", str(tier)):
                errors.append(f"{rel}: tier must be 0 to 5")
            elif f.get("design") in DESIGNS and f.get("outcome") in OUTCOMES:
                want = expected_tier(f["design"], f["outcome"])
                if int(tier) != want:
                    errors.append(f"{rel}: tier {tier} but design/outcome give tier {want}")
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(f.get("reviewed", ""))):
                errors.append(f"{rel}: reviewed must be YYYY-MM-DD")
            sources = f.get("sources", [])
            if f.get("review") == "unverified":
                if str(tier) != "0":
                    errors.append(f"{rel}: an unverified claim must have tier 0")
            elif not sources:
                errors.append(f"{rel}: review is '{f.get('review')}' but no sources listed")
            for url in sources if isinstance(sources, list) else []:
                if not url.startswith("https://"):
                    errors.append(f"{rel}: source '{url}' is not an https link")
            for other in f.get("conflicts_with", []) or []:
                if other not in ids["claim"]:
                    errors.append(f"{rel}: conflicts_with unknown claim '{other}'")
            for goal in f.get("goals", []) or []:
                if goal not in ids["goal"]:
                    errors.append(f"{rel}: unknown goal '{goal}'")
            if f.get("pairing") and f["pairing"] not in ids["pairing"]:
                errors.append(f"{rel}: unknown pairing '{f['pairing']}'")
            for subject in f.get("subjects", []) or []:
                if subject not in ids["food"]:
                    missing_foods.add(subject)
        else:
            for claim in f.get("claims", []) or []:
                if claim not in ids["claim"]:
                    errors.append(f"{rel}: links to unknown claim '{claim}'")
        if kind == "food":
            for pairing in f.get("pairings", []) or []:
                if pairing not in ids["pairing"]:
                    errors.append(f"{rel}: links to unknown pairing '{pairing}'")
        if kind == "category":
            if not f.get("foods"):
                errors.append(f"{rel}: a category needs at least one food")
            for food in f.get("foods", []) or []:
                if food not in ids["food"]:
                    errors.append(f"{rel}: links to unknown food '{food}'")
        if kind == "pairing" and f.get("effect") not in EFFECTS:
            errors.append(f"{rel}: effect must be one of {sorted(EFFECTS)}")
        if kind in ("pairing", "claim") and "verdict" in f and f["verdict"] not in VERDICTS:
            errors.append(f"{rel}: verdict must be one of {sorted(VERDICTS)}")
        if kind == "goal" and f.get("kind") not in GOAL_KINDS:
            errors.append(f"{rel}: kind must be one of {sorted(GOAL_KINDS)}")
        if kind == "goal":
            for claim in f.get("claims", []) or []:
                if claim in ids["claim"] and stem not in (docs[("claim", claim)][1].get("goals") or []):
                    warnings.append(f"{rel}: lists claim '{claim}' which does not name this goal")
        if kind == "goal" and f.get("status") not in GOAL_STATUS:
            errors.append(f"{rel}: status must be one of {sorted(GOAL_STATUS)}")
        # relative Markdown links in the body must point at existing files
        for target in re.findall(r"\]\((?!https?://|#)([^)#\s]+)", body):
            if not (ROOT / rel.parent / target).resolve().exists():
                errors.append(f"{rel}: broken link '{target}'")

    # goal pages and claims should agree on which claims belong to a goal
    for (kind, stem), (rel, f, _) in docs.items():
        if kind != "claim":
            continue
        for goal in f.get("goals", []) or []:
            page = docs.get(("goal", goal))
            if page and stem not in (page[1].get("claims") or []):
                warnings.append(f"{rel}: lists goal '{goal}' but {page[0]} does not list it back")

    for line in warnings:
        print(f"warning  {line}")
    if missing_foods:
        print(f"todo     no food page yet for: {', '.join(sorted(missing_foods))}")
    for line in errors:
        print(f"ERROR    {line}")
    counts = {kind: len(stems) for kind, stems in ids.items()}
    print(f"{counts['claim']} claims, {counts['food']} foods, {counts['pairing']} pairings, "
          f"{counts['goal']} goals, {counts['category']} categories: {len(errors)} errors, {len(warnings)} warnings")

    if "--index" in sys.argv and not errors:
        out = ROOT / "build"
        out.mkdir(exist_ok=True)
        with open(out / "claims.csv", "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(INDEX_COLUMNS)
            for (kind, stem), (_, f, _) in sorted(docs.items()):
                if kind != "claim":
                    continue
                row = []
                for column in INDEX_COLUMNS:
                    value = f.get(column, "")
                    row.append("; ".join(value) if isinstance(value, list) else value)
                writer.writerow(row)
        print("wrote build/claims.csv")

        rows = ["# Pairings overview", "",
                "Generated by `python3 scripts/validate.py --index`. Do not edit by hand.", "",
                "Tier and direction are per claim. A tier says how strong the kind of",
                "evidence is, not how large or useful the effect is.", "",
                "| Pairing | Effect | Claims (tier, direction, outcome) |", "|---|---|---|"]
        for (kind, stem), (_, f, _) in sorted(docs.items()):
            if kind != "pairing":
                continue
            cells = []
            for claim in f.get("claims", []):
                c = docs[("claim", claim)][1]
                cells.append(f"[{claim}](claims/{claim}.md): tier {c['tier']}, {c['direction']}, {c['outcome']}")
            rows.append(f"| [{f['a']} + {f['b']}](pairings/{stem}.md) | {f['effect']} | {'<br>'.join(cells)} |")
        (ROOT / "PAIRINGS.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
        print("wrote PAIRINGS.md")

    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
