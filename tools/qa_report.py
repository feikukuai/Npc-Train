"""汇总 NPC QA 生成结果：成功率、长度分布、重复、导出 CSV 和抽检样例。

用法：
  python tools/qa_report.py --profile npc_profile.json [--csv out.csv]
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", default="npc_profile.json")
    parser.add_argument("--csv", default="")
    parser.add_argument("--sample", type=int, default=30)
    args = parser.parse_args()

    with open(os.path.join(HERE, args.profile), encoding="utf-8") as fh:
        profile = json.load(fh)
    src = os.path.join(HERE, profile["io"]["output"])
    if not os.path.exists(src):
        print("还没有输出文件：", src)
        return

    rows, seen = [], set()
    for line in open(src, encoding="utf-8"):
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        rows.append(row)
        if row.get("ok"):
            seen.add(row["input"])

    ok = [r for r in rows if r.get("ok")]
    fail = [r for r in rows if not r.get("ok")]
    lengths = [len(r["answer"].rstrip("。？！")) for r in ok]
    dup = collections.Counter(r["answer"] for r in ok)
    print(json.dumps({
        "rows": len(rows),
        "unique_inputs": len(seen),
        "ok": len(ok),
        "fail": len(fail),
        "success_rate": round(len(ok) / max(1, len(rows)), 3),
        "avg_answer_chars": round(sum(lengths) / max(1, len(lengths)), 2),
        "max_answer_chars": max(lengths) if lengths else 0,
        "distinct_answers": len(dup),
        "top_answer": dup.most_common(5),
    }, ensure_ascii=False), flush=True)

    if args.csv:
        with open(os.path.join(HERE, args.csv), "w", encoding="utf-8-sig",
                  newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(["玩家输入", "阿禾回答", "ok", "error"])
            for row in rows:
                writer.writerow([row["input"], row.get("answer", ""),
                                 row.get("ok"), row.get("error", "")])
        print("CSV ->", args.csv)

    print("抽检样例：")
    step = max(1, len(ok) // max(1, args.sample))
    for i in range(0, len(ok), step)[:args.sample]:
        row = ok[i]
        print(f"  {row['input']}  ->  {row['answer']}")


if __name__ == "__main__":
    main()
