import subprocess
from pathlib import Path
import unittest

from _util import REPO


class LifecycleRuntimeTests(unittest.TestCase):
    def test_all_five_loaders_pass_runtime_lifecycle_harness(self):
        node = Path.home() / "codeing" / "node" / "bin" / "node"
        if not node.is_file():
            import shutil
            node = shutil.which("node") or node
        harness = REPO / "tests" / "lifecycle-harness.mjs"
        mapping = [
            ("left", REPO / "templates" / "left-entry" / "loader.js"),
            ("right", REPO / "templates" / "right-entry" / "loader.js"),
            ("sit", REPO / "templates" / "session-info-entry" / "loader.js"),
            ("widget", REPO / "templates" / "side-widget" / "loader.js"),
            ("page", REPO / "templates" / "full-page" / "loader.js"),
        ]
        for kind, path in mapping:
            r = subprocess.run([str(node), str(harness), str(path), kind], capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 0, "%s 运行时生命周期测试失败:\n%s\n%s" % (kind, r.stdout, r.stderr))


if __name__ == "__main__":
    unittest.main()
