# ClaimCraft rules

ClaimCraft performs **formal, heuristic checks** on Chinese patent claims. It is not
legal advice, does not assess novelty, inventive step, clarity of scope, or
infringement, and does not replace a patent attorney or patent agent. Rules are
heuristics; confirm them against the current Chinese Patent Examination Guidelines.

## Parsing

- A document may contain a `权利要求书` heading and a `说明书` heading. Claims are read
  from after `权利要求书` until `说明书`/`说明书摘要`/`摘要`/`附图说明` or EOF. If no
  `权利要求书` heading exists, the whole file is treated as claims until such a stop
  heading.
- A claim starts on a line matching `^\s*(?:权利要求\s*)?(\d+)\s*[.、．]\s*(.*)$`.
  Continuation lines are joined to the current claim with spaces; original line numbers
  are kept.
- If `--description` is supplied, it overrides the embedded description. Without either,
  description-support checks are skipped and INFO `NO_DESCRIPTION` is reported.
- Full-width digits are normalized to ASCII for claim numbering.

## Dependency detection

A claim is dependent when it starts with a reference phrase such as:

- `根据权利要求1所述的...`
- `如权利要求1或2所述的...`
- `根据权利要求1至3中任一项所述的...`
- `根据权利要求1-3中任一项所述的...`
- `权利要求1所述的...`

References may be individual numbers or ranges (`至`, `到`, `~`, `～`, `-`, `—`) and
lists (`或`, `、`, `,`, `，`, `和`). A claim with more than one distinct referenced claim
is a multiple dependent claim. `所述` in the dependency phrase itself is not checked as
an antecedent-basis marker.

## Errors

| Code | Meaning | Suggested action |
|---|---|---|
| `DUPLICATE_CLAIM_NUMBER` | same claim number appears more than once | renumber continuously from 1 |
| `MISSING_CLAIM_NUMBER` | gap in numbering | renumber continuously |
| `CLAIM_NUMBERING` | claims do not start at 1 | renumber from 1 |
| `CLAIM1_DEPENDENT` | claim 1 is dependent | make claim 1 independent |
| `SELF_REFERENCE` | claim references itself | reference an earlier claim |
| `FORWARD_REFERENCE` | claim references a later claim | reference only earlier claims |
| `UNKNOWN_REFERENCE` | referenced claim number does not exist | fix the number |
| `MULTIPLE_ON_MULTIPLE` | multiple dependent claim references another multiple dependent claim | redraft as single dependent claims or an independent claim |
| `NO_REFERENCE` | dependent claim has no valid reference number | fix the reference phrase or make it independent |
| `NO_INDEPENDENT_CLAIM` | no independent claim found | add at least one independent claim |
| `ORPHAN_CLAIM` | dependency chain does not reach an independent claim | check the reference chain |
| `EMPTY_CLAIM` | claim number has no text | write the claim body or remove it |

## Warnings and info

| Code | Severity | Meaning |
|---|---|---|
| `MISSING_CHARACTERIZED` | WARN (independent) / INFO (dependent) | claim has no `其特征在于` |
| `PROHIBITED_WORD` | WARN | possible uncertain/prohibited wording: `大约`, `左右`, `最好`, `优选`, `尤其是`, `例如`, `等等`, `必要时`, `基本上`, `大概`, `差不多`, `或许`, `可能是`, `约为`, `约等于`, or `约` followed by a number/Chinese numeral. `约定`/`约束` are not flagged |
| `ANTECEDENT_BASIS` | WARN | `所述/上述` term not found earlier in the same claim or in its parent claims (heuristic; review manually) |
| `REFERENCE_NUMERAL` | WARN | reference numeral `(N)` in a claim not found as `(N)`/`（N）` in the description |
| `MANY_CLAIMS` | INFO | more than 10 claims; may incur additional official fees in China |
| `NO_DESCRIPTION` | INFO | no description supplied; description-support checks skipped |

## Antecedent-basis heuristic

After each `所述`/`上述`, ClaimCraft takes up to 12 characters, stops at common verbs,
particles and punctuation, and trims trailing particles. It then checks whether the term
appears before the marker in the same claim or anywhere in the parent claims (transitive
ancestors). Examples:

- `所述处理器用于处理数据` -> term `处理器`
- `所述第一连接件` -> term `第一连接件`
- `所述至少一个处理器` -> term `至少一个处理器`
- `所述壳体上` -> term `壳体`

Chinese word segmentation is inherently ambiguous without a domain dictionary. A warning
means "review this", not "this is definitely wrong"; a clean result does not prove
antecedent basis for every term.

## Limitations

- Formal heuristics only; no legal opinion, no novelty/inventive-step/infringement analysis.
- No full support-in-description analysis beyond reference numerals and the antecedent heuristic.
- No claim-category consistency (method vs apparatus), no unity analysis, no clarity/scope review.
- Wording lists are conservative and not exhaustive.
- Reports contain claim text; keep private patent drafts local.
