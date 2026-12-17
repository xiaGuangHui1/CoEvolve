"""Import only numeric SuperOPCHub observations into the local review queue."""

import json
import subprocess
from datetime import date

URL = "https://superopchub.com/api/evolution/report"


def observation(data):
    report = data.get("report")
    if not report:
        return None
    day = date.fromisoformat(report["day"])
    fields = {k: report[k] for k in ("searches", "empty", "errors", "votes", "topics")}
    fields.update(
        {
            k: report["replay"][k]
            for k in ("holdout", "baseline", "candidate", "regressions")
        }
    )
    fields.update(
        {k: report["reasons"].get(k, 0) for k in ("ranking", "match", "extract", "tag")}
    )
    if any(type(v) is not int or v < 0 for v in fields.values()):
        raise ValueError("无效的实验计数")
    return (
        f"SuperOPCHub {day} 近30天滚动统计 {URL} "
        + json.dumps(fields, sort_keys=True)
        + "。baseline 和 candidate 为留出反馈中符合前三位判断的条数。请指出一个替代解释和下一次可证伪的实验。"
    )


def fetch():
    raw = subprocess.check_output(
        ["curl", "-fsS", "--max-time", "12", "--max-filesize", "65536", URL]
    )
    return observation(json.loads(raw))


def collect(db):
    from evolve import now

    body = fetch()
    if not body:
        return False
    with db:
        cursor = db.execute(
            "INSERT INTO notes(stamp,body) SELECT ?,? WHERE NOT EXISTS (SELECT 1 FROM notes WHERE body=?)",
            (now(), body, body),
        )
        return cursor.rowcount == 1


if __name__ == "__main__":
    from evolve import connect

    print("已导入本地复盘队列" if collect(connect()) else "无新报告")
