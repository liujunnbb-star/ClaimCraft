"""Tests for the ClaimCraft Chinese patent claim formal checker."""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "claim-craft" / "scripts" / "claim_craft.py"
spec = importlib.util.spec_from_file_location("claim_craft", SCRIPT)
cc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cc)


def audit_text(text, description=None):
    claim_lines, embedded = cc.split_sections(text)
    claims = cc.parse_claims(claim_lines)
    if description is not None:
        desc = description
    else:
        desc = "\n".join(embedded) if embedded is not None else ""
    return cc.analyze_claims(claims, "patent.md", desc, bool(desc.strip()))


def issues(report, severity=None, code=None, claim=None):
    return [
        item for item in report["issues"]
        if (severity is None or item["severity"] == severity)
        and (code is None or item["code"] == code)
        and (claim is None or item.get("claim") == claim)
    ]


def codes(report, severity=None):
    return [item["code"] for item in report["issues"] if severity is None or item["severity"] == severity]


class ClaimCraftTests(unittest.TestCase):
    def test_parse_claims_with_heading_and_description(self):
        text = """# 标题
## 权利要求书
1. 一种装置，其特征在于，包括壳体。
2. 根据权利要求1所述的装置，其特征在于，所述壳体为金属。
## 说明书
壳体为金属。
"""
        claim_lines, description = cc.split_sections(text)
        claims = cc.parse_claims(claim_lines)
        self.assertEqual([claim["number"] for claim in claims], [1, 2])
        self.assertEqual(claims[0]["line"], 3)
        self.assertEqual(claims[1]["line"], 4)
        self.assertIn("壳体为金属", "\n".join(description))
        self.assertNotIn("根据权利要求", "\n".join(description))

    def test_parse_multiline_claim(self):
        text = """权利要求书
1. 一种装置，其特征在于，
包括壳体和控制器。
2. 根据权利要求1所述的装置，其特征在于，所述壳体为金属。
"""
        claim_lines, _ = cc.split_sections(text)
        claims = cc.parse_claims(claim_lines)
        self.assertEqual(len(claims), 2)
        self.assertIn("包括壳体和控制器", claims[0]["text"])
        self.assertEqual(claims[0]["line"], 2)
        self.assertEqual(claims[0]["end_line"], 3)
        self.assertEqual(claims[1]["line"], 4)

    def test_numbering_duplicate_gap_and_start(self):
        duplicate = """1. 一种装置，其特征在于，包括壳体。
2. 根据权利要求1所述的装置，其特征在于，所述壳体为金属。
2. 根据权利要求1所述的装置，其特征在于，所述壳体为塑料。
"""
        report = audit_text(duplicate)
        self.assertIn("DUPLICATE_CLAIM_NUMBER", codes(report, "ERROR"))

        gap = """1. 一种装置，其特征在于，包括壳体。
2. 根据权利要求1所述的装置，其特征在于，所述壳体为金属。
4. 根据权利要求1所述的装置，其特征在于，所述壳体为塑料。
"""
        report = audit_text(gap)
        self.assertIn("MISSING_CLAIM_NUMBER", codes(report, "ERROR"))

        start = """2. 根据权利要求1所述的装置，其特征在于，所述壳体为金属。
"""
        report = audit_text(start)
        self.assertIn("CLAIM_NUMBERING", codes(report, "ERROR"))

    def test_reference_parsing_variants(self):
        cases = [
            ("根据权利要求1所述的装置，其特征在于，...", [1]),
            ("如权利要求1或2所述的装置，其特征在于，...", [1, 2]),
            ("根据权利要求1至3中任一项所述的装置，其特征在于，...", [1, 2, 3]),
            ("根据权利要求1-3中任一项所述的装置，其特征在于，...", [1, 2, 3]),
            ("根据权利要求1、2所述的装置，其特征在于，...", [1, 2]),
            ("权利要求1所述的装置，其特征在于，...", [1]),
        ]
        for text, expected in cases:
            dependent, references, _ = cc.parse_references(text)
            self.assertTrue(dependent, text)
            self.assertEqual(references, expected, text)
        dependent, references, _ = cc.parse_references("一种装置，其特征在于，包括壳体。")
        self.assertFalse(dependent)
        self.assertEqual(references, [])

    def test_claim1_dependent_and_no_independent(self):
        text = """1. 根据权利要求1所述的装置，其特征在于，所述壳体为金属。
"""
        report = audit_text(text)
        self.assertIn("CLAIM1_DEPENDENT", codes(report, "ERROR"))
        self.assertIn("SELF_REFERENCE", codes(report, "ERROR"))
        self.assertIn("NO_INDEPENDENT_CLAIM", codes(report, "ERROR"))

    def test_forward_self_unknown_reference(self):
        text = """1. 一种装置，其特征在于，包括壳体。
2. 根据权利要求3所述的装置，其特征在于，所述壳体为金属。
3. 根据权利要求3所述的装置，其特征在于，所述壳体为塑料。
"""
        report = audit_text(text)
        self.assertIn("FORWARD_REFERENCE", codes(report, "ERROR"))
        self.assertIn("SELF_REFERENCE", codes(report, "ERROR"))
        unknown = """1. 一种装置，其特征在于，包括壳体。
3. 根据权利要求2所述的装置，其特征在于，所述壳体为金属。
"""
        report = audit_text(unknown)
        self.assertIn("UNKNOWN_REFERENCE", codes(report, "ERROR"))

    def test_multiple_on_multiple(self):
        text = """1. 一种装置，其特征在于，包括壳体和控制器。
2. 根据权利要求1所述的装置，其特征在于，所述壳体为金属。
3. 根据权利要求1或2所述的装置，其特征在于，所述壳体为塑料。
4. 根据权利要求2或3所述的装置，其特征在于，所述壳体为木头。
"""
        report = audit_text(text)
        errors = issues(report, "ERROR", "MULTIPLE_ON_MULTIPLE")
        self.assertEqual([item["claim"] for item in errors], [4])

    def test_missing_characterized_severity(self):
        text = """1. 一种装置，包括壳体。
2. 根据权利要求1所述的装置，所述壳体为金属。
"""
        report = audit_text(text)
        missing = issues(report, code="MISSING_CHARACTERIZED")
        by_claim = {item["claim"]: item["severity"] for item in missing}
        self.assertEqual(by_claim.get(1), "WARN")
        self.assertEqual(by_claim.get(2), "INFO")

    def test_prohibited_words_and_false_positives(self):
        text = """1. 一种装置，其特征在于，所述壳体大约为圆形，优选采用金属，约5毫米厚，例如铝合金，等等，必要时加厚，左右对称。
"""
        report = audit_text(text)
        words = [item["message"] for item in issues(report, "WARN", "PROHIBITED_WORD")]
        self.assertEqual(len(words), 7, words)

        clean = """1. 一种装置，其特征在于，所述壳体的形状按约定规则确定，并满足约束条件。
"""
        report = audit_text(clean)
        self.assertEqual(issues(report, "WARN", "PROHIBITED_WORD"), [])

    def test_antecedent_basis_positive_and_negative(self):
        text = """1. 一种装置，其特征在于，包括壳体和控制器。
2. 根据权利要求1所述的装置，其特征在于，所述壳体与所述存储器连接，所述存储器位于所述壳体内。
3. 根据权利要求2所述的装置，其特征在于，所述存储器为闪存。
"""
        report = audit_text(text)
        warnings = issues(report, "WARN", "ANTECEDENT_BASIS")
        self.assertEqual(len(warnings), 1)
        self.assertEqual(warnings[0]["claim"], 2)
        self.assertIn("存储器", warnings[0]["message"])

    def test_antecedent_term_extraction_variants(self):
        text = """1. 一种装置，其特征在于，包括第一连接件和至少一个处理器。
2. 根据权利要求1所述的装置，其特征在于，所述第一连接件与所述至少一个处理器连接。
3. 根据权利要求1所述的装置，其特征在于，所述显示器与所述第一连接件连接。
"""
        report = audit_text(text)
        warnings = issues(report, "WARN", "ANTECEDENT_BASIS")
        self.assertEqual(len(warnings), 1)
        self.assertEqual(warnings[0]["claim"], 3)
        self.assertIn("显示器", warnings[0]["message"])

    def test_reference_numerals_description_support(self):
        text = """权利要求书
1. 一种装置，其特征在于，包括壳体(1)和控制器(2)。
2. 根据权利要求1所述的装置，其特征在于，所述控制器(9)与所述壳体(1)连接。
说明书
如图1所示，装置包括壳体(1)和控制器(2)。
"""
        report = audit_text(text)
        numerals = issues(report, "WARN", "REFERENCE_NUMERAL")
        self.assertEqual(len(numerals), 1)
        self.assertEqual(numerals[0]["claim"], 2)
        self.assertIn("9", numerals[0]["message"])

        report = audit_text("1. 一种装置，其特征在于，包括壳体(1)。\n")
        self.assertIn("NO_DESCRIPTION", codes(report, "INFO"))
        self.assertEqual(issues(report, "WARN", "REFERENCE_NUMERAL"), [])

    def test_many_claims_info(self):
        lines = ["1. 一种装置，其特征在于，包括壳体。"]
        for number in range(2, 12):
            lines.append(f"{number}. 根据权利要求1所述的装置，其特征在于，所述壳体为金属。")
        report = audit_text("\n".join(lines) + "\n")
        self.assertIn("MANY_CLAIMS", codes(report, "INFO"))

    def test_orphan_claim(self):
        text = """1. 根据权利要求1所述的装置，其特征在于，所述壳体为金属。
2. 根据权利要求1所述的装置，其特征在于，所述壳体为塑料。
"""
        report = audit_text(text)
        self.assertIn("ORPHAN_CLAIM", codes(report, "ERROR"))

    def test_dependency_tree_and_depth(self):
        text = """1. 一种装置，其特征在于，包括壳体。
2. 根据权利要求1所述的装置，其特征在于，所述壳体为金属。
3. 根据权利要求2所述的装置，其特征在于，所述壳体为塑料。
"""
        report = audit_text(text)
        self.assertEqual(report["summary"]["max_depth"], 2)
        self.assertIn("1. (independent)", report["tree"])
        self.assertIn("  2. (dependent <- [1])", report["tree"])
        self.assertIn("    3. (dependent <- [2])", report["tree"])

    def test_html_escaping(self):
        text = """1. 一种装置，其特征在于，包括<script>alert(1)</script>。
"""
        report = audit_text(text)
        html = cc.render_html(report)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)
        self.assertNotIn("<script>alert(1)</script>", html)

    def test_cli_exit_codes_and_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            patent = root / "patent.md"
            patent.write_text("""权利要求书
1. 一种装置，其特征在于，包括壳体。
2. 根据权利要求1所述的装置，其特征在于，所述壳体为金属。
说明书
壳体为金属。
""", encoding="utf-8")
            out = root / "out"
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "audit", str(patent), "--out", str(out)],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            report = json.loads((out / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(
                set(report["summary"]),
                {"errors", "warnings", "infos", "claims", "independent", "dependent",
                 "multiple_dependent", "max_depth", "description_used"},
            )
            self.assertIn("CLAIM CRAFT", (out / "report.html").read_text(encoding="utf-8"))

            patent.write_text("""1. 一种装置，其特征在于，所述壳体大约为圆形。
""", encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "audit", str(patent), "--out", str(root / "out2")],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)

            patent.write_text("""1. 一种装置，其特征在于，包括壳体。
2. 根据权利要求3所述的装置，其特征在于，所述壳体为金属。
""", encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "audit", str(patent), "--out", str(root / "out3")],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)

    def test_scan_and_invalid_input(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            patent = root / "patent.md"
            patent.write_text("""1. 一种装置，其特征在于，包括壳体。
2. 根据权利要求1所述的装置，其特征在于，所述壳体为金属。
""", encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "scan", str(patent)],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("dependent", proc.stdout)
            self.assertIn("refs: 1", proc.stdout)

            empty = root / "empty.md"
            empty.write_text("no claims here\n", encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "audit", str(empty)],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("Input error", proc.stderr)

            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "audit", str(root / "missing.md")],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()
