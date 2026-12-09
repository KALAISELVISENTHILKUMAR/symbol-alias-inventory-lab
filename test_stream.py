import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parent


class LiveTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.inbox=Path(temp.name)/"inbox"
        self.inbox.mkdir()

    def start(self):
        return subprocess.Popen([sys.executable, str(ROOT/"stream.py"), "--inbox", str(self.inbox)],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def request(self, process, data):
        process.stdin.write(json.dumps(data)+"\n")
        process.stdin.flush()
        return json.loads(process.stdout.readline())

    def finish(self, process):
        process.stdin.close()
        self.assertEqual(process.wait(timeout=5),0)

    def test_accepts_sequential_updates_before_eof(self):
        record=json.loads((ROOT/"reports.json").read_text())
        dest=self.inbox/"reports.json"
        dest.write_text(json.dumps(record))
        with self.start() as process:
            first=self.request(process,{"reports":"reports.json"})
            self.assertGreater(first["counts"]["ambiguous"],0)
            self.assertFalse(self.request(process,{"reports":"../reports.json"})["accepted"])
            record["candidate"]["reports"][1]["symbols"][1]["anchor"]="first_helper"
            dest.write_text(json.dumps(record))
            second=self.request(process,{"reports":"reports.json"})
            self.assertEqual(second["counts"]["ambiguous"],first["counts"]["ambiguous"]-1)
            self.assertNotEqual(first["report_bytes_sha256"],second["report_bytes_sha256"])
            self.finish(process)
