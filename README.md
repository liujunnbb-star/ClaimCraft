# ClaimCraft

**Before filing a Chinese patent: does your claim set have a numbering gap, a forward reference, or a multiple dependent claim referencing another multiple dependent claim?**

ClaimCraft is an agent skill and offline Python checker for Chinese patent claims (`权利要求书`). It parses claims, builds the dependency tree, and reports formal defects: numbering, claim 1 dependent, self/forward/unknown references, multiple-dependent-on-multiple-dependent, missing `其特征在于`, uncertain wording, possible missing antecedent basis for `所述/上述`, and reference numerals absent from the description.

> **Formal checks only — not legal advice.** A patent attorney or patent agent should review the final claims. The rules are heuristics; confirm against the current Chinese Patent Examination Guidelines.

## Try it locally

Run from the repository root with Python 3.9+. Only the standard library is required.

```sh
python skills/claim-craft/scripts/claim_craft.py scan demo/patent.md
python skills/claim-craft/scripts/claim_craft.py audit demo/patent.md --out demo/preview
```

Open `demo/preview/report.html`. The synthetic demo deliberately contains a forward reference, a multiple-dependent-on-multiple-dependent error, a missing antecedent basis, uncertain wording, an independent claim without `其特征在于`, and a reference numeral not in the description. The audit reports **2 ERROR, 5 WARN, 0 INFO** and exits with code 2.

## What it checks

| Severity | Checks |
|---|---|
| ERROR | numbering gap/duplicate, claim 1 dependent, self/forward/unknown reference, multiple dependent referencing multiple dependent, missing independent claim, orphan claim |
| WARN | possible missing antecedent basis (`所述/上述`), uncertain wording (`大约`, `优选`, `例如`, `等等`, `必要时`, ...), independent claim missing `其特征在于`, reference numeral absent from description |
| INFO | dependent claim missing `其特征在于`, more than 10 claims, no description supplied |

See [the rules reference](skills/claim-craft/references/rules.md) for every code and limitation.

## Use with an agent

Copy the whole `skills/claim-craft` directory into the agent's skill directory, such as `$CODEX_HOME/skills` or `~/.codex/skills` for Codex. For a Claude Code project use `.claude/skills`. Start a new session and try:

> Use $claim-craft to check my Chinese patent claims for numbering, dependency, antecedent basis, and wording issues. Show the dependency tree and suggest minimal formal fixes. Do not rewrite the technical scope without asking.

## Commands and exit codes

```sh
python skills/claim-craft/scripts/claim_craft.py scan <claims file>
python skills/claim-craft/scripts/claim_craft.py audit <claims file> [--description <file>] --out <report-dir>
```

| Exit code | Meaning |
|---:|---|
| 0 | No ERROR and no WARN (INFO allowed) |
| 1 | At least one WARN and no ERROR |
| 2 | At least one ERROR, or invalid input/usage |

## Scope and limitations

- Offline, Python standard library only, no network.
- Formal heuristic checks only; not a legal opinion and not novelty/inventive-step/infringement analysis.
- Antecedent-basis and wording checks may have false positives/negatives; review them manually.
- Reports contain claim text; keep private patent drafts local.

## License

MIT. The demo is synthetic and contains no private data.
