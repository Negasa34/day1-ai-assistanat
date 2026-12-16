import tempfile
import unittest
from pathlib import Path

from agent import OdaaCodingAgent
from tools.folder_browser import FolderBrowser, FolderBrowserError


class FolderBrowserTests(unittest.TestCase):
    def test_home_enter_back_select_and_spaces(self):
        with tempfile.TemporaryDirectory(prefix="Odaa work ") as temp:
            home = Path(temp)
            project = home / "My project Oromoo"
            nested = project / "src files"
            nested.mkdir(parents=True)

            browser = FolderBrowser(
                current_directory=str(home),
                home_directory=str(home),
                drive_roots=[str(home)],
            )

            self.assertEqual(browser.home(), home.resolve())
            self.assertIn("My project Oromoo", browser.list_directories())
            browser.enter("My project Oromoo")
            browser.enter("src files")
            self.assertEqual(
                browser.select_current(),
                nested.resolve(),
            )
            self.assertEqual(browser.home(), home.resolve())
            browser.enter("My project Oromoo")
            browser.enter("src files")
            self.assertEqual(browser.back(), project.resolve())

    def test_creates_folder_and_rejects_existing_or_traversal(self):
        with tempfile.TemporaryDirectory() as temp:
            browser = FolderBrowser(
                current_directory=temp,
                home_directory=temp,
                drive_roots=[temp],
            )

            created = browser.create_directory("New project")
            self.assertTrue(created.is_dir())

            with self.assertRaises(FolderBrowserError):
                browser.create_directory("New project")

            with self.assertRaises(FolderBrowserError):
                browser.create_directory("../outside")

            with self.assertRaises(FolderBrowserError):
                browser.enter("..")

    def test_agent_select_workspace_runs_scanner(self):
        class DummyOllama:
            pass

        with tempfile.TemporaryDirectory(prefix="Project with spaces ") as temp:
            root = Path(temp)
            (root / "main.py").write_text(
                "print('hello')",
                encoding="utf-8",
            )
            (root / "requirements.txt").write_text(
                "streamlit",
                encoding="utf-8",
            )
            browser = FolderBrowser(
                current_directory=temp,
                home_directory=temp,
                drive_roots=[temp],
            )
            agent = OdaaCodingAgent(DummyOllama())

            summary = agent.set_workspace(
                str(browser.select_current())
            )

            self.assertEqual(summary.workspace, str(root.resolve()))
            self.assertIn("Python", summary.project_types)
            self.assertIn("main.py", summary.source_context)


if __name__ == "__main__":
    unittest.main()
