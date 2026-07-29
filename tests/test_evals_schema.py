"""test-prompts.json ↔ evals.json 对齐 & 阶段0 标题提取。"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.pipeline import parsers


def test_extract_headings():
    md = "# Title\n## Sec A\ntext\n### Sub\n## Sec B\n"
    hs = parsers.extract_headings(md, max_level=2)
    assert [h["text"] for h in hs] == ["Title", "Sec A", "Sec B"]
    assert hs[1]["level"] == 2


def test_normalize_evals_new_format():
    data = {
        "skill_name": "x",
        "evals": [{"id": 1, "prompt": "p1", "expected_output": "e1",
                   "expectations": ["a", "b"]}],
    }
    norm = parsers.normalize_evals(data, "x")
    assert norm["skill_name"] == "x"
    ev = norm["evals"][0]
    assert ev["id"] == 1
    assert ev["prompt"] == "p1"
    assert ev["expected_output"] == "e1"
    assert ev["expectations"] == ["a", "b"]


def test_normalize_evals_old_format():
    data = {
        "skill": "old",
        "test_cases": [{
            "id": "should-trigger-01", "type": "should_trigger", "prompt": "p",
            "expected_behavior": "eb", "notes": "n",
        }],
    }
    norm = parsers.normalize_evals(data, "old")
    ev = norm["evals"][0]
    assert ev["id"] == 1  # 字符串 id 归一为 int
    assert ev["prompt"] == "p"
    assert ev["expected_output"] == "eb"
    assert ev["type"] == "should_trigger"
    assert ev["expectations"] == ["n"]  # notes 兜底为 expectations


def test_evals_canonical_subset():
    norm = parsers.normalize_evals({
        "skill_name": "x",
        "evals": [{
            "id": 2, "prompt": "p", "expected_output": "e", "files": [],
            "expectations": ["a"], "type": "t", "expected_behavior": "eb",
            "notes": "n",
        }],
    }, "x")
    canon = parsers.evals_canonical(norm)
    assert list(canon["evals"][0].keys()) == [
        "id", "prompt", "expected_output", "files", "expectations"]
    assert canon["evals"][0]["id"] == 2
