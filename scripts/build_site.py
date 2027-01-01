#!/usr/bin/env python3
"""Build a static website from the repo into site/. Standard library only.

    python3 scripts/build_site.py
    open site/index.html

Run scripts/validate.py first. The site is generated, so never edit site/.
"""
import html
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate import FOLDERS, parse_front_matter  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
esc = html.escape

VERDICT_LABEL = {"do": "Do this", "optional": "Optional", "skip": "Skip", "unclear": "Unclear"}
CLAIM_LABEL = {"do": "Holds up", "optional": "Early evidence", "skip": "Does not hold up", "unclear": "Unclear"}
CLAIM_MEANING = {
    "do": "Supported by cohorts, outcome trials or pooled trials.",
    "optional": "Supported, but only by lab, absorption or short-term marker studies.",
    "skip": "The evidence read so far is against the statement.",
    "unclear": "Studies disagree, or nothing has been checked.",
}
VERDICT_ORDER = {"do": 0, "optional": 1, "unclear": 2, "skip": 3}
VERDICT_MEANING = {
    "do": "A health outcome or long-term marker supports it for the group named.",
    "optional": "Plausible and cheap, but only absorption or short-term evidence.",
    "skip": "The evidence read so far is against it.",
    "unclear": "Studies disagree, or nothing has been checked.",
}
TIERS = ["Ungraded, no source checked yet", "Lab or animal study", "Human study of absorption or a biomarker",
         "Observational (cohorts, and meta-analyses of them)", "Randomized trial with a clinical outcome",
         "Meta-analysis of randomized trials, or a guideline"]
OUTCOME = {"absorption": "absorption", "biomarker": "marker", "clinical": "disease outcome", "unknown": "not graded"}
REVIEW = {"unverified": "no source checked", "imported": "imported from notes, not re-read",
          "abstract": "abstract read", "full-text": "full text read"}
DISCLAIMER = ("A personal research notebook, not medical advice. Several foods here interact with medicines "
              "or are wrong for people with kidney disease, diabetes or other conditions.")


# ------------------------------------------------------------------ loading
def load():
    docs = {kind: {} for kind in FOLDERS.values()}
    for folder, kind in FOLDERS.items():
        for path in sorted((ROOT / folder).glob("*.md")):
            fields, body = parse_front_matter(path.read_text(encoding="utf-8"))
            docs[kind][path.stem] = (fields, body)
    return docs


def sections(body):
    out, name = {}, None
    for line in body.split("\n"):
        if line.startswith("## "):
            name = line[3:].strip()
            out[name] = []
        elif name is not None:
            out[name].append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def pretty(slug):
    return slug.replace("-", " ")


def cap(text):
    return text[:1].upper() + text[1:]


def claim_verdict(f):
    if f.get("verdict"):
        return f["verdict"]
    if f["direction"] == "against":
        return "skip"
    if f["direction"] == "supports" and int(f["tier"]) >= 3:
        return "do"
    if f["direction"] == "supports" and int(f["tier"]) >= 1:
        return "optional"
    return "unclear"


# ------------------------------------------------------------------ markdown
INLINE = re.compile(r"`([^`]+)`|\[([^\]]+)\]\(([^)\s]+)\)|(https?://[^\s<]+)")


def fix_link(target):
    if target.startswith(("http://", "https://", "#")):
        return target
    return re.sub(r"\.md(#.*)?$", lambda m: ".html" + (m.group(1) or ""), target)


def inline(text):
    out, pos = [], 0
    for m in INLINE.finditer(text):
        out.append(esc(text[pos:m.start()]))
        if m.group(1):
            out.append(f"<code>{esc(m.group(1))}</code>")
        elif m.group(2):
            out.append(f'<a href="{esc(fix_link(m.group(3)))}">{esc(m.group(2))}</a>')
        else:
            url = m.group(4).rstrip(".,;)")
            label = re.sub(r"^https?://(www\.)?", "", url)
            out.append(f'<a href="{esc(url)}">{esc(label)}</a>{esc(m.group(4)[len(url):])}')
        pos = m.end()
    out.append(esc(text[pos:]))
    return "".join(out)


def markdown(text):
    """Convert the Markdown subset used in this repo to HTML."""
    out, para, items, tag, table = [], [], [], None, []

    def flush():
        nonlocal para, items, tag, table
        if para:
            out.append(f"<p>{inline(' '.join(para))}</p>")
        if items:
            out.append(f"<{tag}>" + "".join(f"<li>{inline(i)}</li>" for i in items) + f"</{tag}>")
        if table:
            rows = [[c.strip() for c in r.strip().strip("|").split("|")] for r in table]
            head, rest = rows[0], [r for r in rows[2:]]
            out.append("<table><thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr></thead><tbody>"
                       + "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rest)
                       + "</tbody></table>")
        para, items, tag, table = [], [], None, []

    for line in text.split("\n"):
        stripped = line.strip()
        bullet = re.match(r"^(-|\d+\.)\s+(.*)$", stripped)
        if not stripped:
            flush()
        elif stripped.startswith("#"):
            flush()
            level = min(len(stripped) - len(stripped.lstrip("#")), 4)
            out.append(f"<h{level}>{inline(stripped.lstrip('#').strip())}</h{level}>")
        elif stripped.startswith("|"):
            if not table:
                flush()
            table.append(stripped)
        elif bullet and not (items and line.startswith("  ")):
            kind = "ul" if bullet.group(1) == "-" else "ol"
            if para or table or (items and tag != kind):
                flush()
            tag = kind
            items.append(bullet.group(2))
        elif items and line.startswith(" "):
            items[-1] += " " + stripped
        else:
            if items or table:
                flush()
            para.append(stripped)
    flush()
    return "\n".join(out)


# ------------------------------------------------------------------ pieces
def badge(verdict, href, claim=False):
    label = (CLAIM_LABEL if claim else VERDICT_LABEL)[verdict]
    meaning = (CLAIM_MEANING if claim else VERDICT_MEANING)[verdict]
    return f'<a class="badge v-{verdict}" href="{esc(href)}" title="{esc(meaning)} Click for the caveats.">{label}</a>'


def claim_meta(f):
    return f"Tier {f['tier']} &middot; {OUTCOME[f['outcome']]} &middot; {esc(f['direction'])}"


def claim_card(cid, f, up):
    href = f"{up}claims/{cid}.html"
    if f.get("action"):
        who = f'<p class="meta">For: {esc(f["applies_to"])}</p>' if f.get("applies_to") else ""
        return (f'<article class="card"><div class="row">{badge(claim_verdict(f), href + "#caveats")}'
                f'<span class="meta">{claim_meta(f)}</span></div>'
                f'<h3><a href="{href}">{esc(f["action"])}</a></h3>'
                f'<p>{esc(f["statement"])}</p>{who}</article>')
    return (f'<article class="card"><div class="row">{badge(claim_verdict(f), href + "#caveats", claim=True)}'
            f'<span class="meta">{claim_meta(f)}</span></div>'
            f'<h3><a href="{href}">{esc(f["statement"])}</a></h3>'
            f'<p class="meta">Studied: {esc(f["dose"])}</p></article>')


def pairing_title(f):
    return f"{cap(pretty(f['a']))} + {pretty(f['b'])}"


def pairing_best_tier(f, docs):
    tiers = [int(docs["claim"][c][0]["tier"]) for c in f["claims"] if docs["claim"][c][0]["direction"] != "against"]
    return max(tiers) if tiers else max(int(docs["claim"][c][0]["tier"]) for c in f["claims"])


def pairing_card(pid, f, body, docs, up):
    href = f"{up}pairings/{pid}.html"
    todo = sections(body).get("What to do", "").split("\n\n")[0]
    return (f'<article class="card"><div class="row">{badge(f["verdict"], href + "#caveats")}'
            f'<span class="meta">{esc(pairing_title(f))} &middot; best evidence tier {pairing_best_tier(f, docs)}</span></div>'
            f'<h3><a href="{href}">{esc(f["action"])}</a></h3>'
            f'<p>{inline(" ".join(todo.split()))}</p>'
            f'<p class="meta">For: {esc(f["applies_to"])}</p></article>')


def food_card(fid, f, body, docs, ranked, up):
    """A food with the first lines of its page and its best supported claim."""
    href = f"{up}foods/{fid}.html"
    essence = sections(body).get("Essence", "").split("\n\n")[0]
    best = ""
    if ranked:
        c = docs["claim"][ranked[0]][0]
        link = f"{up}claims/{ranked[0]}.html"
        best = (f'<div class="row">{badge(claim_verdict(c), link + "#caveats", claim=True)}'
                f'<span class="meta">Best evidence: <a href="{link}">{esc(c["statement"])}</a></span></div>')
    return (f'<article class="card"><h3><a href="{href}">{esc(f["name"])}</a></h3>'
            f'<p>{inline(" ".join(essence.split()))}</p>{best}</article>')


def page(title, content, up, active=""):
    nav = [("index.html", "Home"), ("goals.html", "Goals"), ("explorer.html", "Pairings"),
           ("foods.html", "Foods"), ("categories/superfoods.html", "Superfoods"), ("categories/food-as-medicine.html", "Food as medicine"), ("priorities.html", "Priorities"), ("evidence.html", "How to read this")]
    links = "".join(f'<a href="{up}{href}"{" class=on" if label == active else ""}>{label}</a>' for href, label in nav)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} | Food &amp; health</title><link rel="stylesheet" href="{up}style.css"></head>
<body><header><a class="brand" href="{up}index.html">Food &amp; health</a><nav>{links}</nav></header>
<main>{content}</main>
<footer>{esc(DISCLAIMER)}</footer></body></html>
"""


def write(rel, text):
    path = SITE / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


CSS = """
:root{--bg:#fbfaf7;--card:#fff;--text:#1c1b19;--muted:#66625a;--line:#e4e0d6;--link:#1f5fa8;
--do-bg:#e3f1e3;--do:#1f5c26;--opt-bg:#e6eef8;--opt:#1d4f8a;--skip-bg:#f8e4e1;--skip:#8f2a1f;--unc-bg:#f6ecd4;--unc:#6d4c06}
@media (prefers-color-scheme:dark){:root{--bg:#171614;--card:#201f1c;--text:#eceae4;--muted:#a7a297;--line:#35332e;--link:#8ab8ee;
--do-bg:#1f3a22;--do:#a9dcae;--opt-bg:#1d3048;--opt:#a9c9f0;--skip-bg:#4a211c;--skip:#f0b1a8;--unc-bg:#40330f;--unc:#ecd292}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:16px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif}
header{display:flex;flex-wrap:wrap;gap:8px 24px;align-items:baseline;padding:14px 24px;border-bottom:1px solid var(--line)}
.brand{font-weight:600;font-size:18px;color:var(--text);text-decoration:none}nav{display:flex;flex-wrap:wrap;gap:4px 18px}
nav a{color:var(--muted);text-decoration:none;font-size:15px}nav a.on,nav a:hover{color:var(--text)}
main{max-width:860px;margin:0 auto;padding:28px 24px 48px}footer{max-width:860px;margin:0 auto;padding:16px 24px 40px;color:var(--muted);font-size:13px;border-top:1px solid var(--line)}
h1{font-size:28px;line-height:1.25;margin:0 0 12px}h2{font-size:20px;margin:36px 0 12px}h3{font-size:17px;margin:8px 0 6px;line-height:1.35}
a{color:var(--link)}p{margin:0 0 12px}ul,ol{margin:0 0 12px;padding-left:22px}li{margin-bottom:4px}
.lead{font-size:17px;color:var(--muted)}.meta{color:var(--muted);font-size:13.5px;margin:0}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 18px;margin:0 0 12px}
.card h3 a{color:var(--text);text-decoration:none}.card h3 a:hover{text-decoration:underline}.card p{margin-bottom:6px}
.row{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
.badge{display:inline-block;font-size:13px;font-weight:600;padding:2px 10px;border-radius:999px;text-decoration:none;white-space:nowrap}
.v-do{background:var(--do-bg);color:var(--do)}.v-optional{background:var(--opt-bg);color:var(--opt)}
.v-skip{background:var(--skip-bg);color:var(--skip)}.v-unclear{background:var(--unc-bg);color:var(--unc)}
.warn{background:var(--unc-bg);color:var(--unc);border-radius:10px;padding:12px 16px;margin:0 0 20px}.warn p:last-child{margin:0}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 8px}.chip{border:1px solid var(--line);background:var(--card);border-radius:999px;padding:5px 14px;text-decoration:none;color:var(--text);font-size:15px}
.chip small{color:var(--muted)}.chip.stub{color:var(--muted);background:none}
table{border-collapse:collapse;width:100%;margin:0 0 16px;font-size:15px}th,td{text-align:left;padding:7px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-weight:600;color:var(--muted);font-size:13.5px}code{font-size:14px;background:var(--line);padding:1px 5px;border-radius:4px}
input,select{font:inherit;padding:8px 12px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--text)}
.filters{display:flex;flex-wrap:wrap;gap:10px;margin:0 0 16px}.filters input{flex:1;min-width:200px}#results a{display:block;padding:6px 0}
dl{display:grid;grid-template-columns:max-content 1fr;gap:6px 18px;margin:0 0 16px;font-size:15px}dt{color:var(--muted)}dd{margin:0}
"""

FILTER_JS = """
const q=document.getElementById('q'),v=document.getElementById('v'),e=document.getElementById('e');
function run(){const t=q.value.toLowerCase();document.querySelectorAll('#rows tr').forEach(r=>{
const ok=(!t||r.dataset.text.includes(t))&&(!v.value||r.dataset.verdict===v.value)&&(!e.value||r.dataset.effect===e.value);
r.style.display=ok?'':'none';});}
[q,v,e].forEach(x=>x.addEventListener('input',run));
"""

SEARCH_JS = """
const box=document.getElementById('search'),res=document.getElementById('results');
box.addEventListener('input',()=>{const t=box.value.toLowerCase().trim();res.textContent='';if(t.length<2)return;
INDEX.filter(p=>p.text.includes(t)).slice(0,25).forEach(p=>{const a=document.createElement('a');a.href=p.url;
a.textContent=p.kind+': '+p.title;res.appendChild(a);});
if(!res.children.length)res.textContent='Nothing found.';});
"""


# ------------------------------------------------------------------ pages
def build():
    docs = load()
    claims, pairings, goals, foods = docs["claim"], docs["pairing"], docs["goal"], docs["food"]
    categories = docs["category"]
    if SITE.exists():
        shutil.rmtree(SITE)
    SITE.mkdir()
    write("style.css", CSS)
    index = []

    def ranked_pairings(ids):
        return sorted(ids, key=lambda p: (VERDICT_ORDER[pairings[p][0]["verdict"]], -pairing_best_tier(pairings[p][0], docs), p))

    def ranked_claims(ids):
        return sorted(ids, key=lambda c: (VERDICT_ORDER[claim_verdict(claims[c][0])], -int(claims[c][0]["tier"]), c))

    # claims
    for cid, (f, body) in claims.items():
        sec = sections(body)
        sources = "".join(f"<li>{inline(s)}</li>" for s in f.get("sources", [])) or "<li>None yet.</li>"
        part = []
        if f.get("pairing"):
            part.append(f'<a href="../pairings/{f["pairing"]}.html">{esc(pairing_title(pairings[f["pairing"]][0]))}</a>')
        part += [f'<a href="../goals/{g}.html">{esc(goals[g][0]["name"])}</a>' for g in f.get("goals", [])]
        conflicts = "".join(f'<li><a href="{c}.html">{esc(claims[c][0]["statement"])}</a></li>' for c in f.get("conflicts_with", []))
        practice = ""
        if f.get("action"):
            who = f" For: {esc(f['applies_to'])}." if f.get("applies_to") else ""
            practice = f'<p class="lead">In practice: {esc(f["action"])}.{who}</p>'
        content = f"""<p class="meta">Claim</p><h1>{esc(f['statement'])}</h1>{practice}
<div class="row">{badge(claim_verdict(f), '#caveats', claim=True)}<span class="meta">{claim_meta(f)}</span></div>
<h2>What was measured</h2>{markdown(sec.get('What was measured', ''))}
<h2 id="caveats">Caveats</h2>
<p><strong>What it does not show.</strong> {inline(' '.join((sec.get('What it does not show') or 'Not recorded yet.').split()))}</p>
<p><strong>Cautions.</strong> {inline(f['cautions'])}</p>
{('<p><strong>Conflicting claims.</strong></p><ul>' + conflicts + '</ul>') if conflicts else ''}
<h2>Evidence details</h2><dl>
<dt>Studied dose</dt><dd>{esc(f['dose'])}</dd><dt>Who was studied</dt><dd>{esc(f['population'])}</dd>
<dt>Tier</dt><dd>{f['tier']}: {esc(TIERS[int(f['tier'])])}</dd><dt>Design</dt><dd>{esc(f['design'])}</dd>
<dt>Measured</dt><dd>{OUTCOME[f['outcome']]}</dd><dt>Direction</dt><dd>{esc(f['direction'])}</dd>
<dt>Funding</dt><dd>{esc(f['funding'])}</dd><dt>How closely read</dt><dd>{REVIEW[f['review']]}, {esc(f['reviewed'])}</dd>
{('<dt>Part of</dt><dd>' + ', '.join(part) + '</dd>') if part else ''}</dl>
<h2>Sources</h2><ul>{sources}</ul>
<h2>Notes</h2>{markdown(sec.get('Notes', ''))}"""
        write(f"claims/{cid}.html", page(f["statement"], content, "../"))
        index.append({"kind": "Claim", "title": f["statement"], "url": f"claims/{cid}.html",
                      "text": (f["statement"] + " " + f.get("action", "") + " " + " ".join(f.get("subjects", []))).lower()})

    # pairings
    for pid, (f, body) in pairings.items():
        sec = sections(body)
        cards = "".join(claim_card(c, claims[c][0], "../") for c in ranked_claims(f["claims"]))
        caveats = ""
        for c in f["claims"]:
            cf, cbody = claims[c]
            missing = " ".join(sections(cbody).get("What it does not show", "").split())
            caution = "" if cf["cautions"] == "none known" else f" <strong>Caution:</strong> {inline(cf['cautions'])}"
            caveats += f'<li><a href="../claims/{c}.html">{esc(cf["statement"])}</a> does not show: {inline(missing)}{caution}</li>'
        content = f"""<p class="meta">Pairing: {esc(pairing_title(f))}</p><h1>{esc(f['action'])}</h1>
<div class="row">{badge(f['verdict'], '#caveats')}<span class="meta">For: {esc(f['applies_to'])}</span></div>
<h2>What to do</h2>{markdown(sec.get('What to do', ''))}
<p class="meta">Effect: {esc(f['effect'])}. Mechanism: {esc(f['mechanism'])}.</p>
<h2>Evidence</h2>{cards}
<h2 id="caveats">Caveats</h2><p>{esc(VERDICT_MEANING[f['verdict']])} <a href="../evidence.html">How verdicts and tiers work</a>.</p><ul>{caveats}</ul>
<h2>Open questions</h2>{markdown(sec.get('Open questions', ''))}"""
        write(f"pairings/{pid}.html", page(f["action"], content, "../", "Pairings"))
        index.append({"kind": "Pairing", "title": f["action"], "url": f"pairings/{pid}.html",
                      "text": (f["action"] + " " + pairing_title(f) + " " + pid + " " + f["applies_to"]).lower()})

    # goals
    def goal_pairings(gid):
        return ranked_pairings([p for p, (pf, _) in pairings.items()
                                if any(gid in claims[c][0].get("goals", []) for c in pf["claims"])])

    for gid, (f, body) in goals.items():
        sec = sections(body)
        gp = goal_pairings(gid)
        covered = {c for p in gp for c in pairings[p][0]["claims"]}
        loose = ranked_claims([c for c, (cf, _) in claims.items() if gid in cf.get("goals", []) and c not in covered])
        cards = "".join(pairing_card(p, pairings[p][0], pairings[p][1], docs, "../") for p in gp)
        cards += "".join(claim_card(c, claims[c][0], "../") for c in loose)
        content = f"""<p class="meta">{cap(f['kind'])}</p><h1>{esc(f['name'])}</h1>
<p class="lead">{inline(' '.join(sec.get('Scope', '').split()))}</p>
<div class="warn"><p><strong>Who should not follow general advice here.</strong> {inline(' '.join(sec.get('Who should not follow general advice here', '').split()))}</p></div>
<h2>What to do, strongest first</h2>{cards or '<p>No evidence checked yet. The research questions below are the to-do list.</p>'}
<h2>Questions still to research</h2>{markdown(sec.get('Questions to research', ''))}"""
        write(f"goals/{gid}.html", page(f["name"], content, "../", "Goals"))
        index.append({"kind": "Goal", "title": f["name"], "url": f"goals/{gid}.html", "text": (f["name"] + " " + gid).lower()})

    def chips(kind, up=""):
        out = []
        for gid, (f, _) in sorted(goals.items(), key=lambda kv: kv[1][0]["name"]):
            if f["kind"] != kind:
                continue
            n = len([c for c, (cf, _) in claims.items() if gid in cf.get("goals", [])])
            stub = "" if n else " stub"
            count = f" <small>{n}</small>" if n else ""
            out.append(f'<a class="chip{stub}" href="{up}goals/{gid}.html">{esc(f["name"])}{count}</a>')
        return '<div class="chips">' + "".join(out) + "</div>"

    goals_block = (f"<h2>Organs</h2>{chips('organ')}<h2>Protocols</h2>{chips('protocol')}"
                   '<p class="meta">The number is how many checked claims a goal has. Grey goals are research questions only.</p>')
    write("goals.html", page("Goals", "<h1>Goals</h1>" + goals_block, "", "Goals"))

    # foods
    for fid, (f, body) in foods.items():
        cards = "".join(pairing_card(p, pairings[p][0], pairings[p][1], docs, "../") for p in ranked_pairings(f.get("pairings", [])))
        content = f'<p class="meta">Food</p><h1>{esc(f["name"])}</h1>{markdown(body)}' + (f"<h2>Pairings</h2>{cards}" if cards else "")
        write(f"foods/{fid}.html", page(f["name"], content, "../", "Foods"))
        index.append({"kind": "Food", "title": f["name"], "url": f"foods/{fid}.html", "text": (f["name"] + " " + fid).lower()})

    # categories
    for cid, (f, body) in categories.items():
        cards = "".join(food_card(x, foods[x][0], foods[x][1], docs, ranked_claims(foods[x][0]["claims"]), "../") for x in f["foods"])
        text = "\n\n".join(f"## {name}\n\n{part}" for name, part in sections(body).items() if name != "What this is")
        intro = " ".join(sections(body).get("What this is", "").split())
        content = (f'<p class="meta">Category</p><h1>{esc(f["name"])}</h1><p class="lead">{inline(intro)}</p>'
                   f"<h2>The foods</h2>{cards}{markdown(text)}")
        write(f"categories/{cid}.html", page(f["name"], content, "../", f["name"]))
        index.append({"kind": "Category", "title": f["name"], "url": f"categories/{cid}.html", "text": (f["name"] + " " + cid).lower()})
    category_list = "".join(f'<a class="chip" href="categories/{cid}.html">{esc(f["name"])} <small>{len(f["foods"])}</small></a>'
                            for cid, (f, _) in categories.items())
    food_list = "".join(f'<a class="chip" href="foods/{fid}.html">{esc(f["name"])}</a>' for fid, (f, _) in foods.items())
    write("foods.html", page("Foods", f'<h1>Foods</h1><h2>Categories</h2><div class="chips">{category_list}</div>'
                             f'<h2>All foods</h2><div class="chips">{food_list}</div>'
                             '<p class="meta">Food pages are written by hand from the claims. More will follow as notes are converted.</p>', "", "Foods"))

    # explorer
    rows = ""
    for pid in ranked_pairings(list(pairings)):
        f = pairings[pid][0]
        text = esc((f["action"] + " " + pairing_title(f) + " " + pid + " " + f["applies_to"]).lower())
        rows += (f'<tr data-text="{text}" data-verdict="{f["verdict"]}" data-effect="{f["effect"]}">'
                 f'<td><a href="pairings/{pid}.html">{esc(f["action"])}</a><br><span class="meta">{esc(pairing_title(f))}</span></td><td>{badge(f["verdict"], f"pairings/{pid}.html#caveats")}</td>'
                 f'<td>{esc(f["effect"])}</td><td>{pairing_best_tier(f, docs)}</td><td>{esc(f["applies_to"])}</td></tr>')
    options = "".join(f'<option value="{k}">{v}</option>' for k, v in VERDICT_LABEL.items())
    content = f"""<h1>Pairings</h1><p class="lead">Foods that change what the body takes up from each other, or the response to a meal.</p>
<div class="filters"><input id="q" type="search" placeholder="Filter by food, for example tea or iron" aria-label="Filter pairings">
<select id="v" aria-label="Verdict"><option value="">Any verdict</option>{options}</select>
<select id="e" aria-label="Effect"><option value="">Enhances or inhibits</option><option value="enhances">Enhances</option><option value="inhibits">Inhibits</option></select></div>
<table><thead><tr><th>What to do</th><th>Verdict</th><th>Effect</th><th>Best tier</th><th>For</th></tr></thead><tbody id="rows">{rows}</tbody></table>
<script>{FILTER_JS}</script>"""
    write("explorer.html", page("Pairings", content, "", "Pairings"))

    # evidence
    tier_rows = "".join(f"<tr><td>{i}</td><td>{esc(t)}</td></tr>" for i, t in enumerate(TIERS))
    verdict_rows = "".join(f'<tr><td><span class="badge v-{k}">{VERDICT_LABEL[k]}</span></td><td>{esc(VERDICT_MEANING[k])}</td></tr>' for k in VERDICT_LABEL)
    content = f"""<h1>How to read this</h1>
<p class="lead">Every verdict is a shortcut. Click it and you land on the caveats behind it.</p>
<h2>Verdicts</h2><table><tbody>{verdict_rows}</tbody></table>
<p>A verdict judges an action and always says who it is for. It is set by hand from the claims behind it.</p>
<h2>Claims</h2><p>A claim is a statement that a study tested. Its label follows from its tier and direction.</p>
<table><tbody>{''.join(f'<tr><td><span class="badge v-{k}">{CLAIM_LABEL[k]}</span></td><td>{esc(CLAIM_MEANING[k])}</td></tr>' for k in CLAIM_LABEL)}</tbody></table>
<h2>Evidence tiers</h2><table><thead><tr><th>Tier</th><th>Kind of evidence</th></tr></thead><tbody>{tier_rows}</tbody></table>
<p>A tier says how strong the kind of evidence is. It does not say the effect is large. Higher absorption is not a health benefit until someone measures one.</p>
<h2>How closely a source was read</h2><ul>{''.join(f'<li><strong>{esc(k)}</strong>: {esc(v)}</li>' for k, v in REVIEW.items())}</ul>
<p>{esc(DISCLAIMER)}</p>"""
    write("evidence.html", page("How to read this", content, "", "How to read this"))

    # priorities
    write("priorities.html", page("Priorities", markdown((ROOT / "PRIORITIES.md").read_text(encoding="utf-8")), "", "Priorities"))

    # home
    top = "".join(pairing_card(p, pairings[p][0], pairings[p][1], docs, "") for p in ranked_pairings(list(pairings))
                  if pairings[p][0]["verdict"] == "do")
    top += "".join(claim_card(c, claims[c][0], "") for c in ranked_claims(
        [c for c, (cf, _) in claims.items() if cf.get("action") and claim_verdict(cf) == "do"]))
    stats = f"{len(claims)} claims, {len(pairings)} pairings, {len(goals)} goals, {len(foods)} foods"
    index_json = json.dumps(index).replace("</", "<\\/")
    content = f"""<h1>Food &amp; health</h1>
<p class="lead">Which foods, how much, and what to eat them with. Every piece of advice links to the evidence and the caveats behind it.</p>
<div class="filters"><input id="search" type="search" placeholder="Search a food, goal or claim" aria-label="Search"></div><div id="results"></div>
{goals_block}
<h2>Do this</h2><p class="meta">Actions with outcome evidence, for the group named on each card. <a href="explorer.html">All {len(pairings)} pairings</a></p>{top}
<p class="meta">{stats}. <a href="evidence.html">How verdicts and tiers work</a></p>
<script>const INDEX={index_json};{SEARCH_JS}</script>"""
    write("index.html", page("Home", content, "", "Home"))

    # every internal link must resolve
    broken = []
    for path in SITE.rglob("*.html"):
        for target in re.findall(r'href="([^"#]+)(?:#[^"]*)?"', path.read_text(encoding="utf-8")):
            if not target.startswith(("http://", "https://")) and not (path.parent / target).resolve().exists():
                broken.append(f"{path.relative_to(SITE)} -> {target}")
    for line in broken:
        print("BROKEN LINK", line)
    print(f"built {len(list(SITE.rglob('*.html')))} pages in site/ ({stats}), {len(broken)} broken links")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(build())
