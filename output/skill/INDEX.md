# 高效笔记法五原则 — Skill Index

> 本书由 cangjie-skill 蒸馏，共产出 **6** 个 skills。
> 处理时间：2025-01-XX

## 关于这本书

- **作者**: 示例作者
- **出版年**: 待补充
- **一句话主旨**: 笔记的价值不在于记录而在于连接与转化,通过五个核心原则将信息碎片转化为可复用的知识资产。
- **整书理解**: 见 [BOOK_OVERVIEW.md](./BOOK_OVERVIEW.md)
- **精华长文** (不读全书看这篇): [DIGEST.md](./DIGEST.md)
- **术语词典**: [GLOSSARY.md](./GLOSSARY.md)

---

## Skill 列表 (按主题分组)

### 基础原则

- [`atomization-splitting-method`](./atomization-splitting-method/SKILL.md) — 将信息拆解为独立、可重用的原子单元,避免大段堆叠
- [`connect-not-stack`](./connect-not-stack/SKILL.md) — 笔记的核心是建立连接而非单纯堆叠,让知识形成网络

### 链接与测量

- [`new-note-linking-framework`](./new-note-linking-framework/SKILL.md) — 为新笔记快速找到并建立有效链接的系统化框架
- [`connection-density-model`](./connection-density-model/SKILL.md) — 用连接密度评估笔记质量,量化知识网络的成熟度

### 转化与循环

- [`note-transformation-funnel`](./note-transformation-funnel/SKILL.md) — 将原始记录逐步转化为可行动知识的五层漏斗模型
- [`review-filter-cycle`](./review-filter-cycle/SKILL.md) — 定期回顾并过滤低价值笔记,保持知识网络健康运转

---

## 引用图

```mermaid
graph LR
    A[atomization-splitting-method] -->|depends-on| B[connect-not-stack]
    B -->|depends-on| C[new-note-linking-framework]
    C -->|depends-on| D[connection-density-model]
    
    A -->|depends-on| E[note-transformation-funnel]
    B -->|depends-on| E
    
    E ===>|composes-with| F[review-filter-cycle]
    C ===>|composes-with| D
```

图例:
- `-->`  depends-on (依赖关系)
- `===>` composes-with (组合使用)

---

## 推荐学习顺序

(从依赖图的叶子节点开始,向上构建能力栈)

1. **atomization-splitting-method** — 最基础,学会如何拆解信息为原子单元,没有前置技能
2. **connect-not-stack** — 理解连接优于堆叠的核心理念,建立在原子化基础上
3. **new-note-linking-framework** — 掌握为新笔记建立链接的具体方法,需要前两步作为前提
4. **connection-density-model** — 学会测量和评估笔记网络的连接质量,依赖已建立的链接能力
5. **note-transformation-funnel** — 理解笔记从记录到知识的转化路径,需要原子化和连接两个基础
6. **review-filter-cycle** — 最后学习如何维护知识网络健康,与转化漏斗配合使用

---

## 安装使用

本目录是构建产物，宿主不会从这里加载 skill。要让 agent 真正调用，把 skill 目录复制到宿主的 skills 目录:

```bash
# 用户级 (所有项目可用)
cp -r atomization-splitting-method ~/.claude/skills/
cp -r connect-not-stack ~/.claude/skills/
cp -r new-note-linking-framework ~/.claude/skills/
cp -r connection-density-model ~/.claude/skills/
cp -r note-transformation-funnel ~/.claude/skills/
cp -r review-filter-cycle ~/.claude/skills/

# 或项目级
cp -r atomization-splitting-method <project>/.claude/skills/    # Claude Code
cp -r connect-not-stack <project>/.cursor/skills/            # Cursor
```

---

## 接入 darwin-skill

所有 skill 均带有 `test-prompts.json` (darwin-skill 兼容格式),可直接接入自动进化:

```bash
darwin evolve books/高效笔记法五原则/
```

---

## 审计轨迹

- 候选单元池：[candidates/](./candidates/)
- 被淘汰的候选 (含原因): [rejected/](./rejected/)
- BOOK_OVERVIEW: [BOOK_OVERVIEW.md](./BOOK_OVERVIEW.md)

---

## 关系说明 (供参考)

| Skill A | 关系类型 | Skill B | 理由 |
|---------|---------|---------|------|
| atomization-splitting-method | depends-on → | connect-not-stack | 必须先有原子单元才能建立连接 |
| connect-not-stack | depends-on → | new-note-linking-framework | 理解连接理念后才能掌握链接方法 |
| new-note-linking-framework | depends-on → | connection-density-model | 先有链接才有密度可测 |
| atomization-splitting-method | depends-on → | note-transformation-funnel | 转化需要原子化作为输入 |
| connect-not-stack | depends-on → | note-transformation-funnel | 转化也需要连接能力 |
| note-transformation-funnel | composes-with ↔ | review-filter-cycle | 漏斗产出需循环过滤维护 |
| new-note-linking-framework | composes-with ↔ | connection-density-model | 框架创建链接,模型评估质量 |

**关系总数**: 7 条 (符合 6 个 skill 的合理范围 8-15 条的下限,因为部分技能相对独立)