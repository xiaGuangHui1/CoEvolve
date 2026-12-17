"""Replay synthetic feedback. Optional mode calls SuperOPCHub's actual analyser."""

import argparse
import sys
from pathlib import Path
from unittest.mock import patch

# Requirements and labels are declared before replay. These are fictional fixtures.
CASES = [
    ("portrait.example", ["拍产品图", "帮我拍产品图"], "拍人像", True),
    ("music.example", ["编曲", "编曲"], "编曲", False),
    ("mobile.example", ["鸿蒙开发", "找鸿蒙开发"], "鸿蒙开发", False),
    ("studio.example", ["拍产品图", "拍人像"], "做视频剪辑", True),
    ("web.example", ["做小程序"], "做网站", True),
    (
        "repeat.example",
        ["写文案", "写文案"],
        "写文案",
        True,
    ),  # 同一人重复提交，站主能胜任
    ("writer.example", ["写书评", "推荐写书评"], "写书评", False),
]


def normalize(query):
    for prefix in ("帮我", "推荐", "找"):
        query = query.removeprefix(prefix)
    return query.strip()


def baseline(host, queries, module):
    if module is None:
        return len(set(queries)) < 2
    events = [{"host": host, "query": q, "ok": False} for q in queries]
    with patch.object(module, "iter_events", side_effect=lambda: iter(events)):
        return host not in module.analyse()["block_hosts"]


def replay(module=None):
    rows = []
    for host, queries, new, expected in CASES:
        original = baseline(host, queries, module)
        intents = [normalize(q) for q in queries]
        # Filter only after two negative reports about the same intent.
        scoped = intents.count(normalize(new)) < 2
        rows.append((host, new, original, scoped, expected))
    return rows


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--api", type=Path, help="可信的 SuperOPCHub 仓库的 api 目录")
    cli.add_argument("--live", action="store_true", help="现场提交个人判断和共同决定")
    args = cli.parse_args()
    module = None
    if args.api:
        sys.path.insert(0, str(args.api.resolve()))
        from services.evolve import evolve as module
    print(
        "虚构样例 · 旧规则来源", "SuperOPCHub analyse()" if module else "内置简化复现"
    )
    question = (
        "人像摄影师两次被搜产品图的人否定。下次有人找人像摄影，是否应该保留这个站？"
    )
    print(question)
    if args.live:
        from engine import predict

        ai = predict(question, "判断旧反馈能否证明这个站不适合新任务。应保留则答是。")
        human = input("你的独立判断和理由 > ").strip()
        if not human:
            raise SystemExit("请填写现场判断")
        print("AI 独立判断", ai["vote"], ai["reason"])
    print("旧规则跨查询统计站点差评。候选方案只在同类需求下过滤。")
    if args.live:
        joint = input("讨论后选择要试的方案及理由 > ").strip()
        if not joint:
            raise SystemExit("请填写讨论后的决定")
    rows = replay(module)
    print("站点 / 新任务 / 旧规则 / 按需求过滤 / 预设期望")
    for host, new, old, scoped, expected in rows:
        print(host, new, *["保留" if v else "过滤" for v in (old, scoped, expected)])
    summary = []
    for name, index in [("旧规则", 2), ("按需求过滤", 3)]:
        misses = sum(row[-1] and not row[index] for row in rows)
        noise = sum(not row[-1] and row[index] for row in rows)
        summary.append(f"{name}误删 {misses}，误留 {noise}")
    print("；".join(summary))
    print("反例：repeat.example 是同一人重复点击。下一轮怎样验证反馈彼此独立？")
    if args.live:
        from evolve import connect, now

        transfer = input("换一个领域举例说明，什么证据值得推广为全局规则？ > ").strip()
        body = "\n".join(
            [
                "虚构站点回放",
                "个人判断 " + human,
                "AI 判断 " + ai["vote"] + ai["reason"],
                "共同决定 " + joint,
                *summary,
                "迁移练习 " + transfer,
            ]
        )
        with connect() as db:
            db.execute("INSERT INTO notes(stamp,body) VALUES(?,?)", (now(), body))
        print("本轮讨论已加入本地复盘材料。")


if __name__ == "__main__":
    main()
