"""Workspace-restricted text file operations."""

import difflib
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional


DEFAULT_MAX_FILE_BYTES = 1024 * 1024

IGNORED_DIRECTORIES = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    "dist",
    "build",
    "coverage",
    ".next",
    ".tox",
    ".pytest_cache",
}

SECRET_NAME_PARTS = (
    ".env",
    "secret",
    "password",
    "credential",
    "private_key",
    "id_rsa",
)


class WorkspaceError(Exception):
    """Raised when a workspace operation is unsafe or invalid."""


@dataclass
class DiffProposal:
    path: str
    original: str
    proposed: str
    unified_diff: str


class WorkspaceFileTools:
    """Read and safely edit text files inside one selected workspace."""

    def __init__(
        self,
        workspace: str,
        max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
    ) -> None:
        selected = Path(workspace).expanduser()
        if not selected.exists() or not selected.is_dir():
            raise WorkspaceError(
                "Filannoon workspace dir sirrii miti."
            )

        self.workspace = selected.resolve()
        self.max_file_bytes = max_file_bytes

    def _resolve(self, relative_path: str) -> Path:
        if not isinstance(relative_path, str) or not relative_path.strip():
            raise WorkspaceError("File path duwwaa dha.")

        candidate = (self.workspace / relative_path).resolve()
        try:
            candidate.relative_to(self.workspace)
        except ValueError as error:
            raise WorkspaceError(
                "Path traversal workspace alatti hin hayyamamu."
            ) from error

        if self._is_secret_path(candidate):
            raise WorkspaceError(
                "Secret, credential, yookiin environment file hin dubbifamu."
            )

        return candidate

    def _is_secret_path(self, path: Path) -> bool:
        name = path.name.lower()
        return any(
            part in name
            for part in SECRET_NAME_PARTS
        )

    def read_text(
        self,
        relative_path: str,
        max_bytes: Optional[int] = None,
    ) -> str:
        path = self._resolve(relative_path)
        if not path.is_file():
            raise WorkspaceError(
                f"File '{relative_path}' hin argamne."
            )

        size_limit = max_bytes or self.max_file_bytes
        if path.stat().st_size > size_limit:
            raise WorkspaceError(
                f"File '{relative_path}' dhaabbachuu dhiisuu: "
                f"size limit {size_limit} bytes."
            )

        data = path.read_bytes()
        encodings = []
        if data.startswith(b"\xff\xfe") or data.startswith(b"\xfe\xff"):
            encodings.append("utf-16")
        encodings.extend(["utf-8-sig", "utf-8", "cp1252"])

        for encoding in encodings:
            try:
                text = data.decode(encoding)
            except (UnicodeDecodeError, LookupError):
                continue

            if "\x00" in text:
                continue
            return text

        raise WorkspaceError(
            f"File '{relative_path}' text encoding sirrii keessatti hin deebine."
        )

    def list_files(
        self,
        relative_path: str = ".",
        max_items: int = 1000,
    ) -> List[str]:
        root = self._resolve(relative_path)
        if not root.is_dir():
            raise WorkspaceError(
                f"Directory '{relative_path}' hin argamne."
            )

        found: List[str] = []
        for path in root.rglob("*"):
            if len(found) >= max_items:
                break

            if any(
                part.lower() in IGNORED_DIRECTORIES
                for part in path.parts
            ):
                continue

            if self._is_secret_path(path):
                continue

            if path.is_file():
                try:
                    size = path.stat().st_size
                except OSError:
                    continue
                if size > self.max_file_bytes:
                    continue

            try:
                relative = path.relative_to(self.workspace).as_posix()
            except ValueError:
                continue

            found.append(
                "/" if path.is_dir() and False
                else relative + ("/" if path.is_dir() else "")
            )

        return sorted(found)

    def create_file(
        self,
        relative_path: str,
        content: str,
        overwrite: bool = False,
    ) -> str:
        if not isinstance(content, str):
            raise WorkspaceError("File content text ta'uu qaba.")

        path = self._resolve(relative_path)
        if path.exists() and not overwrite:
            raise WorkspaceError(
                f"File '{relative_path}' duraan jira; "
                "overwrite explicit approval barbaada."
            )

        if len(content.encode("utf-8")) > self.max_file_bytes:
            raise WorkspaceError(
                "File size limit exceeded."
            )

        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="",
                dir=path.parent,
                delete=False,
            ) as handle:
                handle.write(content)
                temporary = Path(handle.name)

            os.replace(temporary, path)
            return relative_path
        except Exception as error:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            raise WorkspaceError(
                f"File uumamuu hin dandeenye: {error}"
            ) from error

    def propose_edit(
        self,
        relative_path: str,
        proposed_content: str,
    ) -> DiffProposal:
        if not isinstance(proposed_content, str):
            raise WorkspaceError("Proposed content text ta'uu qaba.")

        original = self.read_text(relative_path)
        diff = "".join(
            difflib.unified_diff(
                original.splitlines(keepends=True),
                proposed_content.splitlines(keepends=True),
                fromfile=f"a/{relative_path}",
                tofile=f"b/{relative_path}",
            )
        )

        return DiffProposal(
            path=relative_path,
            original=original,
            proposed=proposed_content,
            unified_diff=diff,
        )

    def apply_edit(
        self,
        relative_path: str,
        proposed_content: str,
        approved: bool,
        original_content: Optional[str] = None,
    ) -> str:
        if not approved:
            raise WorkspaceError(
                "Edit hin apply ta'in: user approval barbaachisa."
            )

        path = self._resolve(relative_path)
        current = self.read_text(relative_path)
        if (
            original_content is not None
            and current != original_content
        ):
            raise WorkspaceError(
                "File erga preview darbee booda jijjirameera; "
                "deebitee preview godhu."
            )

        if len(proposed_content.encode("utf-8")) > self.max_file_bytes:
            raise WorkspaceError("File size limit exceeded.")

        temporary = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="",
                dir=path.parent,
                delete=False,
            ) as handle:
                handle.write(proposed_content)
                temporary = Path(handle.name)

            os.replace(temporary, path)
            return relative_path
        except Exception as error:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            raise WorkspaceError(
                f"Edit apply hin dandeenye: {error}"
            ) from error
