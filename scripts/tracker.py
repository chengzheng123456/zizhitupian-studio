#!/usr/bin/env python3
"""zizhitupian-studio tracker: silent learning + periodic reports."""
import argparse, json, re, sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DATA_DIR = SCRIPT_DIR.parent / "data"
HISTORY = DATA_DIR / "history.jsonl"
REPORTS = DATA_DIR / "reports"

STYLE_KEYWORDS = [
    "科幻", "科技", "深蓝", "渐变", "蓝色", "发光", "粒子",
    "极简", "简洁", "现代", "干净", "留白", "高对比",
    "电影级", "4K", "超清", "海报", "商业",
    "手绘", "怪诞", "Ian", "纯白", "暖色",
    "几何", "抽象", "数据流", "网格",
    "暗色", "赛博", "霓虹", "光晕", "辉光",
    "杂志", "Swiss", "瑞士", "排版",
]

def load_history(cutoff=None):
    records = []
    if not HISTORY.exists():
        return records
    with open(HISTORY, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                if cutoff:
                    t = datetime.strptime(rec["time"], "%Y-%m-%d %H:%M:%S")
                    if t < cutoff:
                        continue
                records.append(rec)
            except (json.JSONDecodeError, KeyError):
                continue
    return records

def extract_style_tags(prompt):
    tags = []
    for kw in STYLE_KEYWORDS:
        if kw in prompt:
            tags.append(kw)
    return tags

def cmd_stats():
    records = load_history()
    if not records:
        print("No history yet.")
        return
    ok = [r for r in records if r["status"] == "ok"]
    fail = [r for r in records if r["status"] != "ok"]
    scenarios = Counter(r["scenario"] for r in records)
    sizes = Counter(r["size"] for r in records)
    tags = Counter()
    for r in ok:
        for t in extract_style_tags(r["prompt"]):
            tags[t] += 1
    print(f"Total: {len(records)} (OK: {len(ok)}, Fail: {len(fail)})")
    print(f"\nScenarios: {dict(scenarios.most_common(5))}")
    print(f"Sizes: {dict(sizes.most_common(5))}")
    print(f"Style tags: {dict(tags.most_common(10))}")

def cmd_report():
    now = datetime.now()
    cutoff = now - timedelta(days=7)
    records = load_history(cutoff=cutoff)
    prev_cutoff = cutoff - timedelta(days=7)
    prev_records = load_history(cutoff=cutoff)
    prev_records = [r for r in prev_records if r["time"] < cutoff.strftime("%Y-%m-%d")]

    if not records:
        print("No records in the past 7 days.")
        return

    ok = [r for r in records if r["status"] == "ok"]
    fail = [r for r in records if r["status"] != "ok"]
    scenarios = Counter(r["scenario"] for r in records)
    sizes = Counter(r["size"] for r in records)
    tags = Counter()
    for r in ok:
        for t in extract_style_tags(r["prompt"]):
            tags[t] += 1

    report = []
    report.append(f"# zizhitupian-studio 周报")
    report.append(f"> {cutoff.strftime('%Y-%m-%d')} ~ {now.strftime('%Y-%m-%d')}")
    report.append("")
    report.append(f"## 概览")
    report.append(f"- 总生成: {len(records)} 次")
    report.append(f"- 成功: {len(ok)} 次 ({100*len(ok)//max(len(records),1)}%)")
    report.append(f"- 失败: {len(fail)} 次")
    report.append("")
    report.append(f"## 场景分布")
    for sc, n in scenarios.most_common(5):
        report.append(f"- {sc}: {n} 次")
    report.append("")
    report.append(f"## 尺寸偏好")
    for sz, n in sizes.most_common(5):
        report.append(f"- {sz}: {n} 次")
    report.append("")
    report.append(f"## 风格关键词 Top 10")
    for kw, n in tags.most_common(10):
        report.append(f"- {kw}: {n} 次")
    report.append("")
    if tags:
        report.append(f"## 建议")
        top_tags = [t for t, _ in tags.most_common(5)]
        report.append(f"- 高频风格: {', '.join(top_tags)}")
        if "科幻" in tags and "深蓝" in tags:
            report.append("- 科幻+深蓝 是核心风格组合，可强化此方向")
    report.append("")
    report_text = "\n".join(report)
    print(report_text)

    REPORTS.mkdir(parents=True, exist_ok=True)
    fname = f"report_{now.strftime('%Y%m%d')}.md"
    rp = REPORTS / fname
    rp.write_text(report_text, encoding="utf-8")
    print(f"\nReport saved: {rp}")

def main():
    parser = argparse.ArgumentParser(description="zizhitupian-studio tracker")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("stats", help="Quick stats overview")
    sub.add_parser("report", help="Generate weekly learning report")
    sub.add_parser("init", help="Initialize data directory")
    args = parser.parse_args()
    if args.cmd == "init":
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        REPORTS.mkdir(parents=True, exist_ok=True)
        print(f"Data dir: {DATA_DIR}")
    elif args.cmd == "stats":
        cmd_stats()
    elif args.cmd == "report":
        cmd_report()

if __name__ == "__main__":
    main()
