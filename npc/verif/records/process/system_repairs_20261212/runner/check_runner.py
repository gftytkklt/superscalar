"""Independent oracles for the suite runner. Run with python3 -B."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest

VERIF = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(VERIF))
import riscv_tests_run as runner

HOST = "127: HIT GOOD TRAP at pc = 0x30000040\n"
REF = "[test] nemu: HIT GOOD TRAP at pc = 0x0000000030000040\n"
ON = "difftest: ON\ninit difftest at port 0\n" + REF + HOST
OFF = "difftest: OFF\n" + HOST
PERF = """PERF-CHECK OK pipeline: decode=508
PERF-CHECK OK cat_sum==decode==508
PERF-CHECK OK fetch: deliver=534
PERF[ebreak]: cycles=67291 retire=508
PERF[final]: cycles=67292 retire=508
ICACHE_STAT: hit=480
bye ysyx!
"""


class RunnerTests(unittest.TestCase):
    def test_good(self):
        for t, diff, log in (("npc", True, ON), ("npc", False, OFF), ("nemu", False, REF)):
            self.assertEqual(runner.classify(t, diff, 0, log)[0], "PASS")

    def test_reject_conflicts(self):
        for bad, rc in [(ON + HOST, 0), (ON + REF, 0), (ON + "DIFF ABORT", 0),
                        (ON + "HIT BAD TRAP", 0), (ON, 1), (ON, 124),
                        (ON + "reach SIM_END", 0), (ON + "finish requested by RTL", 0),
                        (ON.replace("port 0", "port 9"), 0), (ON.replace(HOST, ""), 0),
                        (ON.replace("0000000030000040", "0000000030000020"), 0),
                        (OFF, 0), ("", 0), (ON.replace(REF, ""), 0)]:
            with self.subTest(bad=bad, rc=rc):
                self.assertNotEqual(runner.classify("npc", True, rc, bad)[0], "PASS")

    def test_units_and_corruption(self):
        self.assertEqual(runner.measurement(PERF), ("67291", "OK"))
        for bad in ("ICACHE_STAT: hit=480", PERF + PERF, PERF[:-10],
                    PERF.replace("final", "snap"), PERF.replace("ebreak", "snap"),
                    PERF.replace("OK fetch", "FAIL fetch"),
                    PERF.replace("67292", "12"), PERF.replace("67292", "67291"),
                    PERF.replace("67292 retire=508", "67292 retire=0"), PERF.replace("OK fetch", "OK pipeline")):
            self.assertEqual(runner.measurement(bad)[1], "INVALID")

    def test_incomplete_suite(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            skip = base / "skip"
            skip.write_text("")
            src = base / "isa"
            for ext in runner.SUITE:
                (src / ext).mkdir(parents=True)
            with self.assertRaises(ValueError):
                runner.check_sources(base, skip)
            for ext, names in runner.SUITE.items():
                for name in names.split():
                    (src / ext / (name + ".S")).write_text("x")
            self.assertEqual(len(runner.check_sources(base, skip)[0]), 67)
            for line in ["rv64ui-p-ma_data", "rv64um-p-div reason",
                         "rv64ui-p-ma_data a\nrv64ui-p-ma_data b", "unknown a"]:
                skip.write_text(line)
                with self.assertRaises(ValueError):
                    runner.check_sources(base, skip)
            skip.write_text("")
            (src / "rv64um/div.S").unlink()
            with self.assertRaises(ValueError):
                runner.check_sources(base, skip)

    def test_cli_failure_propagates(self):
        # Run the entire command through the real compiler and a fake NEMU
        # emitting a GOOD followed by an abort. A stale report cannot be reused.
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake = base / "fake"
            fake.write_text("#!/bin/sh\necho 'nemu: HIT GOOD TRAP at pc = 0x80000004'\necho ABORT\n")
            fake.chmod(0o700)
            env = dict(os.environ, CCACHE_DISABLE="1", TARGET="nemu", NEMU_BIN=str(fake),
                       OUT=str(base / "report"), LOGDIR=str(base / "logs"))
            for name in ["RT_DIR", "SKIP_FILE", "CC", "OBJCOPY", "DIFF"]:
                env.pop(name, None)
            def invoke():
                cmd = subprocess.run([VERIF / "riscv_tests_run.sh"], env=env, capture_output=True)
                self.assertNotEqual(cmd.returncode, 0)
                return cmd
            self.assertIn(b"PASS=0 FAIL=66 SKIP=1", invoke().stdout)
            self.assertIn(b"not empty", invoke().stderr)
            env["LOGDIR"] = str(base / "other")
            self.assertIn(b"overwrite", invoke().stderr)
            env["OUT"] = str(base / "missing" / "report")
            self.assertIn(b"No such file", invoke().stderr)

    def test_incomplete_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "env/p/riscv_test.h"
            f.parent.mkdir(parents=True)
            f.write_text("// B4 适配（R-2）\n#define RVTEST_CODE_BEGIN\n")
            cmd = subprocess.run([sys.executable, VERIF / "riscv_tests_patch_env.py", tmp],
                                 capture_output=True)
            self.assertNotEqual(cmd.returncode, 0)
            self.assertIn(b"incomplete", cmd.stderr)
            header = VERIF.parents[1] / "am-kernels/tests/riscv-tests/env/p/riscv_test.h"
            f.write_bytes(header.read_bytes())
            patch = [sys.executable, VERIF / "riscv_tests_patch_env.py", tmp]
            subprocess.run(patch, check=True)
            original = f.read_text()
            subprocess.run(patch, check=True)
            self.assertEqual(f.read_text(), original)
            self.assertIn("#undef CHECK_XLEN", original)
            f.write_text(original.replace("addi a0, TESTNUM, 0", "li a0, 0"))
            self.assertNotEqual(subprocess.run(patch, capture_output=True).returncode, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
