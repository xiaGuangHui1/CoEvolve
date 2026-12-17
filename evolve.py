"""Decision journal with sealed forecasts, evidence and human-approved lessons."""

import argparse
import os
import sqlite3
import tempfile
from datetime import datetime
from pathlib import Path

from engine import predict

os.umask(0o077)
ROOT = Path(os.environ.get("COEVOLVE_HOME", "~/.coevolve")).expanduser().resolve()
if ROOT.is_relative_to(Path(__file__).resolve().parent):
    raise SystemExit("请将 COEVOLVE_HOME 放在源码目录之外")
ROOT.mkdir(exist_ok=True, parents=True)


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    ) as tmp:
        tmp.write(text)
    os.replace(tmp.name, path)
    if path.read_text(encoding="utf-8") != text:
        raise OSError("回读失败 " + str(path))


def connect():
    db = sqlite3.connect(ROOT / "决策.sqlite", timeout=10)
    db.row_factory = sqlite3.Row
    db.executescript("""
    CREATE TABLE IF NOT EXISTS trials(
      id INTEGER PRIMARY KEY, question TEXT, criterion TEXT, created TEXT,
      ai TEXT, ai_reason TEXT, human TEXT, human_reason TEXT, revealed TEXT,
      joint TEXT, plan TEXT, decided TEXT, actual TEXT, evidence TEXT, resolved TEXT,
      lesson TEXT, scope TEXT, counter TEXT, approved TEXT, retired TEXT, why TEXT,
      UNIQUE(question,criterion));
    CREATE TABLE IF NOT EXISTS reviews(
      day TEXT PRIMARY KEY, report TEXT, last_reply INTEGER, stamp TEXT);
    """)
    db.execute(
        "CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, stamp TEXT, body TEXT)"
    )
    return db


def score(rows):
    done = [row for row in rows if row["actual"] in ("是", "否")]
    lines = [
        f"已核验 {len(done)} 项。三个判断使用同一批题，按联合决定落实后的结果计分。"
    ]
    for field, name in [("human", "人"), ("ai", "AI"), ("joint", "共同决定")]:
        hits = sum(row[field] == row["actual"] for row in done)
        lines.append(
            f"- {name}命中 {hits}/{len(done)}" if done else f"- {name}暂无可评分样本"
        )
    return "\n".join(lines)


def summary(row):
    if row["retired"]:
        return "已撤回"
    if row["approved"]:
        return "已采纳"
    if row["actual"]:
        return "已核验"
    if row["joint"]:
        return "待证据"
    if row["human"]:
        return "待共同决定"
    return "待你独立判断"


def render(db):
    rows = db.execute("SELECT * FROM trials ORDER BY id DESC").fetchall()
    parts = ["# 人机共同进化", "## 判断记录", score(rows)]
    for row in rows:
        parts.extend(
            [
                f"## {row['id']} · {summary(row)} · {row['question']}",
                f"通过标准（{row['created']}）  {row['criterion']}",
            ]
        )
        if not row["human"]:
            parts.append("AI 判断已封存。提交你的判断和理由后揭晓。")
            continue
        parts.extend(
            [
                f"你的判断 · {row['human']}　{row['human_reason']}",
                f"AI 判断 · {row['ai']}　{row['ai_reason']}",
            ]
        )
        if row["joint"]:
            parts.append(f"共同决定 · {row['joint']}　{row['plan']}")
        if row["actual"]:
            parts.append(f"实际结果 · {row['actual']}　{row['evidence']}")
        if row["approved"]:
            parts.append(
                f"采纳 · {row['lesson']}　适用范围 · {row['scope']}　反证条件 · {row['counter']}"
            )
        if row["retired"]:
            parts.append("撤回原因 · " + row["why"])
    parts.append("## 复盘记录")
    for day, report in db.execute("SELECT day,report FROM reviews ORDER BY day DESC"):
        path = ROOT / "夜间复盘" / (day + ".md")
        if not path.exists():
            write(path, report)
        parts.append(f"[{day}](夜间复盘/{day}.md)")
    write(ROOT / "进化记录.md", "\n\n".join(parts) + "\n")
    for field, title in [
        ("human", "我的判断"),
        ("ai", "AI的判断"),
        ("lesson", "共同知识"),
    ]:
        lines = ["# " + title]
        for r in rows:
            if field == "lesson":
                if not r["approved"] or r["retired"]:
                    continue
                lines.extend(
                    [
                        f"## {r['id']} · {r['lesson']}",
                        "适用范围 · " + r["scope"],
                        "反证条件 · " + r["counter"],
                        "依据 · " + r["evidence"],
                    ]
                )
            elif r["human"]:
                lines.extend(
                    [
                        f"## {r['id']} · {r['question']}",
                        r[field] + " · " + r[field + "_reason"],
                        "结果 · " + (r["actual"] or "待验证"),
                    ]
                )
        write(ROOT / (title + ".md"), "\n\n".join(lines) + "\n")


STEPS = {
    "vote": ("human IS NULL", ("human", "human_reason", "revealed")),
    "decide": ("human IS NOT NULL AND joint IS NULL", ("joint", "plan", "decided")),
    "result": (
        "joint IS NOT NULL AND actual IS NULL",
        ("actual", "evidence", "resolved"),
    ),
    "accept": (
        "actual IS NOT NULL AND approved IS NULL",
        ("lesson", "scope", "counter", "approved"),
    ),
    "retire": ("approved IS NOT NULL AND retired IS NULL", ("why", "retired")),
}


def main():
    cli = argparse.ArgumentParser()
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("status")
    record = commands.add_parser("record")
    record.add_argument("text", nargs="?", help="省略时从标准输入读取")
    commands.add_parser("export")
    new = commands.add_parser("new")
    new.add_argument("question")
    new.add_argument("criterion")
    for name, (_, fields) in STEPS.items():
        command = commands.add_parser(name)
        command.add_argument("id", type=int)
        for field in fields[:-1]:
            command.add_argument(
                field,
                choices=["是", "否"] if field in ("human", "joint", "actual") else None,
            )
    args = cli.parse_args()
    if any(isinstance(v, str) and not v.strip() for v in vars(args).values()):
        cli.error("请填写非空内容")
    db = connect()
    if args.command == "record":
        import sys

        body = (args.text or sys.stdin.read()).strip()
        if not body:
            cli.error("记录为空")
        with db:
            db.execute("INSERT INTO notes(stamp,body) VALUES(?,?)", (now(), body))
        print("已保存协作记录")
        return
    if args.command == "export":
        import json

        with db:
            db.execute("BEGIN")
            data = {
                name: [dict(r) for r in db.execute("SELECT * FROM " + name)]
                for name in ("notes", "trials", "reviews")
            }
        for row in data["trials"]:
            if not row["human"]:
                row["ai"] = row["ai_reason"] = None
        write(ROOT / "export.json", json.dumps(data, ensure_ascii=False, indent=2))
        print(ROOT / "export.json")
        return
    if args.command == "new":
        existing = db.execute(
            "SELECT id FROM trials WHERE question=? AND criterion=?",
            (args.question, args.criterion),
        ).fetchone()
        if existing:
            print("已有记录", existing[0])
            return
        forecast = predict(args.question, args.criterion)
    with db:
        db.execute("BEGIN IMMEDIATE")
        if args.command == "new":
            db.execute(
                "INSERT OR IGNORE INTO trials(question,criterion,created,ai,ai_reason) VALUES(?,?,?,?,?)",
                (
                    args.question,
                    args.criterion,
                    now(),
                    forecast["vote"],
                    forecast["reason"],
                ),
            )
        elif args.command in STEPS:
            guard, fields = STEPS[args.command]
            setters = ",".join(field + "=?" for field in fields)
            values = [getattr(args, field) for field in fields[:-1]] + [now(), args.id]
            changed = db.execute(
                f"UPDATE trials SET {setters} WHERE id=? AND {guard}", values
            )
            if not changed.rowcount:
                cli.error("编号或步骤不符，已有记录保留。请看 status")
        render(db)
    print((ROOT / "进化记录.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
