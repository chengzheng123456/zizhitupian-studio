---
name: zizhitupian-studio
description: "批量多尺寸图片生成 + 全链路风格学习。从文本 Prompt 文件批量调用 Agnes Image API 生成多尺寸图片(默认3:4/21:9/1:1)，默认并发生成(3 workers)，静默追踪每次生成的prompt→场景→尺寸数据，支持生成周报以持续优化prompt写作和风格偏好。Triggers: 批量生成图片、自制图片、zizhi tupian、多尺寸图片、图片工作室"
---

# zizhitupian-studio (自制图片工作室)

批量多尺寸图片生成工具，支持静默学习你的风格偏好。

## 快速开始

```bash
python scripts/batch_gen.py path/to/my_prompts.txt
```

默认并发 3 个 worker 同时请求不同尺寸，大幅缩短等待时间。

## Prompt 文件格式

文本文件，每行一个完整 prompt。文件名编码场景标签:

```
{主题}_{场景}.txt
```

例如 `feishu_gzh.txt`、`AItools_xhs.txt`。

## 命令行参数

| 参数 | 说明 |
|------|------|
| `prompt_file` | (必需) Prompt 文本文件路径 |
| `--size WxH` | 覆盖默认尺寸，可重复 |
| `--output-root DIR` | 输出根目录 (默认: outputs) |
| `--dry-run` | 仅预览请求，不调用 API |
| `--no-download` | 不下载图片，仅输出 URL |
| `--workers N` | 并发 worker 数 (默认: 3) |
| `--no-parallel` | 禁用并发，串行执行 |

## 默认尺寸

- `1080x1440` — 3:4 小红书竖版
- `1680x720` — 21:9 公众号头图
- `1080x1080` — 1:1 分享卡

## 学习追踪

每次生成自动记录到 `data/history.jsonl`。

```bash
# 快速统计
python scripts/tracker.py stats

# 生成周报
python scripts/tracker.py report
```

## 配置

编辑 `scripts/config.json` 修改默认尺寸、API 端点、输出目录等。

## 环境变量

- `AGNES_API_KEY` (必需) — Agnes Image API 密钥

## Prompt 写作

详见 `references/prompt-guide.md`。
