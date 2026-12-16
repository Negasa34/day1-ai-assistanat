"""Read-only project structure and context scanner."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

from tools.file_tools import (
    IGNORED_DIRECTORIES,
    SECRET_NAME_PARTS,
    DEFAULT_MAX_FILE_BYTES,
)


@dataclass
class ProjectSummary:
    workspace: str
    project_types: List[str]
    languages: List[str]
    frameworks: List[str]
    important_files: List[str]
    readable_files: List[str]
    readme: str = ""
    source_context: Dict[str, str] = field(default_factory=dict)


class ProjectScanner:
    """Scan an explicitly selected workspace without secret access."""

    def __init__(
        self,
        workspace: str,
        max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
    ) -> None:
        root = Path(workspace).expanduser()
        if not root.exists() or not root.is_dir():
            raise ValueError("Workspace directory hin argamne.")

        self.workspace = root.resolve()
        self.max_file_bytes = max_file_bytes

    def _is_secret(self, path: Path) -> bool:
        name = path.name.lower()
        return any(part in name for part in SECRET_NAME_PARTS)

    def _is_ignored(self, path: Path) -> bool:
        try:
            relative = path.relative_to(self.workspace)
        except ValueError:
            return True

        return any(
            part.lower() in IGNORED_DIRECTORIES
            for part in relative.parts
        )

    def list_project_files(self, max_items: int = 500) -> List[str]:
        found: List[str] = []
        for path in sorted(self.workspace.rglob("*")):
            if len(found) >= max_items:
                break
            if self._is_ignored(path) or self._is_secret(path):
                continue
            if not path.is_file():
                continue
            if path.suffix.lower() not in {
                ".py", ".js", ".jsx", ".ts", ".tsx", ".java",
                ".html", ".css", ".scss", ".json", ".toml",
                ".yaml", ".yml", ".md", ".txt", ".xml", ".sql",
                ".vue", ".svelte",
            }:
                continue
            try:
                if path.stat().st_size > self.max_file_bytes:
                    continue
            except OSError:
                continue
            found.append(path.relative_to(self.workspace).as_posix())

        return found

    def detect_project(
        self,
        files: List[str],
    ) -> tuple[List[str], List[str], List[str]]:
        lower = {path.lower() for path in files}
        project_types: List[str] = []
        languages: List[str] = []
        frameworks: List[str] = []

        if any(path.endswith(".py") for path in lower):
            languages.append("Python")
        if any(path.endswith((".js", ".jsx")) for path in lower):
            languages.append("JavaScript")
        if any(path.endswith((".ts", ".tsx")) for path in lower):
            languages.append("TypeScript")
        if any(path.endswith(".java") for path in lower):
            languages.append("Java")
        if any(path.endswith((".html", ".css")) for path in lower):
            languages.append("HTML/CSS")

        if "requirements.txt" in lower or "pyproject.toml" in lower:
            project_types.append("Python")
        if "package.json" in lower:
            project_types.append("Node.js")
            if "next.config.js" in lower or "next.config.ts" in lower:
                project_types.append("Next.js")
            if any(path.endswith(".tsx") for path in lower):
                project_types.append("React")
        if any(path.endswith(".html") for path in lower):
            project_types.append("HTML/CSS")
        if any(path.endswith(".java") for path in lower):
            project_types.append("Java")

        if "package.json" in lower:
            package = self.workspace / "package.json"
            try:
                text = package.read_text(encoding="utf-8")
                if '"react"' in text:
                    frameworks.append("React")
                if '"next"' in text:
                    frameworks.append("Next.js")
                if '"express"' in text:
                    frameworks.append("Express")
                if '"vite"' in text:
                    frameworks.append("Vite")
            except (OSError, UnicodeDecodeError):
                pass

        if not project_types:
            project_types.append("Unknown")

        return (
            list(dict.fromkeys(project_types)),
            list(dict.fromkeys(languages)),
            list(dict.fromkeys(frameworks)),
        )

    def scan(self, max_source_files: int = 12) -> ProjectSummary:
        files = self.list_project_files()
        project_types, languages, frameworks = self.detect_project(files)

        important_names = {
            "readme.md",
            "pyproject.toml",
            "requirements.txt",
            "setup.py",
            "package.json",
            "tsconfig.json",
            "vite.config.ts",
            "vite.config.js",
            "next.config.ts",
            "next.config.js",
            "pom.xml",
            "build.gradle",
            "dockerfile",
            "docker-compose.yml",
            "docker-compose.yaml",
        }

        important_files = [
            path for path in files
            if Path(path).name.lower() in important_names
        ]

        readme = ""
        for candidate in files:
            if Path(candidate).name.lower() == "readme.md":
                path = self.workspace / candidate
                try:
                    readme = path.read_text(
                        encoding="utf-8",
                        errors="replace",
                    )[:20000]
                except OSError:
                    pass
                break

        source_context: Dict[str, str] = {}
        preferred = [
            path for path in files
            if path not in important_files
            and not Path(path).name.lower().startswith("test")
        ]
        for relative in (preferred + important_files)[:max_source_files]:
            path = self.workspace / relative
            try:
                if path.stat().st_size > self.max_file_bytes:
                    continue
                text = path.read_text(
                    encoding="utf-8",
                    errors="replace",
                )
                source_context[relative] = text[:self.max_file_bytes]
            except (OSError, UnicodeDecodeError):
                continue

        return ProjectSummary(
            workspace=str(self.workspace),
            project_types=project_types,
            languages=languages,
            frameworks=frameworks,
            important_files=important_files,
            readable_files=files,
            readme=readme,
            source_context=source_context,
        )
