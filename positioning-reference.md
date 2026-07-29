# 同类定位参考（翻「中国独立开发者项目列表」最新添加的产品）

> 目的：给 omniskill-distiller 找对标，提炼投稿时的一句话差异化。

## 一、最接近的同侪（程序员版，因为 omniskill 也是开发者工具）

| 项目 | 作者 | 定位 | 与 omniskill 的关系 |
|---|---|---|---|
| **Doc2Md** | Limo(深圳) | 把 PDF / Word / Excel 转成「Agent 友好的 Markdown」 | **最强对标**。同属「文件 → Agent 可用格式」。Doc2Md 止步于"可读"，omniskill 更进一步到"可调用 + 可验证"。可写："Doc2Md 的下一步"。 |
| **shex** | Limo(深圳) | 自然语言 → 命令行 shell agent，支持多轮试错 | 同属"把人的意图变成 agent 能执行的东西"。差异：shex 是实时对话式；omniskill 是离线批量蒸馏成**持久 skill 包**。 |
| **CodeScope** | Tim | 代码图引擎 + MCP 工具链，让 AI 验证代码 | 同属"给 agent 加能力"。差异：CodeScope 面向代码正确性；omniskill 面向知识/方法论沉淀。 |
| **Vibe Roaster** | PinkR1ver | 本地读 AI 编程会话，生成人格卡 | 同属"本地优先、隐私优先的 AI 编程辅助"。可佐证 omniskill 的"本地模型可跑"卖点。 |
| **CrewBee / Waggle / PilotDeck** | Perrin Yong | AI Agent 框架 / 治理运行时 / 控制台 | 同属 agent 基础设施。它们"指挥 agent"，omniskill"给 agent 造弹药（skill）"，**互补不竞争**。 |
| **Adeve** | Jackeyhate9 | 面向独立开发者的 AI 项目推广工作台 | 同属"开发者工具"，但方向不同（推广 vs 蒸馏）。 |

## 二、主版面里可借鉴的「一句话介绍」句式
- `cocodot LLM 降智检测`：`免费的 LLM API「降智/偷换模型」在线检测……Key 仅用于当次检测、不落库不留存`
  → 学它的**「隐私/安全」加分句式**。omniskill 也有："产物自带安全审查，本地模型可跑不传云"。
- `Doc2Md`：`将 PDF、Word、Excel 等多种格式文件转换成 Agent 友好的 Markdown 格式`
  → 学它的**「XX → Agent 友好」定性句式**。omniskill 可写成 "XX → 可安装 Skills 包"。

## 三、给你的定位建议
- **主标签**：`AI Agent 工具 / 知识蒸馏 / 开发者效率`。
- **一句话差异化（投稿语核心）**：
  > 不只是把内容喂给 agent 读，而是把内容**变成 agent 能直接安装调用的 skill**，且自带安全审查与自动评测闭环。
- **对标锚点**：比 Doc2Md 多一步「可执行 + 可验证」；比纯 prompt 库多「方法论 + 流水线 + 质量门禁」。
- **借势趋势**：`Vibe Roaster`、`cocodot` 都在打"本地优先 / Key 不留存"牌，omniskill 的「支持 Ollama / LM Studio 本地模型」正好踩中这股风。
- **避免的坑**：主版面明确不收开发者工具；别投错版面，否则会被维护者退回。
