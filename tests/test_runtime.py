import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from qzt_runtime import QZTRuntime, opener_web  # noqa: E402
from radio_orchestrator import build_minimal_sheet  # noqa: E402


class OrchestratorSheetTest(unittest.TestCase):
    def test_runtime_shows_the_cells_of_an_orchestrator_sheet(self):
        runtime = QZTRuntime(build_minimal_sheet("a quiet night watch"))
        self.assertEqual(runtime.get("stage.setting"), "a quiet night watch")
        self.assertIn("char.narrator.name", opener_web(runtime))


if __name__ == "__main__":
    unittest.main()
