---
name: claim-craft
description: "Formal checks for Chinese patent claims (权利要求书): numbering gaps/duplicates, claim 1 dependent, forward/self/unknown references, multiple dependent claim referencing another multiple dependent claim, missing 其特征在于, uncertain wording such as 大约/左右/最好/优选/例如/等等/必要时, missing antecedent basis for 所述/上述 terms, and reference numerals not found in the description. Use for 专利权利要求检查、权利要求书形式审查、从属权利要求引用关系、多项从属、所述缺少引用基础、附图标记核对、patent claim check, Chinese patent claims or antecedent basis review."
---

# ClaimCraft

Run formal, offline checks on Chinese patent claims before filing or review. This is **not legal advice**, not a novelty/inventive-step analysis, and not a substitute for a patent attorney or patent agent.

1. Identify the claims file (UTF-8 text/Markdown) and, if available, the description. A document may contain `权利要求书` and `说明书` sections; `--description` can override the embedded description.
2. List parsed claims and dependencies:

   ```sh
   python "<skill>/scripts/claim_craft.py" scan patent.md
   ```

3. Run the audit into a dedicated report directory:

   ```sh
   python "<skill>/scripts/claim_craft.py" audit patent.md --out "<report-dir>"
   ```

   Exit codes: `0` no ERROR/WARN, `1` at least one WARN, `2` at least one ERROR or invalid input.
4. Triage ERROR first: numbering gaps/duplicates, claim 1 dependent, forward/self/unknown references, multiple dependent claim referencing another multiple dependent claim, missing independent claim. These are formal defects that usually must be fixed before filing.
5. Review WARN items: missing antecedent basis for `所述/上述` terms, uncertain wording, independent claim missing `其特征在于`, reference numerals absent from the description. Treat the antecedent-basis and wording checks as **possible** issues: the term extraction is heuristic, so read the claim and confirm.
6. Do not invent technical features, broaden or narrow the scope, rewrite claims substantively, renumber claims, or delete claims without user confirmation. Suggest minimal formal fixes (e.g. renumbering, changing a reference, replacing a vague word) and explain the effect. Recommend review by a patent attorney/agent.
7. If edits were requested, apply minimal changes and rerun. Report in the user's language: claim map, dependency tree, each issue with claim number and line, suggested action, and the disclaimer that this is formal checking only. Keep reports local.

See [the rules reference](references/rules.md) for every check and its limitations.
