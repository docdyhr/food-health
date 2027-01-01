# Schema

Every content file is Markdown with a front-matter block between `---` lines.
The front matter uses a small subset of YAML so the validator needs no
libraries:

- `key: value` on one line
- lists either inline, `key: [a, b]`, or as indented `- item` lines
- no nested mappings, no multi-line values

`id` must equal the file name without `.md`. Ids are lowercase with hyphens.

## Claim (`claims/`)

| Field | Required | Values |
|---|---|---|
| `id` | yes | file name |
| `type` | yes | `claim` |
| `statement` | yes | One sentence that could be true or false |
| `subjects` | yes | List of food or compound ids |
| `pairing` | no | Pairing id, when the claim is about a combination |
| `goals` | no | List of goal ids |
| `dose` | yes | Amount and form studied, or `not established` |
| `population` | yes | Who was studied, or `unknown` |
| `design` | yes | `in-vitro`, `animal`, `human-pk`, `human-trial`, `observational`, `meta-observational`, `rct`, `meta-rct`, `guideline`, `unknown` |
| `outcome` | yes | `absorption`, `biomarker`, `clinical`, `unknown` |
| `tier` | yes | 0 to 5, must match the table below |
| `direction` | yes | `supports`, `mixed`, `against`, `unknown` |
| `funding` | yes | Funder as stated in the paper, or `not recorded` |
| `review` | yes | `unverified`, `imported`, `abstract`, `full-text` |
| `reviewed` | yes | Date of last review, `YYYY-MM-DD` |
| `sources` | yes unless `unverified` | List of DOI or PubMed links |
| `cautions` | yes | Interactions and who should not, or `none known` |
| `conflicts_with` | no | List of claim ids that say the opposite |
| `verdict` | no | Overrides the derived verdict (see Verdicts) |
| `action` | no | One imperative sentence. With it, the site shows the claim as an action card |
| `applies_to` | no | Who the action is for |

### Outcome

- `absorption`: more of a compound reached blood, urine or the gut
- `biomarker`: a risk marker moved (LDL, blood pressure, gut bacteria counts)
- `clinical`: a disease or event happened more or less often

### Tier from design and outcome

| Design | Outcome | Tier |
|---|---|---|
| `unknown` | any | 0 |
| `in-vitro`, `animal` | any | 1 |
| `human-pk`, `human-trial` | any | 2 |
| `rct` | `absorption`, `biomarker` | 2 |
| `observational`, `meta-observational` | any | 3 |
| `rct` | `clinical` | 4 |
| `meta-rct`, `guideline` | any | 5 |

### Design

- `human-pk`: absorption study in people (what reaches blood or urine)
- `human-trial`: intervention in people that was not randomized, or where the
  abstract does not say
- `rct`: randomized, including randomized crossover

### Review status

- `unverified`: claim written down, no source checked. Tier must be 0.
- `imported`: carried over from an older note with its sources. Not re-read.
- `abstract`: source found, DOI checked, only the abstract read.
- `full-text`: methods and results read.

Raise the status only after doing the reading it names.

## Food (`foods/`)

`id`, `type: food`, `name`, `claims` (list), `pairings` (list, optional).

Body sections: Essence, How to use, Amount, Evidence (links to claims),
Traditional use (optional), Not yet checked, Who should ask a doctor first.

Traditional use says who used the food and for what, with a source. It is
history, never evidence, and must not say or suggest that the use works.

## Pairing (`pairings/`)

`id`, `type: pairing`, `action` (one imperative sentence, the card title on
the site), `a`, `b`, `effect` (`enhances` or `inhibits`), `verdict`, `applies_to` (who the verdict is for), `mechanism` (one line, or
`unknown`), `claims` (list).

`effect` describes the direction, not whether it is good: `enhances` raises
absorption of the target, `inhibits` lowers absorption or a response such as
the blood glucose rise. Calcium inhibiting oxalate absorption is welcome, tea
inhibiting iron absorption is not. A pairing page may list claims with
direction `against` when the popular claim did not hold up.

Body sections: What to do, What the evidence shows, Open questions.

## Goal (`goals/`)

`id`, `type: goal`, `name`, `kind` (`organ` or `protocol`), `status` (`stub`
or `active`), `claims` (list of every claim that names this goal).

Body sections: Scope, Who should not follow general advice here, Evidence,
Questions to research.

## Category (`categories/`)

`id`, `type: category`, `name`, `foods` (list of food ids, best supported
first).

A category groups food pages under a name people search for. It is not a grade.
Membership is stored only here, not on the food page. A food needs its own page
with at least one claim studied in people before it is added.

Body sections: What this is, How to use it, What did not hold up, Named in the
notes, not yet checked, Who should ask a doctor first. Every health statement
links to a claim, as on other pages.

## Verdicts

The site shows one plain verdict per pairing and per claim. Every verdict
links to the caveats behind it.

| Verdict | Shown as | Meaning |
|---|---|---|
| `do` | Do this | A health outcome or long-term marker supports it for the group named |
| `optional` | Optional | Plausible and cheap, but only absorption or short-term evidence |
| `skip` | Skip | The evidence read so far is against it |
| `unclear` | Unclear | Studies disagree, or nothing has been checked |

A pairing's verdict is set by hand, together with `applies_to`, and judges its
`action`. A claim is a statement, not an action, so the site words the same
four values as Holds up, Early evidence, Does not hold up and Unclear. A
claim's verdict is derived unless the claim sets one:

- `supports` with tier 3 or higher: `do`
- `supports` with tier 1 or 2: `optional`
- `mixed`, `unknown` or tier 0: `unclear`
- `against`: `skip`
