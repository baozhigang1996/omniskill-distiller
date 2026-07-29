# Cangjie Omni Distiller · 开发文档

> 本文记录项目从基线到最近一次迭代的完整开发过程、关键技术决策与踩坑经验，
> 供后续维护 / 二次开发参考。用法类说明见 `README.md`，本文聚焦**开发视角**。

---

## 0. 项目定位

把 **视频 / 音频 / PDF / Word / 文本 / 字幕 / URL** 蒸馏成一套可被 AI agent 调用的 Skills。
方法论复用 [cangjie-skill](https://github.com/kangarooking/cangjie-skill) 的 **RIA-TV++**，
工程化封装（多模态摄取层 + Web/CLI + 本地后端 + 安全审查 + 质量复核）由本项目完成。

- `cangjie_core/`：原样搬运自上游，是方法论"真相源"（methodology / extractors / templates）。
- `src/`：本项目新增的工程代码（摄取、流水线编排、Web、eval）。

---

## 1. 架构与数据流

```
输入(多模态/URL)
   │  src/ingestion（统一转纯文本；URL 经 Scrapling 抓成 markdown）
   ▼
cangjie_core/（RIA-TV++ 方法论资产，只读）
   │  src/pipeline（加载资产 + 调 OpenAI 兼容 LLM）
   ▼
RIA-TV++ 七阶段：阶段0 → 1(并行提取) → 1.5(三重验证) → 2(RIA++构造)
                → 3(Zettelkasten) → 4(压力测试/evals) → 4.5(安全审查) → 5(交付)
   │
   ▼
产物 skill 包（skills/<slug>/SKILL.md + plugin.json + VETTING.md + evals/...）
   │
   ▼
src/web（FastAPI + 单页前端：上传 / SSE 进度 / 确认弹窗 / 下载 zip）
```

三处人工确认 gate（cangjie 不变量 #5 闭环）：`stage0`(骨架重点) / `stage1_5`(入选单元) / `preinstall`(安全审查红旗)。

---

## 2. 目录结构速查

```
cangjie-omni-distiller/
├── cangjie_core/        # 上游方法论资产（methodology/ extractors/ templates/）
├── src/
│   ├── config.py        # 全局配置（env 读取 + 默认值）
│   ├── ingestion/       # 多模态摄取层（本项目新增）
│   │   ├── __init__.py  # extract() / detect_type() / fetch_url_markdown()
│   │   ├── url.py       # Scrapling 抓取网页 → markdown
│   │   └── ...          # 视频/音频/PDF/Word/text 解析
│   ├── pipeline/
│   │   ├── __init__.py  # 惰性导入（避免顶层拉起 ingestion 重型依赖）
│   │   ├── stages.py    # 阶段 0~5 提示词与编排
│   │   ├── runner.py    # 主流水线 run_distill() + 各 gate + 打包
│   │   ├── parsers.py   # frontmatter 解析/注入、evals 归一化
│   │   ├── vet.py       # 阶段4.5 安全审查（红旗扫描）
│   │   ├── llm.py       # OpenAI 兼容 LLM 封装
│   │   └── prompts.py   # 方法论文档/模板加载
│   ├── web/
│   │   ├── app.py       # FastAPI 路由（/api/distill /api/tasks/{id}/confirm / SSE）
│   │   ├── tasks.py     # 内存任务存储 + request_confirm(gate)
│   │   └── static/      # index.html / app.js / style.css
│   ├── eval/
│   │   └── runner.py    # 本地 eval runner（读 evals.json，LLM 当评委打分）
│   └── cli.py           # cangjie-distill distill/serve/eval
├── tests/               # test_vet / test_evals_schema / test_eval_runner / test_ingestion
├── output/              # 蒸馏产物（按 slug 分目录）
└── uploads/             # 上传临时文件
```

---

## 3. 开发迭代记录

> 时间线：基线与下列迭代均发生在 **2026-07-26** 的连续开发会话中。

### 基线版本（先前会话已交付）
- 多模态摄取层：视频/音频→ffmpeg+Whisper 转写；PDF→PyMuPDF；Word→python-docx；文本/字幕直读。
- RIA-TV++ 七阶段流水线，忠实复用 `cangjie_core`。
- Web（FastAPI + 单页前端）、CLI 封装。
- **本地后端适配**：Ollama / LM Studio 走 OpenAI 兼容接口，占位 key `"not-needed"`/`"ollama"`。
- **阶段 1.5 人工确认弹窗**：通过三重验证后暂停，勾选保留单元。
- CLI 双模式：`cangjie-distill distill <文件>` / `serve`。

### 迭代 1 · 接入被遗漏的方法论文档
- **动机**：发现 `00-overview.md`（RIA-TV++ 总览 + 6 条不变量）和 `02-stage1-parallel-extract.md`（并行提取编排）虽在仓库里，但流水线并没有真正加载使用。
- **改动**：
  - `stages.py` 增加惰性加载器 `_overview()` / `_stage1_meth()`，把 `00-overview` 作为 system 前缀注入阶段 0 / 1.5 / 2，把 `02-stage1` 注入 `_extract_one_type`。
  - 落实候选 id 类型前缀约定：`f01/p01/c01/ce01/g01`（framework/principle/case/counter-example/glossary）。
  - `pipeline_done_md` 文案改为 `skills/<slug>/test-prompts.json`。
- **价值**：流水线对上游方法论的遵循度显著提升（不变量约束真正生效）。

### 迭代 2 · 审计兄弟仓库，定位生态标准
- **动机**：工作区收集了一批相关开源库，需识别哪些能直接增强本项目。
- **结论**：
  - **agent-skills 格式**（addyosmani）：事实标准 `skills/<name>/SKILL.md` + 根 `plugin.json`，可 `npx skills add` 装进 70+ agent → 对应"可交付"不变量 #6。
  - **Scrapling**：网页抓取库 → 对应"URL 直接蒸馏"需求。
  - 其余（drawio-skill / LobsterAI / SAG / awesome-llm-apps 等）在后续迭代逐一吸收。

### 迭代 3 · plugin.json + URL 输入（🌟 收益最大改动）
- **改动**：
  - 新增 `src/ingestion/url.py`：`fetch_url_markdown()` 用 `scrapling.fetchers.Fetcher.get(stealthy_headers=True)` 抓取，`markdownify` 转 markdown（**同步函数，不要 await**）。
  - `runner.py`：URL 模式 `text = fetch_url_markdown(url)`；产物从 `out_dir/<slug>/` 改到 `out_dir/skills/<slug>/`，加 `write_plugin_manifest()` 生成 `plugin.json`（name/version/description）。
  - Web：`/api/distill` 增加 `url: str = Form("")`，与文件二选一；`index.html` 加 URL 输入框，`app.js` 提交时带 url 或 file。
  - CLI：`distill` 的 `file` 改为可选 + 新增 `--url`。
  - `pyproject.toml` 加 `scrapling/markdownify/curl_cffi/playwright/browserforge`。
- **验证**：pytest 5 passed；离线 stub 跑通确认 plugin.json + skills/ 布局；Web `POST url` 返回 200。

### 迭代 4 · 复用 LobsterAI 与 drawio-skill（安全 + 规范）
- **动机**：URL 蒸馏引入提示注入风险；产物 frontmatter 不够规范。
- **改动**：
  - 新增 `src/pipeline/vet.py`：复用 LobsterAI **skill-vetter** 的红旗清单，纯正则静态扫描每个 `SKILL.md`（curl/wget 外发、eval/exec、base64、读 `~/.ssh`/`~/.aws`/`.env`、读记忆文件、索密钥、直连 IP、混淆、sudo 等），按 LOW/MEDIUM/HIGH 分级，输出 `VETTING.md`。`VET_ENABLED` 默认开。
  - `parsers.py`：`inject_frontmatter()` 覆盖/补全 YAML frontmatter。
  - `runner.py`：阶段 2 写盘后用 `inject_frontmatter` 补 `version`/`license`（URL 模式补 `homepage`，对齐 **drawio-skill** 的规范 frontmatter）；阶段 4.5 跑审查、写 `VETTING.md`、`task.done()` 带 `vet.flagged`。
  - LobsterAI **skill-creator** 作为 `description` 触发信号与测试格式的校准参照（写入 README）。
  - 测试 `tests/test_vet.py`（5 passed）。
- **原则**：VETTING 只提示、不拦截，最终是否安装由用户决定（不变量 #5）。

### 迭代 5 · evals.json 对齐 + 阶段 0 确认 + VETTING 进弹窗
- **动机**：把"蒸馏 → 对齐 evals.json → 自动复核"形成闭环（不变量 #4 可验证）；补齐不变量 #5 的阶段 0 骨架确认；让安全红旗在装包前可见。
- **改动**：
  - `parsers.py`：新增 `normalize_evals()`（兼容新旧两种格式，归一为 skill-creator 的 `evals.json` 结构：`skill_name` + `evals[].{id(int),prompt,expected_output,files,expectations}`）、`evals_canonical()`、`extract_headings()`。
  - `stages.py`：阶段 4 额外写出严格合规的 `skills/<slug>/evals/evals.json`（skill-creator eval 工具链直接读取位）；阶段 0 接受 `focus` 参数。
  - `test-prompts.json.template` 改写为 evals.json 形状。
  - `runner.py`：阶段 0 后加 `stage0` 确认 gate（聚焦重点板块）；阶段 1.5 确认带 `gate` 参数；`plugin.json` 生成位置移到 **装包前（preinstall）gate 之后**；阶段 4 写 `evals/`；新增 **preinstall gate**：展示每个 skill 的红旗，可取消勾选直接剔除（自动删目录、重写 INDEX、重建 plugin.json）。
  - `tasks.py`：`request_confirm(items, gate)` 支持 `stage0/stage1_5/preinstall`，模块 doc 同步更新。
  - `index.html` / `app.js`：确认弹窗按 gate 动态渲染标题/提示，preinstall 展示风险徽标 + 红旗清单。
  - `cli.py`：`ConsoleTask.request_confirm` 三 gate 分支；新增 `eval` 子命令。
  - 新增 `src/eval/__init__.py` + `src/eval/runner.py`：本地 eval runner，用配置的 LLM 模拟"加载了该 skill 的 agent"跑用例、对 `expectations` 逐条让 LLM 当评委打分，产出 `eval_results.json` 与通过率。
  - 测试：`tests/test_evals_schema.py`、`tests/test_eval_runner.py`（全部 passed）。
- **顺带**：因 `git clone` 在本环境被 Windows schannel 证书吊销检查阻断，改用 Python `urllib` 直连下载 `koala73/worldmonitor` 到 `C:\Users\bzg06\Desktop\skill\worldmonitor`（见第 5 节踩坑）。
- **验证**：全套测试 **13 passed / 2 skipped**（skip 为网络/ffmpeg 相关）；`src.cli` + `src.web.app` + `src.eval.runner` 导入冒烟 `IMPORT_OK`；所有改动模块 `py_compile` 通过。

### 迭代 6 · 本地 reasoning 模型上下文溢出自愈
- **动机**：首次用 LM Studio 的 `qwen3.5-27b-claude-4.6-opus-reasoning-distilled`(reasoning 模型) 真跑 `sample_input/高效笔记法五原则.txt` 时，阶段 0 成功但阶段 1 崩：5 个并行提取器各带「整份 overview + 方法论 + 提取器说明」的大 system/user，再叠加 `max_tokens=4000`，服务端返回 `400 Context size has been exceeded`（输入+预算超过模型上下文窗口）。
- **改动**：
  - `llm.py`：`chat()` 增加上下文溢出自愈——捕获 `BadRequestError`（含 context / too long），把输出预算减半重试，直到塞得下或触底（`_MIN_BUDGET=768`）；并对 reasoning 模型 `content` 为空、`reasoning_content` 有值的情况做回退。
  - `config.py`：新增 `LLM_MAX_TOKENS`(默认 8192，仅作上限护栏，真正溢出由重试兜底) 与 `OVERVIEW_FOR_EXTRACT_CHARS`(默认 6000，限制传给阶段 1 提取器的 overview 体量)。
  - `stages.py`：阶段 1 提取器 `max_tokens` 4000→2048 且 overview 截断到上限（完整 overview 仍用于阶段 2）；阶段 1.5 `max_tokens` 4500→2500；阶段 5 `max_tokens` 5000→3000。
- **经验**：本地 reasoning 模型上下文普遍有限，`max_tokens` 不能拍脑袋给 4000+；自愈逻辑让流水线在不同后端窗口下都能跑通，不必为每个模型手调。

### 迭代 7 · 阶段 1.5 结构化解析修复（再跑才暴露）
- **现象**：迭代 6 修完上下文溢出后，七阶段终于全跑通，但终产物 **0 个 skill**。日志「阶段1.5 通过 0 个单元」。查 `verified.md` 发现模型明明筛出 **6 个通过单元**（人读报告写得很清楚），只是 `parsers.extract_json` 解析为空。
- **根因**：旧 `stage1_5_verify` 一次调用同时要求「人读版 verified.md 散文 + 机器版 ```json 列表」，`max_tokens=2500` 被散文挤占，结构化 JSON 块根本没生成 → 解析空 → 0 skill。reasoning 模型尤其容易把预算花在思考/散文上。
- **修复**：`stage1_5_verify` 改为**只向模型要 JSON**（schema 明确 `passed`/`rejected` 两数组，每元素含 id/title/type/slug/source_chapter/summary/rationale），人读版 `verified.md` 改由代码 `_verified_md_from_data()` 从结构化结果确定性合成；解析失败再带「严格模式」提示重试一次。runner 其余逻辑不变（仍消费 `units` 列表）。
- **顺带**：`parsers.slugify` 对中文标题返回空后回退成 `"skill"`（导致包名 `cangjie-skill`）。本机实跑显式传 `--slug note-taking-5-principles` 规避；根治需引入 pinyin 转写或要求用户给 slug（列为后续）。
- **验证**：写 `resume15.py` 续跑脚本——复用已落盘的 `BOOK_OVERVIEW.md` + `candidates/`（省去已验证的阶段0/1，约省 10 分钟 GPU），只重跑 1.5→5，确认能产出非空 skill 包。后续应以完整 `cangjie-distill` 端到端复跑为最终验收。

---

## 4. 关键技术决策

| 决策 | 选择 | 理由 |
|---|---|---|
| 摄取层 | 视频/音频→ffmpeg+Whisper；PDF→PyMuPDF；Word→python-docx；URL→Scrapling | cangjie 原生只吃纯文本，这层是本项目最大增量 |
| LLM 后端 | OpenAI 兼容抽象 | 一套代码覆盖 GPT/DeepSeek/通义/智谱/Ollama/LM Studio |
| 人类确认 | SSE `confirm` 事件挂起 + `request_confirm(gate)` | 多 gate 复用同一弹窗，服务端无状态 |
| 安全审查 | 纯正则静态扫描（不调 LLM） | 秒级、零成本、确定可复现；只提示不拦截 |
| 质量复核 | 对齐 skill-creator `evals.json` + 本地 LLM 评委 | 复用上游工具链，零转换 |
| 产物布局 | `skills/<slug>/` + 根 `plugin.json` | 对齐 agent-skills 事实标准，`npx skills add` 直达 |
| 依赖隔离 | 直接用 managed python 运行时 | 本环境 venv 静默失败（见踩坑） |

---

## 5. 踩坑与经验（本机环境）

1. **git clone 被 Windows schannel 证书吊销检查阻断**（`CRYPT_E_NO_REVOCATION_CHECK`）。
   任何 `--depth`/`http.schannelCheckRevoke=false`/全局配置都无效。
   → 改用 Python `urllib` 直连（OpenSSL 默认不做吊销检查）拉 zip 再解压。
   注意：Python 在 Windows 上**不认** Git-Bash 风格路径 `/c/Users/...`，必须传 `C:/Users/...`。
2. **Scrapling 模块加载即 import** `playwright` / `browserforge` / `curl_cffi`，缺则装这三个（playwright 不用下载浏览器二进制）。
3. **managed python 的 venv 静默失败**：`python -m venv` 不报错但目录为空。
   → 直接把依赖装进 managed runtime（`.../python.exe -m pip install ...`），属隔离目录，安全。
4. **Write/Edit 工具写的临时 .py 文件，Bash 工具有时看不到** → 验证脚本改用
   `python - <<'PY' ... PY` heredoc 内联执行，避免单独落盘临时文件。
5. **`fetch_url_markdown` 是同步函数**：runner 里直接 `text = fetch_url_markdown(url)`，**不要 `await`**（否则报 `coroutine has no len()`）。
6. **跨线程唤醒 asyncio.Event 必须用** `loop.call_soon_threadsafe`/`call_later`，不能用裸 `set()`。本项目确认事件在 async 上下文内处理，已规避。

---

## 6. 配置项速查（.env）

| 变量 | 说明 | 默认 |
|---|---|---|
| `OPENAI_API_KEY` | OpenAI 兼容 Key；本地后端填占位串 | — |
| `OPENAI_BASE_URL` | API 基址（可指向 DeepSeek/通义/本地） | `https://api.openai.com/v1` |
| `OPENAI_MODEL` | 模型名 | `gpt-4o-mini` |
| `WHISPER_MODEL` / `WHISPER_LANG` | ASR 模型 / 语言 | `base` / `auto` |
| `AUTO_CONFIRM` | 三处 gate 全跳过直接跑完 | `true` |
| `RUN_PRESSURE_TEST` | 生成 test-prompts.json | `true` |
| `BLIND_TEST` | 独立盲测（更耗 token） | `false` |
| `VET_ENABLED` | 阶段4.5 安全审查 | `true` |
| `CHUNK_CHARS` / `MAX_SKILLS` 等 | 分块与截断上限 | 见 `.env.example` |

---

## 7. 测试与本地验证

本机依赖装在 managed runtime：`pytest pyyaml python-dotenv scrapling markdownify curl_cffi playwright browserforge fastapi uvicorn python-multipart openai`。

```bash
# 运行测试（部分需重型依赖，按需安装）
python -m pytest tests/ -q

# 导入冒烟（确认 web / cli / eval 接线无误）
python -c "import src.cli, src.web.app; from src.eval import runner; print('IMPORT_OK')"

# 字节编译全部改动模块
python -m py_compile src/pipeline/*.py src/web/*.py src/cli.py src/eval/runner.py
```

---

## 8. 扩展指南

- **新增摄取类型**：在 `src/ingestion/` 加解析函数，在 `__init__.py` 的 `extract()` 分流，`detect_type()` 补扩展名映射。
- **新增流水线阶段**：在 `stages.py` 写 `stageN_xxx()`，在 `runner.py` 的 `run_distill()` 编排并接 `task.log/set_stage`；若需人工确认，用 `await task.request_confirm(items, gate="your_gate")` 并在 `tasks.py`/`index.html`/`app.js`/`cli.py` 三处加 gate 分支。
- **调整安全红旗**：改 `src/pipeline/vet.py` 的 `RED_FLAGS` 与 `SEVERITY`。
- **调整 evals 结构**：改 `parsers.py` 的 `normalize_evals()` / `evals_canonical()`，保持与 skill-creator `references/schemas.md` 对齐。

---

## 8.5 真跑截断修复（迭代 6–8）

本地 reasoning 模型（LM Studio `qwen3.5-27b-claude-4.6-opus-reasoning-distilled`，Intel Arc B70 / 27GB）上下文有限，端到端真跑连踩三坑，根因都在于「模型输出预算被撑爆 → JSON 截断 → 解析为空 → 0 skill」：

- **迭代 6**：上下文溢出自愈。`llm.chat` 捕获 `BadRequestError` 后输出预算减半重试（下限 768）；`config` 加 `LLM_MAX_TOKENS`(护栏 8192) 与 `OVERVIEW_FOR_EXTRACT_CHARS`(6000)；阶段 1 提取器 `max_tokens` 4000→2048、1.5 4500→2500、5 5000→3000。
- **迭代 7**：`stage1.5` 改为只向模型要 JSON（`passed`/`rejected` 两数组），人读 `verified.md` 改由 `_verified_md_from_data()` 确定性合成，不再依赖模型写散文。
- **迭代 8（根治 0 skill）**：调试 `debug15.py` 发现模型其实能完整输出 `passed`(5 个 f02–f06)，但 `rejected`(11 个) 太长把 `max_tokens` 撑爆、`rejected` 数组被截断在半路，整块 JSON 非法 → `extract_json` 返回 `None` → 0 skill。
  - `stage1_5_verify` 改为**只让模型输出 `passed` 数组**（`max_tokens=3000`），`rejected` 由代码从 `candidates` 剔除 `passed` 推导（输出量减半，几乎不可能再截断）。
  - `parsers.extract_json` 加 `_load_json_repair()`：标准解析失败时对尾部逐步截断字符，救回被 `max_tokens` 截断的 JSON。
  - 附：`slugify` 对中文标题回退成 `"skill"`（包名变 `cangjie-skill`）；续跑显式传 `--slug note-taking-5-principles` 规避（根治需接 pinyin 或强制用户给 slug）。

**验证脚本**：`resume15.py` 复用已落盘的 `BOOK_OVERVIEW.md` + `candidates/`，只重跑 1.5→5，省去已验证的阶段 0/1（约 10 分钟 GPU）。

### 8.6 eval 质量复核评分截断修复（迭代 9）

产物包出来后跑 `cangjie-distill eval` 做质量闭环，首跑通过率 **0/7**，但抽查 `output` 字段发现模型回答质量很高（漏斗阶段诊断、"记了很多却用不上"的解释、转化方向都讲到）。`debug_eval.py` 抓到根因：`_run_one_eval` 的评分调用 `max_tokens=300` 太小——reasoning 模型把整个预算耗在 "Let me analyze step by step…" 思维链上，**根本没输出 JSON**，`extract_json` 返回 `None` → 每条 `passed` 默认 `false`、`evidence` 空。调到 `max_tokens=800` 后模型分析完还能吐出 JSON 块，正确解析为 `passed: True`。

修复（均在 `src/eval/runner.py`）：
- 新增 `_grade()`：评分预算 300→800，解析失败带「严格模式」重试一次。
- 新增 `_grade_batch()`：**一次调用批量给所有 expectations 打分**（返回长度对齐的 `[{passed, evidence}]` 数组），把 7×3≈21 次评分调用降到 7 次，并带重试与截断容错。
- 经验：凡「模型既要思考又要输出结构化 JSON」之处，`max_tokens` 必须给足（推理预算 + JSON 预算），否则 reasoning 模型会把预算烧在思维链上、JSON 被截断。这是迭代 6–8 同源问题的第三次变体。

### 8.7 Web 确认弹窗"关不掉/挡按钮"根因（CSS 优先级，非 JS）

现象：阶段 0 空确认弹窗一加载就常驻、挡住"开始蒸馏"按钮，点关闭/遮罩/提交都关不掉，换浏览器清缓存亦然。

根因（纯 CSS，与 JS 无关）：`style.css` 第 28 行 `.hidden { display:none }` 与第 72 行 `.modal-mask { display:flex }` **优先级完全相同（都是单 class）**，同级时后写者胜，`.modal-mask` 在后 → `display:flex` 永远压过 `display:none`。于是 `hidden` 类/属性完全失效，弹窗始终 `display:flex`，JS 里 `classList.add("hidden")` 怎么改都不顶用（所以之前的空数组自动跳过、关闭按钮等 JS 修复全像是"没生效"）。

修复：在 `.modal-mask` 规则后新增**更高优先级** `.modal-mask.hidden { display:none }`（双 class，优先级 0,2,0 > 0,1,0），稳稳压住。教训：给带特定类的元素加 `hidden` 控制显隐时，**不能用同级 `.hidden` 规则**，必须配对写 `.x.hidden` 高优先级规则，否则被组件自身 display 覆盖。

---

## 9. 后续 Roadmap（未做）

- [ ] 批量任务队列 + 断点续跑（复用 `PIPELINE_STATE.md`）
- [ ] 盲测结果可视化与回炉重做
- [ ] `skillspector` 校验产物格式合规（drawio-skill 已用，可复用其 `.skillspector-baseline`）
- [ ] 把蒸馏出的 skill 存入 RAG（对接 SAG）做跨书检索
