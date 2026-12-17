"""Regression checks using temporary storage and a synthetic model."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import demo


class Workflow(unittest.TestCase):
    def test_replay(self):
        rows = demo.replay()
        self.assertEqual(sum(row[2] != row[4] for row in rows), 3)
        self.assertEqual(
            [row[0] for row in rows if row[3] != row[4]], ["repeat.example"]
        )

    def test_journal(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            adapter = root / "stub.py"
            adapter.write_text(
                "import json,sys\n"
                "fields=json.load(sys.stdin)['schema']['required']\n"
                "print(json.dumps({f:'否' if f=='vote' else 'sealed' for f in fields}))\n",
                encoding="utf-8",
            )
            env = dict(
                os.environ,
                COEVOLVE_HOME=temp,
                COEVOLVE_COMMAND=json.dumps([sys.executable, str(adapter)]),
            )

            def run(*args, file="evolve.py", success=True, data=None):
                result = subprocess.run(
                    [sys.executable, file, *args],
                    env=env,
                    input=data,
                    check=False,
                    capture_output=True,
                    encoding="utf-8",
                )
                self.assertEqual(result.returncode == 0, success, result.stderr)
                return result.stdout

            run("new", "测试", "事前标准")
            self.assertNotIn("sealed", run("status"))
            run("export")
            self.assertNotIn("sealed", (root / "export.json").read_text())
            run("result", "1", "是", "越序", success=False)
            self.assertIn("sealed", run("vote", "1", "是", "我的理由"))
            run("vote", "1", "否", "改写", success=False)
            run("decide", "1", "否", "执行对照")
            run("result", "1", "否", "合成记录")
            run("accept", "1", "仅作测试", "示例", "相反结果")
            self.assertIn("仅作测试", (root / "共同知识.md").read_text())
            run("retire", "1", "新证据")
            self.assertNotIn("仅作测试", (root / "共同知识.md").read_text())
            run("record", "现场记录")
            run(file="nightly.py")
            run(file="nightly.py")
            self.assertEqual(len(list((root / "夜间复盘").glob("*.md"))), 1)
            run("--live", file="demo.py", data="测试预测\n共同讨论\n迁移\n")
            run("export")
            self.assertEqual(
                len(json.loads((root / "export.json").read_text())["notes"]), 2
            )


if __name__ == "__main__":
    unittest.main()
