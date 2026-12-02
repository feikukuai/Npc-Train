"""可复用的 NPC 单轮 QA 表生成管线（类似 NovelPipeline 的断点/限速/STOP）。

用法：
  python tools/npc_qa_pipeline.py --profile npc_profile.json
  python tools/npc_qa_pipeline.py --profile npc_profile.json --limit 200 --dry-run

换 NPC 只需改 npc_profile.json 里的 persona / max_chars，输入表可复用。
输出每行：{"input", "answer", "ok", "error", "model", "ts"}
已完成的行会在下次运行时自动跳过（断点续跑）。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PROMPT = """你在扮演 NPC「{name}」。
设定：{persona}
要求：{forbid}
下面有 {n} 条玩家会说的话。请为每条写一句回答：
- 每条不超过 {max_chars} 个字；
- 口语、自然，像这个 NPC 本人说的；
- 不能答非所问，不能编造设定外的事实。
严格输出 JSON，键是玩家原话，值是回答，不要解释、不要 markdown：
{{"玩家原话1": "回答1", "玩家原话2": "回答2"}}

玩家原话：
{rows}
"""


def load_profile(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def load_inputs(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            text = row.get("input") or row.get("text") or ""
            if text:
                rows.append(text)
    return rows


def done_inputs(path):
    done = set()
    if not os.path.exists(path):
        return done
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if row.get("ok"):
                done.add(row.get("input", ""))
    return done


def call(cfg, prompt):
    key = os.environ.get(cfg["key_env"])
    if not key:
        raise RuntimeError(f"环境变量 {cfg['key_env']} 未设置")
    url = cfg["base_url"].rstrip("/") + "/chat/completions"
    payload = json.dumps({
        "model": cfg["model"],
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": cfg.get("max_tokens", 2048),
        "temperature": cfg.get("temperature", 0.7),
    }).encode()
    req = urllib.request.Request(url, data=payload, headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {key}",
    })
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=cfg.get("timeout", 120)) as r:
                data = json.loads(r.read().decode())
            return data["choices"][0]["message"]["content"] or ""
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                print("  429，等待 60s", flush=True)
                time.sleep(60)
                continue
            print(f"  HTTP {exc.code}", flush=True)
        except Exception as exc:
            print(f"  ERR {type(exc).__name__}: {exc}", flush=True)
        time.sleep(5)
    return ""


def norm_key(text):
    """模型常把键去标点/改语气词，做个宽松匹配。"""
    text = re.sub(r"[\s。？！…，,.!?、]", "", text or "")
    for word in ("呀", "啊", "哦", "呢", "嘛", "啦", "吧"):
        text = text.replace(word, "")
    return text


def parse_json(text):
    text = re.sub(r"```(?:json)?", "", text or "").strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return {}
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return {}


def clean(answer, max_chars):
    answer = (answer or "").strip()
    answer = re.sub(r"^(回答|答)[:：]\s*", "", answer)
    body = answer.rstrip("。？！…,.!? ")
    if not body or len(body) > max_chars:
        return ""
    return answer


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", default="npc_profile.json")
    parser.add_argument("--limit", type=int, default=0, help="只跑前 N 条，0 为全量")
    parser.add_argument("--dry-run", action="store_true", help="只打印 prompt，不请求")
    args = parser.parse_args()

    profile = load_profile(args.profile)
    npc, api, io = profile["npc"], profile["api"], profile["io"]
    inputs = load_inputs(os.path.join(HERE, io["inputs"]))
    out_path = os.path.join(HERE, io["output"])
    done = done_inputs(out_path)
    todo = [x for x in inputs if x not in done]
    if args.limit:
        todo = todo[:args.limit]
    total = len(todo)
    print(f"NPC={npc['name']} 输入 {len(inputs)} 条，已完成 {len(done)}，"
          f"本次 {total} 条，批量 {io['batch']}，RPM {api['rpm']}", flush=True)
    if not total:
        return

    stop_path = os.path.join(HERE, io.get("stop_flag", "STOP.flag"))
    interval = 60.0 / max(1, api["rpm"])
    started = time.time()
    ok_total = 0
    fail_total = 0

    with open(out_path, "a", encoding="utf-8") as fh:
        for start in range(0, total, io["batch"]):
            if os.path.exists(stop_path):
                print("检测到 STOP.flag，安全退出", flush=True)
                break
            chunk = todo[start:start + io["batch"]]
            rows = "\n".join(f"- {text}" for text in chunk)
            prompt = PROMPT.format(name=npc["name"], persona=npc["persona"],
                                   forbid=npc.get("forbid", ""), n=len(chunk),
                                   max_chars=npc["max_chars"], rows=rows)
            if args.dry_run:
                print(prompt[:600])
                return
            t0 = time.time()
            raw = call(api, prompt)
            got = parse_json(raw)
            loose = {norm_key(k): v for k, v in got.items()}
            ordered = list(got.values())
            for pos, text in enumerate(chunk):
                answer = got.get(text) or loose.get(norm_key(text)) or ""
                if not answer and len(ordered) == len(chunk):
                    answer = ordered[pos]
                answer = clean(answer, npc["max_chars"])
                row = {"input": text, "answer": answer,
                       "ok": bool(answer), "error": "" if answer else "invalid",
                       "model": api["model"], "ts": int(time.time())}
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                if answer:
                    ok_total += 1
                else:
                    fail_total += 1
            fh.flush()
            elapsed = time.time() - started
            rate = (start + len(chunk)) / max(1e-6, elapsed) * 60
            left = total - start - len(chunk)
            eta = left / max(1e-6, rate)
            print(f"  {start + len(chunk)}/{total} ok={ok_total} "
                  f"fail={fail_total} {rate:.1f}/min ETA {eta / 60:.1f}min "
                  f"({time.time() - t0:.1f}s)", flush=True)
            time.sleep(interval)

    print(f"完成：成功 {ok_total}，失败 {fail_total}，输出 {out_path}", flush=True)


if __name__ == "__main__":
    main()
