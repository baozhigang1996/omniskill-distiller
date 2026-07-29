# 投稿 chinese-independent-developer —— PR 草稿（程序员版，已填实）

> GitHub 用户名：`baozhigang1996` | 展示名：**宝志刚** | 城市：**曲靖**
> ⚠️ **投稿前必做**：先把 `omniskill-distiller` 推到公开仓库（当前截图显示 "You don't have any public repositories yet"）。黄页要求条目有可访问网址，没有公开仓库就没有可填链接。

## 1. 放哪个版面？（关键）
主版面入选标准原文：**「必须是网站或 App，不能是开发者工具或论坛型网站」**。

omniskill-distiller 是 **CLI + Web 的开发者工具**（需要 `pip install` / 命令行），按规则**不能进主版面**，应投 **程序员版面** `pages/README-Programmer-Edition.md`（该版面专收「使用需要命令行或写代码」的开源工具/博客）。

## 2. 条���文本（已按 CONTRIBUTING 的「先定性，再加分」洗过）
```
#### 宝志刚(曲靖) - [GitHub](https://github.com/baozhigang1996)
* :white_check_mark: [Omniskill Distiller](https://github.com/baozhigang1996/omniskill-distiller)：开源命令行 + Web 工具，把视频 / 音频 / PDF / Word / 文本蒸馏为可安装到 Claude Code、Cursor 等 70+ agent 的 AI Skills 包；支持本地模型（Ollama / LM Studio），产出自带安全审查与自动评测 - [更多介绍](https://github.com/baozhigang1996/omniskill-distiller)
```

> 注：只列 omniskill-distiller 这一个产品。那 6 个蒸馏出的 skill 包是**产物示例**，不是独立产品；若想展示，可把 `- [更多介绍](...)` 链到 `output/<slug>/` 目录。

## 3. 插入位置
在 `pages/README-Programmer-Edition.md` 里找到**当天日期小节**（如 `### 2026 年 X 月 X 号添加`），把上面整块粘贴到该小节**最前面**（最新添加排最前）。

## 4. PR 信息
- **标题**：`新增项目：Omniskill Distiller（程序员版）`
- **正文**：
```
新增一个独立开发者工具：Omniskill Distiller

- 把视频 / 音频 / PDF / Word / 文本多模态输入，蒸馏为可安装到 Claude Code、Cursor、Codex 等 70+ agent 的 AI Skills 包
- 复用 cangjie-skill 的 RIA-TV++ 方法论：七阶段流水线 + 三重验证 + 压力测试
- 支持本地模型（Ollama / LM Studio），无需云端 Key 也能跑
- 产物自带安全审查（VETTING）与自动评测（eval），形成「蒸馏 → 验证」闭环
- CLI + Web 双模式，MIT 开源

放在程序员版面（开发者工具），符合收录标准。
```

## 5. 投稿步骤（按顺序）

### Step 0：推公开仓库（当前缺失！）
```bash
cd C:\Users\bzg06\Desktop\skill\omniskill-distiller
git init
git add -A
git commit -m "initial: Omniskill Distiller v0.1"
git branch -M main
git remote add origin https://github.com/baozhigang1996/omniskill-distiller.git
git push -u origin main
```
> 如果还没在 GitHub 上创建 `omniskill-distiller` 仓库，先去 https://github.com/new 创建一个（Public，不要勾 README / .gitignore，因为本地已有）。

### Step 1：Fork 黄页仓库
浏览器打开 https://github.com/1c7/chinese-independent-developer → 点 Fork → Fork 到你的账号下。

### Step 2：编辑程序员版面
在你 fork 的仓库里，打开 `pages/README-Programmer-Edition.md`，点 ✏️ 编辑：
1. 找到**今天日期小节**（如 `### 2026 年 7 月 29 号添加`）；如果没有，在文件顶部 `---` 分隔线后新建一个。
2. 把第 2 节的条目文本**粘贴到该小节最前面**（排在已有条目之上）。
3. 提交（commit message 写 `docs: add Omniskill Distiller`）。

### Step 3：发起 PR
从你 fork 的分支向 `1c7/chinese-independent-developer` 的 `master` 开 PR，标题和正文用第 4 节的内容。

### 备选：走 Issue + 🚀 机器人（省事但需维护者配合）
在黄页仓库的 Issue #160 下评论上面条目文本，等维护者 `1c7` 点 🚀 后机器人自动处理。注意机器人默认改的是主版面 `README.md`，程序员版可能需要手动 PR 更稳。
