# BUGS.md — 缺陷修复记录（cangjie-omni-distiller）

本文件记录项目开发过程中定位并修复的关键缺陷，按发现时间倒序排列。
每条含：**症状 → 根因 → 修复 → 涉及文件**。便于回溯与避免重蹈覆辙。

---

## BUG-010 · Web 确认弹窗关不掉、挡住"开始蒸馏"按钮

- **严重度**：高（阻断 Web 使用）
- **症状**：页面一加载，空确认弹窗（阶段 0 骨架确认）就常驻、遮住下方"开始蒸馏"按钮；点 ✕ 关闭 / 点遮罩 / 点"确认并继续"都关不掉；换浏览器、清缓存、强刷均无效。
- **根因（纯 CSS，与 JS 无关）**：`src/web/static/style.css` 中两条规则优先级完全相同（均为单 class）：
  - 第 28 行 `.hidden { display: none; }`
  - 第 72 行 `.modal-mask { display: flex; }`
  
  同级选择器后写者胜，`.modal-mask`（在后）的 `display:flex` 永久压过 `.hidden` 的 `display:none`。于是 `hidden` 类/属性**完全失效**，弹窗始终 `display:flex`；JS 里 `classList.add("hidden")` 改了类名但 CSS 不认，所以关不掉。
  > 这也是此前几版 JS 修复（空列表自动跳过、关闭按钮、点遮罩关闭）"看似没生效"的真正原因——不是 JS 没跑，是 CSS 把显示锁死了。
- **修复**：在 `.modal-mask` 规则后新增**更高优先级**规则（双 class，优先级 0,2,0 > 0,1,0）：
  ```css
  .modal-mask.hidden { display: none; }
  ```
- **涉及文件**：`src/web/static/style.css`（第 78 行，`.modal-mask` 规则之后）
- **教训**：给带特定类的元素用 `hidden` 控制显隐时，**不能依赖同级 `.hidden` 规则**，必须配对写 `.x.hidden` 高优先级规则，否则会被组件自身 `display` 覆盖。
- **状态**：✅ 已修复并验证（服务端返回新 CSS，刷新页面即生效）

---

## BUG-009 · `eval` 子命令评分全部判 false（假阴性，通过率 0/7）

- **严重度**：高（质量门失效，给出错误结论）
- **症状**：`cangjie-distill eval <skill>` 跑出 0/7 通过，但抽查 `output` 字段发现模型回答质量很高（漏斗阶段诊断、"记了很多却用不上"的解释、转化方向都讲到了），每条 `expectation.passed` 却是 `false`、`evidence` 为空。
- **根因**：`src/eval/runner.py` 的逐条评分调用 `max_tokens=300` 太小——reasoning 模型把整个预算耗在 "Let me analyze step by step…" 思维链上，**根本没输出 JSON**，`extract_json` 返回 `None` → 每条默认 `passed=false`、`evidence` 空。
- **修复**（`src/eval/runner.py`）：
  - 新增 `_grade()`：评分预算 300 → 800，解析失败带「严格模式」提示重试一次。
  - 新增 `_grade_batch()`：**一次调用批量给所有 expectations 打分**（返回长度对齐的 `[{passed, evidence}]`），把 7×3≈21 次调用降到 7 次，并带重试与截断容错。
- **涉及文件**：`src/eval/runner.py`、`src/pipeline/parsers.py`（`extract_json` 截断容错，见 BUG-008）
- **状态**：✅ 已修复并验证（样例 skill 真实通过率 **86%（6/7）**，`eval_results.json` 正确写入；退出码 1 是设计的质量门禁 `passed != total`，非错误）

---

## BUG-008 · 阶段 1.5 验证通过 0 个单元（JSON 被 `rejected` 列表截断）

- **严重度**：高（蒸馏产物为空包）
- **症状**：七阶段全跑通、不再崩，但阶段 1.5 报告"通过 0 个单元"，最终产物 0 个 skill；`verified.md` 里模型明明筛出了 5–6 个通过单元。
- **根因**：旧 `stage1_5_verify` 让模型一次调用**既要写人读散文、又要输出机器 JSON**，且 `rejected` 列表有 11 个、`max_tokens=3500` 不够，`rejected` 数组被截断在半路，导致**整块 JSON 非法** → `extract_json` 解析为 `None` → 0 skill。
- **修复**：
  - `src/pipeline/stages.py` 的 `stage1_5_verify` 改为**只让模型输出 `passed` 数组**，`rejected` 由代码从候选中剔除 `passed` 推导，输出量减半，根治截断。
  - `src/pipeline/parsers.py` 的 `extract_json` 新增 `_load_json_repair()`：对尾部逐步截断字符，救回任何被 `max_tokens` 截断的 JSON。
- **涉及文件**：`src/pipeline/stages.py`、`src/pipeline/parsers.py`
- **状态**：✅ 已修复并验证（稳定产出 6 个 skill）

---

## BUG-007 · VETTING 安全审查误报（`obfuscated_code` 命中中文"混淆"）

- **严重度**：中（产物被打红旗、需人工复核）
- **症状**：VETTING 报告 5/6 skill 命中"obfuscated_code"红旗，但抽查 SKILL.md 内容均为正常笔记方法论。
- **根因**：`src/pipeline/vet.py` 的红旗规则把中文词"混淆"（如"概念混淆"）当红旗特征，造成误报。
- **修复**：该规则改为只匹配真正的代码混淆特征（`obfuscate` / `packed` / `eval(function…)` 等），去掉中文词。复算后 6/6 CLEAN。
- **涉及文件**：`src/pipeline/vet.py`
- **状态**：✅ 已修复并验证（重算 6/6 CLEAN）

---

## BUG-006 · 阶段 1 上下文溢出崩（reasoning 模型窗口有限）

- **严重度**：高（蒸馏中途崩溃）
- **症状**：阶段 0（Adler 分析）成功，阶段 1 并行提取器全部报 `400 Context size has been exceeded`。
- **根因**：阶段 1 的 5 个提取器各自把「整份 overview + 方法论 + 提取器说明」塞进 prompt，再叠加 `max_tokens=4000`，总 token 超出本地 reasoning 模型（LM Studio `qwen3.5-27b-claude-4.6-opus-reasoning-distilled`）的上下文窗口。
- **修复**：
  - `src/pipeline/llm.py` 的 `chat()` 加上下文溢出自愈：捕获 `BadRequestError`，把输出预算减半重试直到塞得下（下限 768）；并对 reasoning 模型 `content` 空、`reasoning_content` 有值的情况做回退。
  - `src/config.py` 新增 `LLM_MAX_TOKENS`（护栏 8192）与 `OVERVIEW_FOR_EXTRACT_CHARS`（限制阶段 1 传入 overview 体量）。
  - `src/pipeline/stages.py`：阶段 1 提取器 `max_tokens` 4000→2048 且 overview 截断；阶段 1.5 4500→2500；阶段 5 5000→3000。
- **涉及文件**：`src/pipeline/llm.py`、`src/config.py`、`src/pipeline/stages.py`
- **状态**：✅ 已修复并验证（七阶段全程跑通）

---

## 共性规律（同源根因）

BUG-006 / 008 / 009 本质是**同一类问题在三个位置的变体**：

> 本地 **reasoning 模型**的输出预算会被思维链（reasoning_content）挤占，导致需要的结构化 JSON 被 `max_tokens` 截断或根本不输出 → 解析为空 → 业务逻辑误判（0 skill / 0 通过）。

应对铁律：
1. 凡「模型既要思考又要输出结构化 JSON」之处，`max_tokens` 必须给足（推理预算 + JSON 预算）；
2. `extract_json` 必须带截断容错（尾部逐步修复）；
3. 一次性只让模型输出"必要的最小 JSON"，其余（散文报告、rejected 列表）由代码确定性合成。

---

## 硬件环境坑（非代码缺陷，但影响本地跑通）

- **Ollama `qwen3.6` 在 Intel Arc Pro B70 的 Vulkan 后端 segfault**（推理进程崩溃，`wsarecv: connection forcibly closed`）。非显存问题，是 qwen3.5-MoE 架构与 Ollama 0.32.3 Vulkan 的兼容性 bug。→ 改用 **LM Studio**（走 SYCL，兼容性远好），加载 `qwen3.5-27b-claude-4.6-opus-reasoning-distilled`（16.5GB，27GB 卡轻松容纳）。
- **git clone 因 Windows schannel 证书吊销失败**（`CRYPT_E_NO_REVOCATION_CHECK`）→ 改用 Python `urllib` 直连（OpenSSL 不查吊销）。
