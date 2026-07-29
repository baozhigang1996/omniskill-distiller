"""本地 skill 评估器：自动复核蒸馏质量。

读取 skill 目录里的 ``evals/evals.json``（与 Anthropic skill-creator 同 schema，
即我们在阶段4 对齐产出的结构），用 OpenAI 兼容 LLM 模拟「加载了该 skill 的 agent」
执行每个 eval，再对 ``expectations`` 逐条打分，产出 ``eval_results.json`` 与通过率。

这相当于在本地复用 skill-creator 的 eval 工具链做自动复核：
- 输入格式：直接吃阶段4 生成的 evals.json（零转换）
- 评分：用 LLM 当「客观评委」逐条判定 expectation 是否满足（含 evidence）
- 输出：eval_results.json（结构化，可被 skill-creator 的 viewer / 你自己的看板复用）

用法：
  cangjie-distill eval <skill_dir> [--base-url ... --model ... --api-key ...]
"""
from __future__ import annotations

import json
from pathlib import Path

from src.pipeline import parsers, llm


def _load_evals(skill_dir: Path) -> dict | None:
    """优先读 evals/evals.json（skill-creator 标准位置），回退 test-prompts.json。"""
    for name in ("evals/evals.json", "test-prompts.json"):
        p = skill_dir / name
        if p.exists():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
    return None


async def _grade(grade_sys: str, grade_user: str) -> dict:
    """调用评委 LLM 解析 {passed, evidence}，带一次重试与截断容错。

    reasoning 模型会先输出大量分析文字再给 JSON，max_tokens 太小会把 JSON 截掉，
    因此这里给足预算（800）并在解析失败时重试一次（严格模式）。"""
    async def _call(u: str) -> "dict | None":
        out = await llm.chat(grade_sys, u, temperature=0, max_tokens=800)
        data = parsers.extract_json(out)
        if isinstance(data, dict) and "passed" in data:
            return data
        return None
    data = await _call(grade_user)
    if data is None:
        retry = (grade_user + "\n\n（严格模式）请只输出一个 ```json 代码块，"
                 "不要写任何分析文字；结构必须严格为 "
                 '{"passed": true 或 false, "evidence": "判定依据"}。')
        data = await _call(retry)
    return data or {}


async def _grade_batch(grade_sys: str, grade_user: str, n: int) -> list:
    """批量打分：让评委一次返回长度 n 的 [{passed, evidence}] 数组，带重试与截断容错。"""
    async def _call(u: str) -> list:
        out = await llm.chat(grade_sys, u, temperature=0, max_tokens=800 + 200 * n)
        data = parsers.extract_json(out)
        if isinstance(data, list):
            return data
        if isinstance(data, dict):  # 兼容 {"results": [...]} 形式
            for v in data.values():
                if isinstance(v, list):
                    return v
        return []
    arr = await _call(grade_user)
    if not arr:
        retry = (grade_user + f"\n\n（严格模式）请只输出长度为 {n} 的 JSON 数组，"
                 "不要写任何分析文字；每项结构为 "
                 '{"passed": true/false, "evidence": "判定依据"}。')
        arr = await _call(retry)
    return arr or []


async def _run_one_eval(eval_item: dict, skill_md: str) -> dict:
    """模拟 agent 执行单个 eval，并对 expectations 逐条打分。"""
    system = (
        "你是一个严格按指令行事的 AI agent。下面是你已加载的 skill 指南，"
        "请完全依据它来完成用户任务；若 skill 未覆盖该任务，请如实说明做不到。\n\n"
        f"# Skill 指南\n{skill_md}\n"
    )
    user = (
        f"用户任务：{eval_item.get('prompt', '')}\n\n"
        "请直接产出该任务的结果（不要解释你会怎么做，只给结果）。"
    )
    output = await llm.chat(system, user, temperature=0.2, max_tokens=2000)

    exps = eval_item.get("expectations") or []
    if not exps:
        # 退而求其次：用 expected_output 整体判断
        grade_sys = ("你是客观的评委。判断下面的输出是否满足预期。"
                     "只输出 JSON，不要写分析文字："
                     '{"passed": true/false, "evidence": "判定依据"}')
        grade_user = f"预期：{eval_item.get('expected_output', '')}\n\n输出：\n{output}\n"
        g = await _grade(grade_sys, grade_user)
        return {
            "id": eval_item.get("id"), "prompt": eval_item.get("prompt"),
            "passed": bool(g.get("passed")),
            "evidence": g.get("evidence", ""),
            "output": output,
        }

    # 批量打分：一次调用让模型按陈述顺序返回对齐的 JSON 数组，减少推理往返
    grade_sys = ("你是客观的评委。给定多条「预期应满足的陈述」和 agent 的实际输出，"
                 "请逐条判断每条陈述是否被输出满足。只输出一个 JSON 数组，"
                 "数组长度与陈述条数一致、顺序一一对应，每项为 "
                 '{"passed": true/false, "evidence": "判定依据"}。不要写任何分析文字。')
    numbered = "\n".join(f"{i+1}. {e}" for i, e in enumerate(exps))
    grade_user = f"预期陈述（按顺序）：\n{numbered}\n\nagent 输出：\n{output}\n"
    arr = await _grade_batch(grade_sys, grade_user, n=len(exps))
    details = []
    for i, exp in enumerate(exps):
        item = arr[i] if i < len(arr) else {}
        details.append({
            "expectation": exp,
            "passed": bool(item.get("passed")) if isinstance(item, dict) else False,
            "evidence": (item.get("evidence", "") if isinstance(item, dict) else ""),
        })
    passed = all(d["passed"] for d in details)
    return {
        "id": eval_item.get("id"), "prompt": eval_item.get("prompt"),
        "passed": passed, "expectations": details, "output": output,
    }


async def run_skill_eval(skill_dir, task=None) -> dict:
    """评估单个 skill 目录，返回 {skill_name, total, passed, pass_rate, results}。"""
    skill_dir = Path(skill_dir)
    evals = _load_evals(skill_dir)
    if not evals:
        raise FileNotFoundError(
            f"在 {skill_dir} 未找到 evals/evals.json 或 test-prompts.json"
        )
    skill_md_path = skill_dir / "SKILL.md"
    skill_md = skill_md_path.read_text(encoding="utf-8") if skill_md_path.exists() else ""

    results = []
    for e in evals.get("evals", []):
        if task:
            task.log(f"  评估用例 {e.get('id')}: {str(e.get('prompt', ''))[:40]}…")
        r = await _run_one_eval(e, skill_md)
        results.append(r)

    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    rate = passed / total if total else 0.0
    summary = {
        "skill_name": evals.get("skill_name", skill_dir.name),
        "total": total, "passed": passed, "pass_rate": rate,
        "results": results,
    }
    out = skill_dir / "eval_results.json"
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    if task:
        task.log(f"评估完成：通过率 {rate:.0%}（{passed}/{total}）→ {out}")
    return summary


def grade_summary_color(rate: float) -> str:
    if rate >= 0.8:
        return "green"
    if rate >= 0.5:
        return "orange"
    return "red"
