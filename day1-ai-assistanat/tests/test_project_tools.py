import tempfile
import unittest
from pathlib import Path

from tools.file_tools import WorkspaceError, WorkspaceFileTools
from tools.project_scanner import ProjectScanner


class WorkspaceFileToolsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.workspace = Path(self.temp.name)
        self.tools = WorkspaceFileTools(str(self.workspace))

    def tearDown(self):
        self.temp.cleanup()

    def test_create_read_edit_with_approval(self):
        self.tools.create_file("src/main.py", "print('old')\n")
        self.assertEqual(
            self.tools.read_text("src/main.py"),
            "print('old')\n",
        )

        proposal = self.tools.propose_edit(
            "src/main.py",
            "print('new')\n",
        )
        self.assertIn("-print('old')", proposal.unified_diff)
        self.assertIn("+print('new')", proposal.unified_diff)

        self.tools.apply_edit(
            "src/main.py",
            proposal.proposed,
            approved=True,
            original_content=proposal.original,
        )
        self.assertEqual(
            self.tools.read_text("src/main.py"),
            "print('new')\n",
        )

    def test_blocks_traversal_and_secret_and_overwrite(self):
        outside = self.workspace.parent / "outside.txt"
        with self.assertRaises(WorkspaceError):
            self.tools.read_text("../outside.txt")

        with self.assertRaises(WorkspaceError):
            self.tools.read_text(".env")

        self.tools.create_file("main.py", "x = 1")
        with self.assertRaises(WorkspaceError):
            self.tools.create_file("main.py", "x = 2")


class ProjectScannerTests(unittest.TestCase):
    def test_detects_python_project_safely(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "app.py").write_text(
                "print('hello')",
                encoding="utf-8",
            )
            (root / "requirements.txt").write_text(
                "streamlit",
                encoding="utf-8",
            )
            (root / ".env").write_text(
                "TOKEN=do-not-read",
                encoding="utf-8",
            )
            (root / ".git").mkdir()
            (root / ".git" / "config").write_text("secret", encoding="utf-8")

            summary = ProjectScanner(temp).scan()

            self.assertIn("Python", summary.project_types)
            self.assertIn("Python", summary.languages)
            self.assertNotIn(".env", summary.readable_files)
            self.assertNotIn(
                ".git/config",
                summary.readable_files,
            )


if __name__ == "__main__":
    unittest.main()
