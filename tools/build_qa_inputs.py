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
    parser.add_argument("--limit", type=int, default=0,
                        help="随机采样上限，0 为全量")
    args = parser.parse_args()

    inputs, seen = [], set()

    def add(text):
        text = (text or "").strip()
        if len(text.rstrip("？。！")) > args.max_chars:
            return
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
        from tools.input_vocab import ADJS, OBJECTS, PLACES, SUBJ, VERB_GROUPS
        ALL_OBJS = [o for items in OBJECTS.values() for o in items]
        TIMES = ["", "今天", "昨天", "明天"]
        for verb, groups in VERB_GROUPS.items():
            for obj in ALL_OBJS:
                for subj in SUBJ:
                    for t in TIMES:
                        add(f"{t}{subj}{verb}{obj}吗？")
                        add(f"{t}{subj}不{verb}{obj}吗？")
                    add(f"{subj}想{verb}{obj}吗？")
                    add(f"{subj}会{verb}{obj}吗？")
                    add(f"{subj}喜欢{verb}{obj}吗？")
                    add(f"{subj}没有{verb}{obj}吗？")
                    add(f"{subj}{verb}了{obj}吗？")
                    add(f"{subj}把{obj}{verb}了吗？")
        for obj in ALL_OBJS:
            for place in PLACES:
                add(f"{obj}在{place}吗？")
                for subj in SUBJ:
                    add(f"{subj}在{place}看{obj}吗？")
        for place in PLACES:
            for subj in SUBJ:
                add(f"{subj}在{place}吗？")
        for subj in SUBJ:
            for adj in ADJS:
                add(f"{subj}很{adj}吗？")
        for obj in ALL_OBJS:
            for adj in ADJS:
                add(f"{obj}是{adj}的吗？")
                add(f"{obj}是{adj}的。")
                for subj in SUBJ:
                    add(f"{subj}的{obj}很{adj}吗？")
                    add(f"{subj}觉得{obj}很{adj}吗？")
                    add(f"{subj}很{adj}。")
        # 玩家陈述/祈使：让输入覆盖“我/我要/给我”这类说法
        for verb, groups in VERB_GROUPS.items():
            for obj in ALL_OBJS:
                add(f"我{verb}{obj}。")
                for place in PLACES:
                    add(f"我在{place}{verb}{obj}。")
                    for subj in SUBJ:
                        add(f"{subj}在{place}{verb}{obj}。")
        for obj in ALL_OBJS:
            add(f"给我{obj}。")
            add(f"我要{obj}。")
            add(f"{obj}在哪？")
            add(f"{obj}是什么？")
        for subj in SUBJ:
            add(f"{subj}在做什么？")
            add(f"{subj}是谁？")

    if args.limit and len(inputs) > args.limit:
        import random
        inputs = random.Random(13).sample(inputs, args.limit)

    with open(OUT, "w", encoding="utf-8") as fh:
        for text in inputs:
            fh.write(json.dumps({"input": text}, ensure_ascii=False) + "\n")
    print("输入句", len(inputs), "条 ->", OUT)


if __name__ == "__main__":
    main()
