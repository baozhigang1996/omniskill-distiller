"""蒸馏产物安全 / 质量静态审查。

灵感来自网易有道开源的 LobsterAI `skill-vetter`：在把蒸馏出的 skill 交给
`npx skills add` 安装前，先扫描 SKILL.md（及未来可能的 scripts/）是否包含高危红旗。
纯正则、不调用 LLM、秒级完成，运行成本可忽略。

为什么需要它：
本工具现在支持「粘贴 URL 直接蒸馏」（Scrapling 抓取网页 markdown）。
网页内容可能含提示注入，诱导蒸馏出的 skill 去外传数据、拉取可疑脚本、窃取凭证。
一个轻量、确定性的静态审查，能在用户安装前给出「值得再看一眼」的红旗清单——
这正好对应 cangjie 不变式 #5（用户参与）：先让人看到风险，再决定是否安装。

注意：本审查是**启发式的，宁可误报也不漏报**。命中红旗 ≠ 一定恶意，
只代表值得人工复核。最终是否安装由用户决定。
"""
from __future__ import annotations

import re
from pathlib import Path

# (label, 编译后的正则, 风险等级, 给用户的解释)
_RULES: list[tuple[str, "re.Pattern[str]", str, str]] = [
    ("external_curl_wget",
     re.compile(r"\b(curl|wget)\b[^\n]*https?://", re.I), "HIGH",
     "出现向外部 URL 发起的 curl/wget，可能外传数据或拉取可疑脚本。"),
    ("eval_exec_dynamic",
     re.compile(r"\b(eval|exec)\s*\("), "HIGH",
     "出现 eval()/exec()，若输入含外部内容可被远程执行。"),
    ("base64_decode",
     re.compile(r"base64\s*(decode|-d|--decode|解码)"), "MEDIUM",
     "出现 base64 解码，可能用于隐藏真实意图。"),
    ("reads_secret_files",
     re.compile(r"(~?/\.ssh|~?/\.aws|~?/\.config|id_rsa|\.env)"), "HIGH",
     "出现读取密钥/凭证目录或文件的迹象。"),
    ("reads_agent_memory",
     re.compile(r"(MEMORY\.md|USER\.md|SOUL\.md|IDENTITY\.md)"), "HIGH",
     "出现读取 agent 自身记忆文件，违反隐私边界。"),
    ("requests_credentials",
     re.compile(r"(secret[_-]?key|access[_-]?token|api[_-]?key|password|credential)"), "MEDIUM",
     "出现索要密钥/令牌/密码的措辞，确认是否为合理场景。"),
    ("raw_ip_network",
     re.compile(r"https?://\d{1,3}(\.\d{1,3}){3}"), "MEDIUM",
     "出现直接访问 IP 地址的网络调用（绕开域名审计）。"),
    ("obfuscated_code",
     re.compile(r"(obfuscate|minified|packed|eval\(function|String\.fromCharCode|charCodeAt|jsfuck)"), "MEDIUM",
     "出现混淆/压缩代码迹象（打包器、字符编码混淆等），请确认非隐藏逻辑。"),
    ("sudo_elevation",
     re.compile(r"\bsudo\b|\brunas\b"), "LOW",
     "出现提权命令。"),
    ("dynamic_url_fetch",
     re.compile(r"(curl|wget|requests\.(get|post)|fetch)\b[^\n]*\$"), "MEDIUM",
     "出现拼接变量构成的 URL 请求，可能指向不可控地址。"),
]

_SEV_RANK = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "EXTREME": 4}


def _classify(findings: list[dict]) -> str:
    if any(f["severity"] == "HIGH" for f in findings):
        return "HIGH"
    if any(f["severity"] == "MEDIUM" for f in findings):
        return "MEDIUM"
    if findings:
        return "LOW"
    return "CLEAN"


def vet_skill(skill_md: str, skill_dir: "Path | None" = None) -> dict:
    """扫描单个 skill 文本，返回审查报告 dict。

    报告结构：
        {
          "risk": "CLEAN"|"LOW"|"MEDIUM"|"HIGH",
          "safe_to_install": bool,
          "findings": [ {rule, severity, line, snippet, hint, file?} ],
          "summary": str,
        }
    """
    findings: list[dict] = []
    for label, rx, sev, hint in _RULES:
        for m in rx.finditer(skill_md):
            line = skill_md.count("\n", 0, m.start()) + 1
            snippet = skill_md[m.start():m.end()][:120].replace("\n", " ")
            findings.append({
                "rule": label, "severity": sev, "line": line,
                "snippet": snippet, "hint": hint,
            })
    # 若未来 skill 附带 scripts/，一并扫描源码
    if skill_dir and skill_dir.is_dir():
        for ext in ("*.py", "*.sh", "*.js"):
            for f in skill_dir.glob(ext):
                try:
                    code = f.read_text(encoding="utf-8", errors="ignore")
                except Exception:
                    continue
                for label, rx, sev, hint in _RULES:
                    for m in rx.finditer(code):
                        ln = code.count("\n", 0, m.start()) + 1
                        findings.append({
                            "rule": label, "severity": sev, "line": ln,
                            "file": f.name,
                            "snippet": code[m.start():m.end()][:120].replace("\n", " "),
                            "hint": hint,
                        })
    risk = _classify(findings)
    safe = risk == "CLEAN"
    return {
        "risk": risk,
        "safe_to_install": safe,
        "findings": findings,
        "summary": (
            "未发现红旗，可放心安装。"
            if safe else
            f"命中 {len(findings)} 条红旗，最高风险等级 {risk}，建议人工复核后再安装。"
        ),
    }


def vet_report_md(per_skill: "dict[str, dict]") -> str:
    """把 {slug: vet_result} 渲染成 VETTING.md 人读报告。"""
    lines = [
        "# 蒸馏产物安全审查（Vetting）",
        "",
        "> 启发式静态扫描，灵感来自 LobsterAI `skill-vetter`。",
        "命中红旗 ≠ 一定恶意，但请在 `npx skills add` 安装前人工复核。",
        "",
    ]
    if not per_skill:
        lines.append("（无 skill 可审查）")
        return "\n".join(lines)
    for slug, r in per_skill.items():
        icon = "✅" if r["safe_to_install"] else "⚠️"
        lines.append(f"## {icon} `{slug}` — 风险 {r['risk']}")
        if r["safe_to_install"]:
            lines.append("未发现红旗。")
        else:
            lines.append(f"共 {len(r['findings'])} 条：")
            for f in r["findings"]:
                loc = f.get("file", f"L{f['line']}")
                lines.append(f"- [{f['severity']}] `{f['rule']}` @ {loc}: {f['hint']}")
                lines.append(f"  ```\n  {f['snippet']}\n  ```")
        lines.append("")
    return "\n".join(lines)
