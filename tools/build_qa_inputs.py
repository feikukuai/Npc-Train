"""生成 NPC QA 管线的输入句表（合并多个来源并去重）。

默认合并已生成的标注表；--full 时把整张组合句表疑问化，做成几十万级输入。
输出 io.inputs 指向的 JSONL：每行 {"input": "..."}。
"""
from __future__ import annotations

import argparse
import json
import os

from expertnet.zh.exhaustive import DEFAULT_OUT as EX
from expertnet.zh.factorized_train import load_rows

DEFAULT_SOURCES = [
    "expertnet/zh/qa_full.jsonl",
    "expertnet/zh/qa_pairs.jsonl",
    "expertnet/zh/intent_qa.jsonl",
]
OUT = "expertnet/zh/qa_inputs.jsonl"

Q = {
    "svo": "{s}{v}{o}吗？", "svo_neg": "{s}不{v}{o}吗？",
    "ba": "{s}把{o}{v}了吗？", "place_svo": "{s}在{p}{v}{o}吗？",
    "svc": "{s}{adv}{a}吗？", "o_is_a": "{o}是{a}的吗？",
    "s_de_o_a": "{s}的{o}很{a}吗？", "s_think_o_a": "{s}觉得{o}很{a}吗？",
    "place_has_o": "{p}有{o}吗？", "want_svo": "{s}想{v}{o}吗？",
    "can_svo": "{s}会{v}{o}吗？", "like_svo": "{s}喜欢{v}{o}吗？",
    "no_svo": "{s}没有{v}{o}吗？", "le_svo": "{s}{v}了{o}吗？",
    "s_place": "{s}在{p}吗？", "o_place": "{o}在{p}吗？",
}
FLIP = {"我": "你", "你": "我"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true",
                        help="把整张组合句表疑问化，生成几十万级输入")
    parser.add_argument("--max-chars", type=int, default=12)
    args = parser.parse_args()

    inputs, seen = [], set()

    def add(text):
        text = (text or "").strip()
        if text and text not in seen:
            seen.add(text)
            inputs.append(text)

    for path in DEFAULT_SOURCES:
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                try:
                    add(json.loads(line).get("input", ""))
                except json.JSONDecodeError:
                    continue

    if args.full:
        _, fixed = load_rows(EX, 1, 31)
        for row in fixed:
            if row["pattern"] == "fixed":
                continue
            template = Q.get(row["pattern"])
            if not template:
                continue
            values = {
                "s": FLIP.get(row.get("subj", ""), row.get("subj", "")),
                "v": row.get("verb", ""), "o": row.get("obj", ""),
                "a": row.get("adj", ""), "p": row.get("place", ""),
                "adv": row.get("adv", ""),
            }
            try:
                text = template.format(**values)
            except KeyError:
                continue
            if len(text.rstrip("？")) <= args.max_chars:
                add(text)

    with open(OUT, "w", encoding="utf-8") as fh:
        for text in inputs:
            fh.write(json.dumps({"input": text}, ensure_ascii=False) + "\n")
    print("输入句", len(inputs), "条 ->", OUT)


if __name__ == "__main__":
    main()
