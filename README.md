# 🐳 Cangjie Omni Distiller

> **把视频、音频、PDF、Word、文本，蒸馏成一套可被 AI agent 调用的 Skills。**

一个开源工具：你丢进去任意一种长内容（B 站长视频、播客、PDF 电子书、Word 文档、纯文本/字幕），
它用 [cangjie-skill](https://github.com/kangarooking/cangjie-skill) 的 **RIA-TV++** 方法论，
自动产出一组结构化、可触发、可压力测试的 AI Skills 工具包。

- **多模态摄取**：视频 / 音频 / PDF / Word / 文本 / 字幕 /**URL 链接** → 统一转成纯文本（URL 经 Scrapling 抓取为 markdown；cangjie 原生只吃纯文本，这层是本项目新增的）
- **忠实复用 cangjie 流水线**：Adler 整书理解 → 5 提取器并行 → 三重验证 → RIA++ 构造 → Zettelkasten 链接 → 压力测试 → DIGEST 交付
- **Web 界面**：上传文件、实时看蒸馏进度、可视化浏览 skill 包、一键下载 `.zip`
- **阶段 1.5 人工确认**：通过验证后弹出候选名单，勾选保留的单元再继续（避免后续大量返工）
- **本地后端支持**：除 GPT/DeepSeek/通义/智谱外，原生兼容 Ollama、LM Studio 等 OpenAI 兼容本地服务
- **CLI 双模式**：`cangjie-distill distill <文件>` 终端蒸馏，`cangjie-distill serve` 启动 Web
- **OpenAI 兼容**：GPT / DeepSeek / 通义 / 智谱 / 本地兼容服务均可

---

## 为什么要做这个

cangjie-skill 很好，但它**只接受纯文本**（PDF / 字幕 / 转写稿）。你的素材却散落在视频、音频、PDF、Word 里。
本项目补上"多模态摄取层 + 工程化封装"，让 cangjie 的方法论能直接从任意素材跑起来。
详见 [`ATTRIBUTION.md`](./ATTRIBUTION.md)：cangjie 负责"方法论怎么蒸馏"，本项目负责"多模态内容怎么喂进去并跑成服务"。

---

## 架构

```
┌─────────────────────────── 输入 ───────────────────────────┐
│  视频(.mp4)  音频(.mp3)  PDF(.pdf)  Word(.docx)  文本/字幕      │
└────────────────────────────┬────────────────────────────────┘
                             │  src/ingestion（本项目新增）
                             ▼
                 统一纯文本（视频/音频经 ffmpeg+Whisper 转写）
                             │
                             ▼
┌─────────────────── cangjie_core/（原样复用 cangjie-skill）─────┐
│  methodology/ · extractors/ · templates/ · SKILL.md           │
└────────────────────────────┬────────────────────────────────┘
                             │  src/pipeline（加载上面资产 + 调 LLM）
                             ▼
                  RIA-TV++ 七阶段流水线（阶段0 → 5）
                             │
                             ▼
                  输出 skill 包（可下载 .zip）
        BOOK_OVERVIEW / candidates/ / verified.md / skills/<slug>/SKILL.md / plugin.json
        INDEX.md / GLOSSARY.md / DIGEST.md / test-prompts.json
                             │
                             ▼
                  src/web（FastAPI + 单页前端：上传/SSE/浏览）
```

---

## cangjie_core 资产清单（已全部接入流水线）

`cangjie_core/` 原样搬运自 cangjie-skill，是方法论的"真相源"。本项目的 `src/pipeline` 已全部复用，无遗漏：

| 资产 | 接入位置 |
|---|---|
| `methodology/00-overview.md`（RIA-TV++ 总览 + 6 条不变量） | 作为 system 前缀注入 阶段0 / 1.5 / 2，约束 LLM 遵守原子性、可追溯、可验证等不变量 |
| `methodology/01-stage0-adler.md` | 阶段 0（整书理解） |
| `methodology/02-stage1-parallel-extract.md`（并行提取编排） | 阶段 1 每个 extractor 的 system 前缀，落实切块/锚点/自检/id 前缀约定 |
| `methodology/03-stage1.5-triple-verify.md` | 阶段 1.5（三重验证） |
| `methodology/04-stage2-ria-plus.md` | 阶段 2（RIA++ 构造） |
| `methodology/05-stage3-zettelkasten.md` | 阶段 3（链接 / 术语词典） |
| `methodology/06-stage4-pressure-test.md` | 阶段 4（压力测试） |
| `methodology/07-stage5-deliver.md` | 阶段 5（DIGEST 交付） |
| `extractors/*.md`（framework/principle/case/counter-example/glossary，共 5 个） | 阶段 1 并行提取，候选 id 已按类型加前缀 `f01/p01/c01/ce01/g01` |
| `templates/*.template`（BOOK_OVERVIEW / SKILL / INDEX / DIGEST / test-prompts.json） | 各阶段产物模板 |

> **黄金对照语料**：上游仓库 `仓颉cangjie-skill-main/已蒸馏Skill中文书单/` 内含 30+ 本已蒸馏技能包（巴菲特、穷查理宝典、毛选、黄帝内经、孙子兵法、影响力、吴恩达 AI 课等），
> 目录布局（`BOOK_OVERVIEW.md` + `candidates/` + 每个 `<slug>/SKILL.md` + `test-prompts.json`）与本项目产出**完全一致**，可作为格式校验的参考答案或 Web 展示示例。

---

## 快速开始

### 1. 安装

```bash
git clone <your-fork>
cd cangjie-omni-distiller
python -m venv .venv && source .venv/bin/activate
pip install -e .
# 音视频转写需要：
pip install faster-whisper
# 并安装 ffmpeg：https://ffmpeg.org/download.html （加入 PATH）
```

### 2. 配置

```bash
cp .env.example .env
# 编辑 .env，至少填 OPENAI_API_KEY / OPENAI_BASE_URL / OPENAI_MODEL
```

### 3. 启动

```bash
python main.py
# 打开 http://localhost:8000
```

在网页里上传文件 → 填标题/作者 → 点"开始蒸馏" → 实时看进度 → 下载 skill 包。

### 命令行用法 (CLI)

安装后可直接用 `cangjie-distill` 命令（无需开网页）：

```bash
# 从文件蒸馏 skill 包（终端实时打印进度）
cangjie-distill distill ./我的书.pdf --title "我的书" --author "张三"

# 三处 gate 交互式确认（阶段0 骨架 / 阶段1.5 入选 / 装包前安全，逐项 y/N）
cangjie-distill distill ./talk.mp3 --no-confirm=false

# 自动复核已蒸馏 skill 的质量（读 evals/evals.json，可复用 skill-creator 的 eval 工具链）
cangjie-distill eval ./output/<slug>/skills/<skill-slug> --model llama3

# 启动 Web 服务（等价于 python main.py）
cangjie-distill serve --port 8000
```

---

## 支持的输入

| 类型 | 扩展名 | 处理方式 |
|------|--------|----------|
| 视频 | mp4/mov/mkv/avi/webm/m4v | ffmpeg 优先抽内嵌字幕；否则抽音频做 Whisper ASR |
| 音频 | mp3/wav/m4a/flac/ogg/aac | Whisper ASR |
| PDF  | pdf | PyMuPDF 抽取正文 |
| Word | docx（不支持旧版 .doc） | python-docx 抽取段落与表格 |
| 文本/字幕 | txt/md/srt/vtt/json/csv | 直读（字幕自动去时间轴） |

---

## 产出结构（每个 skill 包）

```
books/<slug>/
├── PIPELINE_STATE.md      # 流水线状态
├── BOOK_OVERVIEW.md       # 阶段0：全书骨架/术语/批判
├── verified.md            # 阶段1.5：通过三重验证的单元
├── VETTING.md             # 阶段4.5：安全审查报告（红旗清单）
├── INDEX.md               # 阶段3：skill 地图 + mermaid 引用图
├── GLOSSARY.md            # 阶段3：共享术语词典
├── DIGEST.md              # 阶段5：面向读者的精华长文
├── candidates/            # 阶段1：原始候选池
├── skills/<skill-slug>/   # 阶段2：每个 skill（agent-skills 布局）
│   ├── SKILL.md           # frontmatter 含 name/description/version/license（+URL 模式 homepage）
│   ├── test-prompts.json  # 阶段4：压力测试题（结构已对齐 skill-creator 的 evals.json）
│   └── evals/evals.json   # 阶段4：严格对齐 skill-creator 的 evals.json（其 eval 工具链可直接读取）
```

产出的 skills 可安装到 Claude Code（`~/.claude/skills/`）或 Cursor（`.cursor/skills/`），
也可直接喂给 darwin-skill 自动进化。

---

## 配置项（.env）

| 变量 | 说明 | 默认 |
|------|------|------|
| `OPENAI_API_KEY` | OpenAI 兼容 API Key；本地后端可填任意非空占位串 | — |
| `OPENAI_BASE_URL` | API 基址，可指向 DeepSeek/通义/本地 | `https://api.openai.com/v1` |
| `OPENAI_MODEL` | 模型名 | `gpt-4o-mini` |
| `WHISPER_MODEL` | ASR 模型大小 | `base` |
| `WHISPER_LANG` | ASR 语言 | `auto` |
| `AUTO_CONFIRM` | 三处确认 gate（阶段0 骨架 / 阶段1.5 入选 / 装包前安全）全部跳过直接跑完（Web/CLI 可运行时覆盖） | `true` |
| `RUN_PRESSURE_TEST` | 生成 test-prompts.json | `true` |
| `BLIND_TEST` | 执行独立盲测（更耗 token） | `false` |
| `VET_ENABLED` | 阶段 4.5 安全审查：静态扫描蒸馏产物红旗（灵感来自 LobsterAI skill-vetter） | `true` |

### 本地后端：Ollama / LM Studio

两者都提供 OpenAI 兼容接口，无需改代码：

- **Ollama**：`OPENAI_BASE_URL=http://localhost:11434/v1`，`OPENAI_MODEL=llama3`（先 `ollama pull llama3`）
- **LM Studio**：`OPENAI_BASE_URL=http://localhost:1234/v1`，`OPENAI_MODEL=` 你在 LM Studio 里加载的模型名

Web 界面「模型后端」下拉已内置这两个预设，选完自动填充 Base URL / 模型名，API Key 填 `ollama` 之类占位串即可。
本地小模型能力弱于云端大模型，蒸馏质量（尤其三重验证、压力测试）可能打折，建议优先用 7B+ 模型。

### 三处人工确认（cangjie 不变量 #5 完整闭环）

把 `AUTO_CONFIRM` 设为 `false`（或 Web 取消勾选「自动确认」），流水线会在三处**暂停**等待你拍板，
这正是 cangjie 不变量 #5「用户参与」的工程化落地：

| gate | 时机 | 弹窗内容 | 作用 |
|------|------|----------|------|
| `stage0` | 阶段0 整书理解之后 | 全书骨架的主要板块（勾选重点覆盖的） | 让蒸馏聚焦你关心的部分，避免跑偏 |
| `stage1_5` | 阶段1.5 三重验证之后 | 通过验证的候选单元名单（勾选保留的） | 决定哪些单元进入阶段2 构建 Skill |
| `preinstall` | 装包前（安全审查之后） | 每个 skill 的**安全审查红旗**（可取消勾选剔除该 skill） | 在 `npx skills add` 安装前就看到风险，决定是否纳入包 |

Web 是同一套弹窗 UI（按 gate 切换标题/提示，preinstall 还会展示每条红旗 + 风险徽标）；
CLI 是逐项 `y/N` 询问。三处任一取消勾选都只提示、不强制，最终是否安装仍由你决定。

---

## 项目结构

```
cangjie-omni-distiller/
├── cangjie_core/      # 原样内置的 cangjie-skill 资产（methodology/extractors/templates）
├── src/
│   ├── config.py       # 全局配置
│   ├── ingestion/      # 多模态摄取层（本项目新增）
│   ├── pipeline/       # RIA-TV++ 流水线编排（加载 cangjie 资产 + 调 LLM）
│   └── web/            # FastAPI 后端 + 单页前端
├── tests/              # 摄取层冒烟测试
├── output/             # 蒸馏产物（按 slug 分目录）
└── uploads/            # 上传临时文件
```

---

## 许可证

本项目代码以 **MIT** 许可证发布。`cangjie_core/` 内的文件归原作者 kangarooking 所有，
同样以 MIT 许可证提供，详见 [`cangjie_core/LICENSE-cangjie-upstream`](./cangjie_core/LICENSE-cangjie-upstream)
与 [`ATTRIBUTION.md`](./ATTRIBUTION.md)。

---

## 兄弟仓库可复用资产（生态对接）

工作区里还收集了一批相关仓库，以下几项可直接增强本项目：

| 仓库 | 可复用点 | 对接方式 |
|---|---|---|
| `谷歌agent-skills`（addyosmani） | 业界事实标准的 **agent-skills 格式**：`skills/<name>/SKILL.md` + 根 `plugin.json`，可 `npx skills add` 一键装进 Claude Code / Cursor / Codex / Copilot / Gemini 等 70+ agent | 让本工具产物**额外生成 `plugin.json`**（name/version/description），并把每个 skill 包在 `skills/` 目录下 → 蒸馏结果即可被主流 agent 直接安装调用（对应不变量 #6「可交付」） |
| `网易有道开源的 LobsterAI（龙虾 AI）` | 内含 30 个 SKILL.md，其中 **`skill-vetter`**（安全优先的 skill 审查协议：红旗清单 + 风险分级 + 输出报告模板）与 **`skill-creator`**（Anthropic 官方：skill 的"解剖结构"、渐进式披露、test-case/evals 格式、描述触发优化）最值得借鉴 | **已接入三项**：① 新增**阶段 4.5 安全审查**（复用 skill-vetter 红旗清单 → `VETTING.md`，并接进装包前确认弹窗，不变量 #5）；② 阶段4 把 `test-prompts.json` 字段**对齐 skill-creator 的 `evals.json`**，并额外写出严格合规的 `evals/evals.json`；③ 新增 `cangjie-distill eval` 本地子命令，复用该 evals.json 做自动复核（对应不变量 #4 可验证） |
| `提升用户绘图效率与专业性drawio-skill-main` | 成熟的 **agent-skills 格式范例**，SKILL.md frontmatter 极规范（version/license/homepage/compatibility/platforms/metadata），并曾用 **skillspector** 校验格式合规 | **已接入**：产物 SKILL.md 现补全 `version`/`license`（URL 模式补 `homepage`），对齐 agent-skills 规范 frontmatter，提升 `npx skills add` 兼容性与 skillspector 通过率 |
| `自适应网页抓取框架Scrapling-main` | Python 抓取库，能把任意网页/文章抓成 markdown，且自带 `agent-skill/` | 新增 **URL 输入模态**：粘贴链接 → Scrapling 取 markdown → 进现有摄取层（无需新流水线） |
| `外包团队卖大几万的 AI Agent 项目awesome-llm-apps-main` | 其 `agent_skills/` 同样用 agent-skills 格式，并含 "Self-Improving Agent Skills"（自动进化）| 印证格式标准；其"自进化"思路可对接 cangjie 的 darwin 进化不变量 |
| `面向开发者企业用户的 RAG 知识库搭建工具链SAG-main` | 企业级 RAG 工具链 | 可选：把蒸馏出的 skill 存入 RAG，做跨书检索 / 问答 |
| `大厂 AI 系统提示词档案库system_prompts_leaks-main` / `Mr.-Ranedeer-AI-Tutor-main` | 大厂系统提示词、著名 AI Tutor 提示词 | 提示词工程参考（启发性，非直接集成） |
| `本地优先的代码智能图谱工具code-review-graph-main` / `马斯克grok-build-main` | 代码图谱 / Rust+X 项目 | 与本工具（书→skill）关联弱，暂不用 |

> 注：这些兄弟仓库多为**双层嵌套目录**（外层中文名 + 内层真实仓库），引用路径时注意多进一层。

---

## 安装到主流 Agent（plugin.json）

产物目录自带 `plugin.json` 清单，格式对齐 [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) 的事实标准，
因此蒸馏完即可被 `npx skills` 一键装进 Claude Code / Cursor / Codex / Copilot / Gemini 等 70+ agent：

```bash
# 1) 蒸馏得到产物目录 output/<slug>/（内含 plugin.json + skills/<name>/SKILL.md）
cangjie-distill distill book.pdf --title "穷查理宝典"

# 2) 用官方 skills CLI 安装（本地目录）
npx skills add ./output/<slug>

# 或装进 Claude Code / Cursor / Codex 等指定 agent（详见 skills CLI 文档）
```

> 每个 skill 的 `SKILL.md` frontmatter 已含 `name` + `description`（含"何时调用 / 何时不调用 / trigger 信号"），
> 并补全 `version` / `license`（URL 模式附 `homepage`）以对齐 agent-skills 规范 frontmatter，
> 直接满足 agent 的触发条件识别——这就是 cangjie 不变量 #6「可交付」的落地。

## 蒸馏产物安全审查（Vetting，阶段 4.5）

> 灵感来自网易有道开源的 **LobsterAI `skill-vetter`**。

本工具现在支持「粘贴 URL 直接蒸馏」，网页内容可能含提示注入，诱导蒸馏出的 skill 去外传数据、
拉取可疑脚本、窃取凭证。因此在打包前插入一个**轻量、确定性的静态审查**：

- 纯正则扫描每个 `SKILL.md`（及未来附带的 `scripts/`），对照 skill-vetter 的红旗清单：
  `curl/wget` 外发、`eval/exec` 动态执行、`base64` 解码、读取 `~/.ssh`/`~/.aws`/`.env`、
  读取 agent 记忆文件（`MEMORY.md` 等）、索要密钥/令牌、直连 IP、混淆代码、提权等。
- 命中则按风险分级（LOW / MEDIUM / HIGH）写入 `VETTING.md`，并在 `task.done()` 结果里标出
  `vet.flagged` 列表——**只提示、不拦截**，最终是否 `npx skills add` 由你决定（不变量 #5 用户参与）。
- 用 `VET_ENABLED=false` 可关闭（默认开启，成本可忽略）。

```bash
# 审查结果随产物一并生成：
output/<slug>/VETTING.md
```

## 自动复核质量（eval 子命令 + evals.json）

阶段4 生成的 `test-prompts.json` 已**字段对齐 Anthropic skill-creator 的 `evals.json`**
（见其 `references/schemas.md`：`skill_name` + `evals[].{id,prompt,expected_output,files,expectations}`），
同时额外写出严格合规的 `skills/<slug>/evals/evals.json`——也就是 skill-creator 的 eval 工具链**直接读取**的位置。
这意味着蒸馏出的 skill 既能进我们这套流水线，也能零转换地丢进 skill-creator 跑它的 benchmark/viewer。

本项目另提供一个**本地 eval runner**，用你配置的 OpenAI 兼容后端模拟「加载了该 skill 的 agent」
执行每个用例、并对 `expectations` 逐条让 LLM 当客观评委打分，产出 `eval_results.json` 与通过率：

```bash
# 复核某个已蒸馏 skill（含 evals/evals.json 或 test-prompts.json）
cangjie-distill eval ./output/<slug>/skills/<skill-slug> \
    --base-url http://localhost:11434/v1 --model llama3

# 输出：
#   通过率：100%（3/3）
#   结果：./output/<slug>/skills/<skill-slug>/eval_results.json
```

- 输入：优先读 `evals/evals.json`（skill-creator 标准位），回退 `test-prompts.json`
- 评分：对每个 `expectation` 让 LLM 判定是否满足（含 `evidence`），全部满足才算该用例通过
- 输出：`eval_results.json`（结构化，可被 skill-creator 的 viewer / 你自己的看板复用）
- 本地后端（Ollama/LM Studio）同样可用，把质量复核成本降到可反复跑

> 这样「蒸馏 → 对齐 evals.json → 自动复核」形成闭环，对应不变量 #4「可验证」。

## URL 输入（网页 / 文章直接蒸馏）

除上传文件外，也可粘贴一个链接，工具会用 Scrapling 抓取页面并转成 markdown，再走同一条流水线：

- **Web**：上传卡片里新增「或粘贴链接」输入框，填链接即可（与文件二选一）。
- **CLI**：`cangjie-distill distill --url https://example.com/some-article --title "某文章"`
- 依赖：`scrapling` / `markdownify` / `curl_cffi` / `playwright`(仅 Python 包) / `browserforge`，已写入 `pyproject.toml`。

---

## Roadmap

- [ ] 批量任务队列 + 断点续跑（复用 PIPELINE_STATE.md）
- [x] 阶段 1.5 的人工确认交互界面
- [x] 本地模型（Ollama / LM Studio）后端适配
- [x] 产物生成 plugin.json，可被 `npx skills add` 装进 Claude Code / Cursor / Codex 等
- [x] URL 输入（Scrapling 抓取网页 → markdown → 蒸馏）
- [x] 阶段 4.5 安全审查（LobsterAI skill-vetter 启发，静态红旗扫描 → VETTING.md）
- [x] 阶段 0 骨架确认弹窗（cangjie 不变量 #5 完整闭环：stage0 / stage1.5 / 装包前 三处 gate）
- [x] 装包前安全确认弹窗：VETTING 红旗接进 Web 确认弹窗，安装前即可剔除风险 skill
- [x] `test-prompts.json` 对齐 skill-creator 的 `evals.json`，并新增 `cangjie-distill eval` 本地自动复核子命令
- [ ] 盲测结果可视化与回炉重做
