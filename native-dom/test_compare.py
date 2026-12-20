import csv
import json
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import compare


class NativeStudy(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "sample"
        self.names = {"flexbuffers/earth-" + n for n in ("typed", "fixed", "vector")}

    def test_inputs(self):
        items = list(compare.cases())
        self.assertEqual(
            Counter(fmt for fmt, _, _ in items),
            {"bson": 10, "cbor": 34, "json": 12, "msgpack": 19, "toml": 17, "yaml": 15},
        )
        self.assertEqual(len(items), len({(f, n) for f, n, _ in items}))
        self.assertTrue(all(data for _, _, data in items))
        tags = {
            wire[1]
            for fmt, name, wire in items
            if fmt == "cbor" and name.startswith("typed-") and name != "typed-tail"
        }
        self.assertEqual(tags, set(range(64, 88)) - {76, 83, 87})

    def test_missing_sample(self):
        samples = [
            {"run_name": k, "run_type": "iteration", "time_unit": "us", "cpu_time": 1}
            for k in compare.expected(self.names)[1]
        ]
        self.path.write_text(json.dumps({"benchmarks": samples}))
        compare.samples(self.path, self.names, 1)
        self.path.write_text(json.dumps({"benchmarks": samples[:-1]}))
        with self.assertRaises(ValueError):
            compare.samples(self.path, self.names, 1)

    def test_output_mismatch(self):
        def write(incorrect):
            with self.path.open("w") as stream:
                writer = csv.writer(stream)
                writer.writerow(
                    ["name", "bytes", "input", "output", "calls", "requested"]
                )
                for k in compare.expected(self.names)[0]:
                    writer.writerow(
                        [k, 100, 1, 2 if incorrect and "fixed" in k else 1, 0, 0]
                    )

        write(False)
        compare.validate(self.path, self.names)
        write(True)
        with self.assertRaisesRegex(ValueError, "decoded differently"):
            compare.validate(self.path, self.names)

    def test_regressions(self):
        args = SimpleNamespace(
            output=self.path.parent,
            max_slowdown=10,
            require_flex_win=False,
            require_zero_reuse=False,
        )
        name = "cbor/typed-tail/reuse"
        checks = {
            label: {name: {"calls": "0", "requested": "0"}}
            for label in ("before", "after")
        }
        times = {"before": [{name: 1.0}], "after": [{name: 1.0}]}
        compare.report(args, checks, times)
        checks["after"][name]["requested"] = "64"
        with self.assertRaisesRegex(SystemExit, "increased reuse allocations"):
            compare.report(args, checks, times)
        checks["before"][name]["requested"] = "64"
        args.require_zero_reuse = True
        with self.assertRaisesRegex(SystemExit, "allocated during reuse"):
            compare.report(args, checks, times)
        args.require_zero_reuse = False
        times["after"][0][name] = 1.2
        with self.assertRaisesRegex(SystemExit, "20.0%"):
            compare.report(args, checks, times)


if __name__ == "__main__":
    unittest.main()
