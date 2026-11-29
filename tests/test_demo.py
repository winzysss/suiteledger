import subprocess
import sys
import unittest


class DemoTests(unittest.TestCase):
    def test_offline_demo_shows_the_missing_platform_test(self):
        result = subprocess.run(
            [sys.executable, "-m", "suiteledger", "demo"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("1 blocking change, 1 total change", result.stdout)
        self.assertIn("missing [windows] demo.storage::test_empty_file (executed in: linux)", result.stdout)
