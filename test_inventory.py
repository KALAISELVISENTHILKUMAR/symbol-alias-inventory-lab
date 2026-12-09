import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent


class InventoryTest(unittest.TestCase):
    def invoke(self, *args):
        return subprocess.run([sys.executable, "inventory.py", *map(str, args)],
                              cwd=ROOT, capture_output=True, text=True)

    def modified(self, edit, *args):
        data = json.loads((ROOT / "reports.json").read_text())
        edit(data)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "temporary.json"
            path.write_text(json.dumps(data))
            return self.invoke(path, *args)

    def test_demo(self):
        out = self.invoke("reports.json")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout, (ROOT / "expected.json").read_text())
        rows = {item["offset"]: item for item in json.loads(out.stdout)["locations"]}
        self.assertEqual(rows["0x10"]["status"], "correlated")
        self.assertEqual([c["kind"] for c in rows["0x10"]["changes"]],
                         ["name-observation-change", "abi-assertion-change"])
        self.assertEqual(rows["0x20"]["status"], "ambiguous")
        self.assertEqual(rows["0x20"]["changes"], [])
        self.assertEqual(rows["0x30"]["status"], "unpaired")

    def test_strict_blocks_uncertainty(self):
        self.assertEqual(self.invoke("reports.json", "--strict").returncode, 1)

    def test_overlapping_layout_rejected(self):
        run = self.modified(lambda d: d["baseline"]["layout"].update(
            extra={"origin":"0x401020","length":"0x10"}))
        self.assertEqual(run.returncode, 2)
        self.assertIn("overlapping", run.stderr)

    def test_duplicate_tool_rejected(self):
        run = self.modified(lambda d: d["candidate"]["reports"].append(d["candidate"]["reports"][0]))
        self.assertEqual(run.returncode, 2)
        self.assertIn("duplicate tool", run.stderr)

    def test_order_does_not_change_canonical_demo(self):
        def reverse_reports(data):
            for side in ("baseline", "candidate"):
                data[side]["reports"].reverse()
                for report in data[side]["reports"]:
                    report["symbols"].reverse()
        self.assertEqual(self.modified(reverse_reports).stdout, (ROOT / "expected.json").read_text())

    def test_equal_offset_different_anchor_stays_ambiguous(self):
        def swap_anchor(data):
            for report in data["candidate"]["reports"]:
                report["symbols"][0]["anchor"] = "other_symbol"
        run = self.modified(swap_anchor)
        first = json.loads(run.stdout)["locations"][0]
        self.assertEqual(first["status"], "ambiguous")
        self.assertEqual(first["changes"], [])


if __name__ == "__main__":
    unittest.main()
