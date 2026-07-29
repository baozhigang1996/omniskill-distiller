"""本地 eval runner 冒烟测试（用 stub 替换 LLM，离线运行）。"""
import sys
import os
import json
import asyncio
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.pipeline import llm as llm_mod
from src.eval import runner as eval_runner


async def fake_chat(system, user, *, temperature=0.3, max_tokens=4000):
    # 评分调用（system 含「客观的评委」）返回 passed=true；其余为 agent 输出
    if "客观的评委" in system:
        return '{"passed": true, "evidence": "stub evidence"}'
    return "stub agent output"


def test_run_skill_eval(monkeypatch):
    monkeypatch.setattr(llm_mod, "chat", fake_chat)
    d = tempfile.mkdtemp()
    skill = os.path.join(d, "myskill")
    os.makedirs(os.path.join(skill, "evals"))
    with open(os.path.join(skill, "SKILL.md"), "w", encoding="utf-8") as f:
        f.write("---\nname: myskill\ndescription: test\n---\n# My Skill\n")
    evals = {
        "skill_name": "myskill",
        "evals": [
            {"id": 1, "prompt": "do x", "expected_output": "y",
             "expectations": ["a", "b"]},
            {"id": 2, "prompt": "do z", "expected_output": "w",
             "expectations": ["c"]},
        ],
    }
    with open(os.path.join(skill, "evals", "evals.json"), "w", encoding="utf-8") as f:
        json.dump(evals, f)

    summary = asyncio.run(eval_runner.run_skill_eval(skill))
    assert summary["total"] == 2
    assert summary["passed"] == 2
    assert summary["pass_rate"] == 1.0
    assert os.path.exists(os.path.join(skill, "eval_results.json"))
