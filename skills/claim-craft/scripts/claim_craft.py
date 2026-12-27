"""ClaimCraft | formal checks for Chinese patent claims.

Offline, Python 3.9+ standard library only. This is a formal consistency checker,
not legal advice and not a novelty/infringement analysis.
"""
import argparse
import json
import re
import sys
from html import escape
from pathlib import Path

SEV_ORDER = {"ERROR": 0, "WARN": 1, "INFO": 2}
FULLWIDTH_DIGITS = str.maketrans("０１２３４５６７８９", "0123456789")
CLAIM_START_RE = re.compile(r"^\s*(?:权利要求\s*)?(\d+)\s*[.、．]\s*(.*)$")
CLAIMS_HEADING_RE = re.compile(r"^\s*#*\s*权利要求书\s*[:：]?\s*$")
STOP_HEADING_RE = re.compile(r"^\s*#*\s*(?:说明书摘要|说明书|摘要|附图说明)\s*[:：]?\s*$")
DESCRIPTION_HEADING_RE = re.compile(r"^\s*#*\s*说明书\s*[:：]?\s*$")
REF_PREFIX_RE = re.compile(
    r"^\s*(?:根据|如|按照)?\s*权利要求\s*"
    r"(\d+(?:\s*(?:或|至|到|~|～|-|—|、|,|，|和)\s*\d+)*)"
    r"\s*(?:中任一项)?\s*(?:所述|中)?"
)
REF_TOKEN_RE = re.compile(r"(\d+)\s*(?:至|到|~|～|-|—)\s*(\d+)|(\d+)")
NUMERAL_RE = re.compile(r"[（(]\s*(\d+[A-Za-z]?)\s*[)）]")
ANTECEDENT_MARK_RE = re.compile(r"(?:所述|上述)")
TERM_HEAD_RE = re.compile(r"的?([\u4e00-\u9fa5A-Za-z0-9]{1,12})")
TERM_STOPS = [
    "用于", "包括", "连接", "设置于", "设置", "安装", "固定", "具有", "位于",
    "套设", "铰接", "焊接", "通过", "根据", "大约", "左右", "优选", "每隔",
    "采样", "获取", "调节", "加热", "处理", "检测", "存储", "接收", "发送",
    "输出", "输入", "对", "将", "在", "中", "内", "上", "下", "的", "和",
    "与", "及", "或", "为", "是", "其", "该", "所述", "上述", "还", "也",
    "均", "都", "使", "被", "由", "向", "从", "当", "每", "，", "。",
    "；", "、", "：", "（", "）", "(", ")", " ",
]
PROHIBITED_RE = re.compile(
    r"大约|左右|最好|优选|尤其是|例如|等等|必要时|基本上|大概|差不多|"
    r"或许|可能是|约为|约等于|约(?=为|是|\d|[一二三四五六七八九十百千万])"
)


def issue(severity, code, claim=None, line=None, message="", context="", hint=""):
    return {
        "severity": severity, "code": code, "claim": claim, "line": line,
        "message": message, "context": context, "hint": hint,
    }


def read_text(path):
    return Path(path).read_text(encoding="utf-8-sig", errors="replace")


def split_sections(text):
    lines = [line.translate(FULLWIDTH_DIGITS) for line in text.splitlines()]
    claims_heading = None
    for index, line in enumerate(lines):
        if CLAIMS_HEADING_RE.match(line):
            claims_heading = index
            break
    if claims_heading is not None:
        start = claims_heading + 1
        stop = len(lines)
        for index in range(start, len(lines)):
            if STOP_HEADING_RE.match(lines[index]):
                stop = index
                break
        claim_lines = [(index + 1, lines[index]) for index in range(start, stop)]
        description_lines = None
        for index in range(start, len(lines)):
            if DESCRIPTION_HEADING_RE.match(lines[index]):
                description_lines = lines[index + 1:]
                break
        if description_lines is None and stop < len(lines):
            description_lines = lines[stop + 1:]
        return claim_lines, description_lines
    start = 0
    stop = len(lines)
    for index, line in enumerate(lines):
        if STOP_HEADING_RE.match(line):
            stop = index
            break
    claim_lines = [(index + 1, lines[index]) for index in range(start, stop)]
    description_lines = None
    for index, line in enumerate(lines):
        if DESCRIPTION_HEADING_RE.match(line):
            description_lines = lines[index + 1:]
            break
    if description_lines is None and stop < len(lines):
        description_lines = lines[stop + 1:]
    return claim_lines, description_lines


def parse_claims(claim_lines):
    claims = []
    current = None
    for line_no, raw in claim_lines:
        match = CLAIM_START_RE.match(raw)
        if match:
            if current is not None:
                claims.append(finalize_claim(current))
            current = {
                "number": int(match.group(1)), "line": line_no,
                "block": [(line_no, match.group(2))],
            }
        elif current is not None:
            current["block"].append((line_no, raw))
    if current is not None:
        claims.append(finalize_claim(current))
    return claims


def finalize_claim(raw):
    block = raw["block"]
    text = " ".join(part.strip() for _, part in block if part.strip())
    end_line = max((line_no for line_no, part in block if part.strip()), default=raw["line"])
    return {
        "number": raw["number"], "line": raw["line"], "end_line": end_line,
        "block": block, "text": text,
    }


def parse_references(text):
    match = REF_PREFIX_RE.match(text)
    if not match:
        return False, [], 0
    references = []
    for token in REF_TOKEN_RE.finditer(match.group(1)):
        if token.group(1) and token.group(2):
            start, end = int(token.group(1)), int(token.group(2))
            if start > end:
                start, end = end, start
            references.extend(range(start, end + 1))
        elif token.group(3):
            references.append(int(token.group(3)))
    return True, sorted(set(references)), match.end()


def find_line(block, snippet, fallback):
    if snippet:
        for line_no, part in block:
            if snippet in part:
                return line_no
    return fallback


def extract_term(after):
    match = TERM_HEAD_RE.match(after)
    if not match:
        return ""
    candidate = match.group(1)
    cut = len(candidate)
    for stop in TERM_STOPS:
        start = 0
        while True:
            index = candidate.find(stop, start)
            if index == -1:
                break
            after_stop = candidate[index + len(stop):index + len(stop) + 1]
            noun_suffix = after_stop in ("器", "机", "模", "块", "单", "元", "件", "装", "置", "系", "统")
            if (stop in ("处理", "检测", "存储", "接收", "发送", "输出", "输入",
                         "调节", "加热", "采样", "获取") and noun_suffix):
                start = index + 1
                continue
            if stop == "连接" and after_stop in ("件", "器", "线", "管", "点", "口"):
                start = index + 1
                continue
            if stop in ("安装", "设置") and after_stop in ("件", "座", "架", "板", "器"):
                start = index + 1
                continue
            if index > 0 and index < cut:
                cut = index
            break
    term = candidate[:cut].strip().rstrip("还也都均可会不未已")
    return term if len(term) >= 2 else ""


def analyze_claims(claims, source, description, description_used):
    issues = []
    if not claims:
        raise ValueError("no claims found")

    numbers = [claim["number"] for claim in claims]
    claims_by_number = {}
    for claim in claims:
        number = claim["number"]
        if number in claims_by_number:
            issues.append(issue(
                "ERROR", "DUPLICATE_CLAIM_NUMBER", number, claim["line"],
                f"claim number {number} appears more than once",
                hint="Renumber the claims continuously from 1.",
            ))
        else:
            claims_by_number[number] = claim

    if numbers and numbers[0] != 1:
        issues.append(issue(
            "ERROR", "CLAIM_NUMBERING", numbers[0], claims[0]["line"],
            f"claims start at {numbers[0]} instead of 1",
            hint="Number the claims continuously from 1.",
        ))
    if numbers:
        missing = [n for n in range(1, max(numbers) + 1) if n not in claims_by_number]
        if missing:
            issues.append(issue(
                "ERROR", "MISSING_CLAIM_NUMBER", None, claims[0]["line"],
                "claim numbering has a gap; missing: " + ", ".join(str(n) for n in missing),
                hint="Renumber the claims continuously from 1.",
            ))

    claim_info = {}
    for claim in claims:
        number = claim["number"]
        text = claim["text"]
        independent_prefix, references, prefix_end = parse_references(text)
        dependent = independent_prefix
        multiple = dependent and len(references) > 1
        characterized = "其特征在于" in text
        info = {
            "number": number, "line": claim["line"], "end_line": claim["end_line"],
            "text": text, "block": claim["block"], "independent": not dependent,
            "references": references, "multiple_dependent": multiple,
            "characterized": characterized, "parents": [], "prefix_end": prefix_end,
        }
        if not text.strip():
            issues.append(issue(
                "ERROR", "EMPTY_CLAIM", number, claim["line"],
                f"claim {number} has no text",
                hint="Write the claim body or remove the empty number.",
            ))
        if dependent and not references:
            issues.append(issue(
                "ERROR", "NO_REFERENCE", number, claim["line"],
                f"dependent claim {number} has no valid referenced claim number",
                hint="Write e.g. 根据权利要求1所述的... or make the claim independent.",
            ))
        claim_info.setdefault(number, info)

    if claims_by_number.get(1) and not claim_info[1]["independent"]:
        issues.append(issue(
            "ERROR", "CLAIM1_DEPENDENT", 1, claims_by_number[1]["line"],
            "claim 1 must be an independent claim",
            hint="Make claim 1 independent; dependent claims must reference an earlier claim.",
        ))

    for claim in claims:
        info = claim_info[claim["number"]]
        number = info["number"]
        if info["independent"]:
            if not info["characterized"]:
                issues.append(issue(
                    "WARN", "MISSING_CHARACTERIZED", number, info["line"],
                    f"independent claim {number} has no '其特征在于'",
                    context=info["text"][:120],
                    hint="Independent claims normally include 其特征在于 to define the distinguishing feature.",
                ))
        else:
            if not info["characterized"]:
                issues.append(issue(
                    "INFO", "MISSING_CHARACTERIZED", number, info["line"],
                    f"dependent claim {number} has no '其特征在于'",
                    context=info["text"][:120],
                    hint="Check whether the dependent claim intentionally omits the characterizing clause.",
                ))
            parents = []
            for ref in info["references"]:
                if ref == number:
                    issues.append(issue(
                        "ERROR", "SELF_REFERENCE", number, info["line"],
                        f"claim {number} references itself",
                        hint="A dependent claim must reference an earlier claim.",
                    ))
                elif ref > number:
                    issues.append(issue(
                        "ERROR", "FORWARD_REFERENCE", number, info["line"],
                        f"claim {number} references later claim {ref}",
                        hint="Dependent claims may only reference earlier claims.",
                    ))
                elif ref not in claims_by_number:
                    issues.append(issue(
                        "ERROR", "UNKNOWN_REFERENCE", number, info["line"],
                        f"claim {number} references claim {ref}, which does not exist",
                        hint="Fix the referenced claim number.",
                    ))
                else:
                    parents.append(ref)
            info["parents"] = parents
            if info["multiple_dependent"]:
                for parent in parents:
                    parent_info = claim_info.get(parent)
                    if parent_info and parent_info["multiple_dependent"]:
                        issues.append(issue(
                            "ERROR", "MULTIPLE_ON_MULTIPLE", number, info["line"],
                            f"multiple dependent claim {number} references multiple dependent claim {parent}",
                            hint="A multiple dependent claim may not serve as a basis for another multiple dependent claim; "
                                 "redraft as single dependent claims or an independent claim.",
                        ))

    if not any(info["independent"] for info in claim_info.values()):
        issues.append(issue(
            "ERROR", "NO_INDEPENDENT_CLAIM", None, claims[0]["line"],
            "no independent claim found",
            hint="At least one independent claim is required.",
        ))

    depths = {}
    parent_text = {}
    full_text = {}
    for claim in claims:
        info = claim_info[claim["number"]]
        if info["independent"]:
            depths[info["number"]] = 0
            parent_text[info["number"]] = ""
            full_text[info["number"]] = info["text"]
        else:
            parent_depths = [
                depths[p] for p in info["parents"]
                if p in depths and depths[p] is not None
            ]
            if parent_depths:
                depths[info["number"]] = max(parent_depths) + 1
            else:
                depths[info["number"]] = None
                if info["parents"]:
                    issues.append(issue(
                        "ERROR", "ORPHAN_CLAIM", info["number"], info["line"],
                        f"claim {info['number']} does not depend on a valid independent claim",
                        hint="Check the referenced claim numbers.",
                    ))
            parent_text[info["number"]] = " ".join(
                full_text[p] for p in info["parents"] if p in full_text
            )
            full_text[info["number"]] = (
                info["text"] + (" " + parent_text[info["number"]] if parent_text[info["number"]] else "")
            )

    for claim in claims:
        info = claim_info[claim["number"]]
        number = info["number"]
        seen_terms = set()
        for match in ANTECEDENT_MARK_RE.finditer(info["text"]):
            if info["prefix_end"] and match.start() < info["prefix_end"]:
                continue
            term = extract_term(info["text"][match.end():match.end() + 16])
            if not term or term in seen_terms:
                continue
            same_claim_before = info["text"][:match.start()]
            if term in same_claim_before or term in parent_text.get(number, ""):
                continue
            seen_terms.add(term)
            marker = match.group(0)
            line = find_line(info["block"], marker + term, info["line"])
            start = max(0, match.start() - 12)
            end = min(len(info["text"]), match.end() + 24)
            issues.append(issue(
                "WARN", "ANTECEDENT_BASIS", number, line,
                f"possible missing antecedent basis: '{marker}{term}' is not introduced earlier in claim {number} or its parent claims",
                context=info["text"][start:end],
                hint="Introduce the term before using 所述/上述, or confirm it is defined in a parent claim.",
            ))

        for line_no, part in info["block"]:
            for match in PROHIBITED_RE.finditer(part):
                start = max(0, match.start() - 10)
                end = min(len(part), match.end() + 16)
                issues.append(issue(
                    "WARN", "PROHIBITED_WORD", number, line_no,
                    f"possible uncertain/prohibited wording in claim {number}: '{match.group(0)}'",
                    context=part[start:end].strip(),
                    hint="Claims should avoid vague words such as 大约/左右/最好/优选/例如/等等/必要时; "
                         "state a definite technical feature or move the detail to the description.",
                ))

        if description_used:
            for numeral in sorted({m.group(1) for m in NUMERAL_RE.finditer(info["text"])}):
                pattern = re.compile(r"[（(]\s*" + re.escape(numeral) + r"\s*[)）]")
                if pattern.search(description):
                    continue
                line = info["line"]
                for line_no, part in info["block"]:
                    if pattern.search(part):
                        line = line_no
                        break
                issues.append(issue(
                    "WARN", "REFERENCE_NUMERAL", number, line,
                    f"reference numeral ({numeral}) used in claim {number} was not found in the description",
                    context=info["text"][:120],
                    hint="Add the numeral to the description/drawings or remove it from the claim.",
                ))

    if len(claims) > 10:
        issues.append(issue(
            "INFO", "MANY_CLAIMS", None, claims[0]["line"],
            f"{len(claims)} claims found; more than 10 claims may incur additional official fees in China",
            hint="Review whether claims beyond 10 are necessary.",
        ))
    if not description_used:
        issues.append(issue(
            "INFO", "NO_DESCRIPTION", None, None,
            "no description text available; description-support checks were skipped",
            hint="Pass --description or include a 说明书 section to enable reference-numeral support checks.",
        ))

    issues.sort(key=lambda item: (
        SEV_ORDER[item["severity"]], item.get("claim") or 0,
        item.get("line") or 0, item["code"],
    ))
    counts = {sev: sum(1 for item in issues if item["severity"] == sev) for sev in SEV_ORDER}
    max_depth = max((d for d in depths.values() if d is not None), default=0)
    tree_lines = []
    for claim in claims:
        info = claim_info[claim["number"]]
        depth = depths.get(info["number"])
        indent = "  " * (depth if depth is not None else 0)
        refs = ", ".join(str(r) for r in info["references"])
        kind = "independent" if info["independent"] else f"dependent <- [{refs}]"
        tree_lines.append(f"{indent}{info['number']}. ({kind})")
    ordered_claims = []
    for claim in claims:
        info = claim_info[claim["number"]]
        if info in ordered_claims:
            continue
        ordered_claims.append({
            "number": info["number"], "line": info["line"], "end_line": info["end_line"],
            "text": info["text"], "independent": info["independent"],
            "references": info["references"], "multiple_dependent": info["multiple_dependent"],
            "characterized": info["characterized"],
        })
    return {
        "summary": {
            "errors": counts["ERROR"], "warnings": counts["WARN"], "infos": counts["INFO"],
            "claims": len(claims), "independent": sum(1 for c in claim_info.values() if c["independent"]),
            "dependent": sum(1 for c in claim_info.values() if not c["independent"]),
            "multiple_dependent": sum(1 for c in claim_info.values() if c["multiple_dependent"]),
            "max_depth": max_depth, "description_used": description_used,
        },
        "claims": ordered_claims,
        "issues": issues,
        "tree": "\n".join(tree_lines),
    }


def render_html(report):
    def h(value):
        return escape(str(value), quote=True)

    summary = report["summary"]
    head = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ClaimCraft · Audit</title><style>
*{box-sizing:border-box}body{margin:0 auto;padding:5vw 4vw;max-width:1180px;
font:15px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif;color:#1d2733;background:#f7f4ec}
header{font:bold 13px/1.2 ui-monospace,Consolas,monospace;letter-spacing:2.4px;color:#1d4e89}
h1{font:normal clamp(30px,5vw,50px) Georgia,serif;margin:18px 0 6px;letter-spacing:-.5px}
p,small{color:#5d6672}code,pre{font-family:ui-monospace,Consolas,monospace}
.disclaimer{background:#fff8e6;border-left:4px solid #b7791f;padding:12px 16px;margin:16px 0;color:#5b4a22}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin:22px 0}
.card{background:#fff;border:1px solid #ddd6c8;border-radius:10px;padding:14px 16px}
.card b{display:block;font:700 28px/1.1 Georgia,serif;margin-bottom:4px}
.card span{font:600 11px/1.3 ui-monospace,Consolas,monospace;letter-spacing:1.2px;color:#6a7078}
.card.ERROR b{color:#b23a2a}.card.WARN b{color:#9a6a00}.card.INFO b{color:#2f5d8a}
section{margin:30px 0}h2{font:normal 24px/1.2 Georgia,serif;margin:0 0 12px}
table{width:100%;border-collapse:collapse;background:#fff;border:1px solid #ddd6c8;font-size:14px}
th,td{padding:10px 12px;border-bottom:1px solid #ece6d8;text-align:left;vertical-align:top}
th{background:#eee9dc;font:600 11px/1.3 ui-monospace,Consolas,monospace;
letter-spacing:1px;text-transform:uppercase;color:#565e68}
tr:last-child td{border-bottom:none}
.badge{display:inline-block;padding:2px 7px;border-radius:999px;font:700 11px/1.4 ui-monospace,Consolas,monospace}
.badge.ERROR{background:#f7dfd9;color:#9c2f20}.badge.WARN{background:#f6ecd0;color:#7c5600}
.badge.INFO{background:#e1ebf5;color:#275278}
.buttons{margin:0 0 12px}button{cursor:pointer;border:1px solid #cfc7b5;border-radius:7px;
margin:0 6px 6px 0;background:#fff;padding:8px 13px;font:600 12px/1 ui-monospace,Consolas,monospace}
button[aria-pressed=true]{background:#1d4e89;color:#fff;border-color:#1d4e89}
pre{margin:6px 0 0;white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px;color:#4c545c}
.tree{background:#fff;border:1px solid #ddd6c8;border-radius:10px;padding:14px 16px;
white-space:pre-wrap;font:13px/1.7 ui-monospace,Consolas,monospace;color:#2d3640}
.loc{font:12px/1.4 ui-monospace,Consolas,monospace;color:#565e68}
.table-wrap{overflow-x:auto}
@media(max-width:760px){th,td{padding:8px;font-size:13px}}
</style><header>◩ &nbsp; CLAIM CRAFT &nbsp; / &nbsp; AUDIT</header>
<h1>Are the claims formally consistent?</h1>
<p>Formal audit of <b>""" + str(summary["claims"]) + """</b> claim(s):
<b>""" + str(summary["independent"]) + """</b> independent,
<b>""" + str(summary["dependent"]) + """</b> dependent,
<b>""" + str(summary["multiple_dependent"]) + """</b> multiple dependent.</p>
<div class="disclaimer"><b>Formal checks only — not legal advice.</b> A patent attorney
or patent agent should review the final claims. The rules are heuristics and should be
checked against the current Chinese Patent Examination Guidelines.
<br><b>仅作形式检查，不构成法律意见。</b>最终权利要求应由专利代理师/律师审核；
规则为启发式检查，请以现行《专利审查指南》为准。</div>"""

    cards = '<div class="cards">'
    cards += f'<div class="card ERROR"><b>{summary["errors"]}</b><span>ERROR</span></div>'
    cards += f'<div class="card WARN"><b>{summary["warnings"]}</b><span>WARN</span></div>'
    cards += f'<div class="card INFO"><b>{summary["infos"]}</b><span>INFO</span></div>'
    cards += f'<div class="card"><b>{summary["claims"]}</b><span>CLAIMS</span></div>'
    cards += f'<div class="card"><b>{summary["independent"]}</b><span>INDEPENDENT</span></div>'
    cards += f'<div class="card"><b>{summary["dependent"]}</b><span>DEPENDENT</span></div>'
    cards += "</div>"

    claim_rows = []
    for claim in report["claims"]:
        issues_count = sum(1 for item in report["issues"] if item.get("claim") == claim["number"])
        kind = "independent" if claim["independent"] else "dependent"
        if claim["multiple_dependent"]:
            kind += " (multiple)"
        refs = ", ".join(str(ref) for ref in claim["references"]) or "—"
        excerpt = claim["text"][:90] + ("…" if len(claim["text"]) > 90 else "")
        claim_rows.append(
            f'<tr><td>{claim["number"]}</td><td>{h(kind)}</td><td>{h(refs)}</td>'
            f'<td>{"yes" if claim["characterized"] else "no"}</td>'
            f'<td>{issues_count}</td><td>{h(excerpt)}</td></tr>'
        )
    claims_html = (
        '<section><h2>Claim map</h2><div class="table-wrap"><table><thead><tr>'
        '<th>No.</th><th>Type</th><th>References</th><th>其特征在于</th><th>Issues</th>'
        '<th>Excerpt</th></tr></thead><tbody>' + "".join(claim_rows) + "</tbody></table></div></section>"
    )

    tree_html = '<section><h2>Dependency tree</h2><div class="tree">' + h(report["tree"]) + "</div></section>"

    buttons = '<div class="buttons">'
    for label in ("ALL", "ERROR", "WARN", "INFO"):
        pressed = "true" if label == "ALL" else "false"
        buttons += (f'<button class="filter" data-sev="{label}" aria-pressed="{pressed}" '
                    f'onclick="filterBy(this)">{label}</button>')
    buttons += "</div>"
    issue_rows = []
    for item in report["issues"]:
        claim_label = f"claim {item['claim']}" if item.get("claim") else "—"
        context = f'<pre>{h(item["context"])}</pre>' if item.get("context") else ""
        issue_rows.append(
            f'<tr data-sev="{h(item["severity"])}">'
            f'<td><span class="badge {h(item["severity"])}">{h(item["severity"])}</span></td>'
            f'<td><code>{h(item["code"])}</code></td><td>{h(claim_label)}</td>'
            f'<td>{h(item.get("line") or "—")}</td>'
            f'<td>{h(item["message"])}{context}</td><td>{h(item["hint"])}</td></tr>'
        )
    issues_html = (
        '<section id="issues"><h2>Issues</h2>' + buttons +
        '<div class="table-wrap"><table><thead><tr><th>Severity</th><th>Code</th>'
        '<th>Claim</th><th>Line</th><th>Finding</th><th>Suggested action</th>'
        '</tr></thead><tbody>'
        + ("".join(issue_rows) or '<tr><td colspan="6">No issues found.</td></tr>')
        + "</tbody></table></div></section>"
    )

    tail = """<div class="note">This report contains only formal heuristic checks on the
supplied text. It does not assess novelty, inventive step, clarity of scope, support in
the description beyond reference numerals, or infringement. Keep reports local.
<br><br>本报告仅对提供的文本做形式启发式检查，不评价新颖性、创造性、保护范围是否清楚、
除附图标记外的说明书支持问题或侵权问题。报告请留在本地。</div>
<script>function filterBy(b){document.querySelectorAll("button.filter").forEach(
x=>x.setAttribute("aria-pressed", x===b));document.querySelectorAll("#issues tbody tr").forEach(
r=>{r.hidden = b.dataset.sev!=="ALL" && r.dataset.sev!==b.dataset.sev;});}</script>
</html>"""
    return head + cards + claims_html + tree_html + issues_html + tail


def print_summary(report):
    summary = report["summary"]
    print(
        f"  ".join([
            f"ERROR {summary['errors']}", f"WARN {summary['warnings']}",
            f"INFO {summary['infos']}", f"CLAIMS {summary['claims']}",
            f"INDEPENDENT {summary['independent']}",
            f"MULTIPLE_DEP {summary['multiple_dependent']}",
        ])
    )
    for item in report["issues"]:
        if item["severity"] == "INFO":
            continue
        location = f"claim {item['claim']}" if item.get("claim") else "claims"
        if item.get("line"):
            location += f":{item['line']}"
        print(f"  {item['severity']:<5} {item['code']} {location} — {item['message']}")


def load_description(path):
    path = Path(path)
    if not path.exists():
        raise ValueError(f"description file not found: {path}")
    return path.read_text(encoding="utf-8-sig", errors="replace")


def scan_claims(claims):
    for claim in claims:
        independent_prefix, references, _ = parse_references(claim["text"])
        multiple = independent_prefix and len(references) > 1
        kind = "independent" if not independent_prefix else "dependent"
        if multiple:
            kind += " (multiple)"
        refs = ", ".join(str(ref) for ref in references) or "—"
        characterized = "yes" if "其特征在于" in claim["text"] else "no"
        print(
            f"{claim['number']}. lines {claim['line']}-{claim['end_line']} | {kind} "
            f"| refs: {refs} | 其特征在于: {characterized}"
        )
    print(f"Claims: {len(claims)}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    scan = sub.add_parser("scan", help="list parsed claims and dependencies")
    scan.add_argument("file", type=Path)
    audit_p = sub.add_parser("audit", help="run the formal claim audit")
    audit_p.add_argument("file", type=Path)
    audit_p.add_argument("--description", type=Path)
    audit_p.add_argument("--out", type=Path, default=Path("out"))
    args = parser.parse_args(argv)
    try:
        path = args.file
        if not path.exists() or not path.is_file():
            raise ValueError(f"claims file not found: {path}")
        text = read_text(path)
        claim_lines, embedded_description = split_sections(text)
        claims = parse_claims(claim_lines)
        if not claims:
            raise ValueError("no claims found (expected numbered lines like '1. ...')")
        if args.command == "scan":
            scan_claims(claims)
            return 0
        if args.description is not None:
            description = load_description(args.description)
        elif embedded_description is not None:
            description = "\n".join(embedded_description)
        else:
            description = ""
        description_used = bool(description.strip())
        report = analyze_claims(claims, path.name, description, description_used)
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (args.out / "report.html").write_text(render_html(report), encoding="utf-8")
        print_summary(report)
        if report["summary"]["errors"]:
            return 2
        if report["summary"]["warnings"]:
            return 1
        return 0
    except (OSError, ValueError) as error:
        print(f"Input error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
