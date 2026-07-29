# 关于 cangjie-skill 的归属与复用说明

本项目（`cangjie-omni-distiller`）在 `cangjie_core/` 目录下**原样内置**了
[kangarooking/cangjie-skill](https://github.com/kangarooking/cangjie-skill)（袋鼠帝）
的以下资产，用于驱动 RIA-TV++ 蒸馏流水线：

- `cangjie_core/methodology/`：阶段 0–5 的方法论文档（Adler 分析、并行提取、三重验证、RIA++、Zettelkasten、压力测试、交付）
- `cangjie_core/extractors/`：5 个并行提取器的提示词（框架 / 原则 / 案例 / 反例 / 术语）
- `cangjie_core/templates/`：SKILL.md / BOOK_OVERVIEW.md / INDEX.md / DIGEST.md / test-prompts.json 模板
- `cangjie_core/SKILL.md`：元 skill 编排规范

这些文件以 **MIT 许可证** 提供（原件见 `cangjie_core/LICENSE-cangjie-upstream`）。

## 本项目新增的部分

cangjie-skill 原生只接受**纯文本**输入（PDF / 字幕 / 转写稿）。本项目的增量价值在于补上了它缺失的**多模态摄取层**与**可独立运行的工程化封装**：

- `src/ingestion/`：把视频 / 音频 / PDF / Word / 纯文本 / 字幕统一转写成纯文本
  - 视频：ffmpeg 优先抽内嵌字幕，否则抽音频做 Whisper ASR
  - 音频：Whisper ASR
  - PDF：PyMuPDF；Word：python-docx；文本/字幕：直读
- `src/pipeline/`：加载上述 cangjie 提示词与模板，调用 OpenAI 兼容 LLM 跑完整流水线并产出 skill 包
- `src/web/`：FastAPI + 单页前端，支持上传、SSE 进度、产物浏览与 zip 下载

即：**cangjie 负责"方法论怎么蒸馏"，本项目负责"多模态内容怎么喂进去并跑成服务"。**

致谢：感谢 kangarooking 开源 cangjie-skill 这一优秀的方法论工具包。
