"""RIA-TV++ 蒸馏流水线：复用 cangjie_core 里的提示词与模板。

注意：不要在此顶层 import runner，否则会连带拉起 ingestion（scrapling 等重型依赖），
导致单独引入 parsers / llm 做轻量测试或 eval 时被拖垮。需要 run_distill 时请直接
`from src.pipeline.runner import run_distill`。
"""
