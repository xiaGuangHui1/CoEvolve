"""Review new replies once, and keep unverified hypotheses out of shared knowledge."""

import argparse

from engine import infer
from evolve import ROOT, connect, now, render, score, write

FIELDS = [
    "观察者",
    "评审者",
    "怀疑者",
    "研究者",
    "教练",
    "执行者",
    "实验者",
    "组织设计者",
]
PROMPT = """执行人机共同进化复盘。观察者只列本批回答的可查事实并注明材料编号。
评审者比较预期和实际，指出证据空缺，勿推断用户已经做过什么。
怀疑者给一个最重要的替代解释和反证方法。
研究者说明已提供的资料能给出什么启发，没材料则给研究问题。严禁编造来源。
教练给人一道可以独立练习的问题。执行者给 AI 一条可检验的行为改进。
实验者提出一次有对照和通过标准的小实验。组织设计者建议一处分工调整及撤回条件。
区分提案与已经验证的事实。不要转述个人资料、账号、凭证或私密原文。"""


def review(db, preview):
    started = now()
    day = started[:10]
    if (
        not preview
        and db.execute("SELECT 1 FROM reviews WHERE day=?", (day,)).fetchone()
    ):
        with db:
            db.execute("BEGIN IMMEDIATE")
            render(db)
        print("本日复盘已完成")
        return
    last, previous = db.execute(
        "SELECT COALESCE(MAX(last_reply),0),COALESCE(MAX(stamp),'') FROM reviews"
    ).fetchone()
    replies = [
        dict(r)
        for r in db.execute(
            "SELECT * FROM notes WHERE id>? ORDER BY id LIMIT 20", (last,)
        )
    ]
    trials = db.execute("SELECT * FROM trials ORDER BY id DESC").fetchall()
    changed = any(
        (r[k] or "") > previous
        for r in trials
        for k in ("revealed", "decided", "resolved", "approved", "retired")
    )
    if not (replies or changed):
        print("没有新增材料")
        return
    if replies:
        last = replies[-1]["id"]
    decisions = [dict(r) for r in trials if r["human"]][:12]
    knowledge = [dict(r) for r in trials if r["approved"] and not r["retired"]][:20]
    material = {"归档": replies, "已揭晓记录": decisions, "已确认经验": knowledge}
    result = infer(PROMPT, material, FIELDS)
    parts = ["# 人机共同进化复盘 · " + day, score(trials)]
    groups = [
        ("做了什么", ["观察者"]),
        ("结果与预期", ["评审者"]),
        ("差在哪", ["怀疑者", "研究者"]),
        ("下次改什么", ["教练", "执行者", "实验者", "组织设计者"]),
    ]
    for heading, roles in groups:
        parts.append("## " + heading)
        parts.extend(role + " · " + result[role] for role in roles)
    parts.append("### 核对材料")
    parts.extend(f"- 材料 {r['id']}　{r['stamp']}" for r in replies)
    report = "\n\n".join(parts) + "\n"
    if preview:
        write(ROOT / "首次试跑.md", report)
        print("试跑完成，夜间仍会处理首批材料")
        return
    with db:
        db.execute(
            "INSERT OR IGNORE INTO reviews VALUES(?,?,?,?)",
            (day, report, last, started),
        )
    with db:
        db.execute("BEGIN IMMEDIATE")
        render(db)
    print("已核对并生成", day, len(replies))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    review(connect(), parser.parse_args().preview)
