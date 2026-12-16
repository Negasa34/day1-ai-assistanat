"""Local filesystem folder navigation for explicitly selecting workspaces."""

import ctypes
import os
import re
import stat
from pathlib import Path
from typing import List, Optional, Sequence


class FolderBrowserError(Exception):
    """Raised when a folder cannot be browsed or created."""


class FolderBrowser:
    """Navigate directories without recursively scanning the computer."""

    def __init__(
        self,
        current_directory: Optional[str] = None,
        home_directory: Optional[str] = None,
        drive_roots: Optional[Sequence[str]] = None,
    ) -> None:
        self.home_directory = Path(
            home_directory or Path.home()
        ).expanduser().resolve()
        self.drive_roots = (
            [Path(root).resolve() for root in drive_roots]
            if drive_roots is not None
            else self._get_drive_roots()
        )

        start = Path(current_directory or self.home_directory).expanduser()
        self.current_directory = self._validate_directory(start)

    @staticmethod
    def _get_drive_roots() -> List[Path]:
        if os.name == "nt":
            try:
                drive_mask = ctypes.windll.kernel32.GetLogicalDrives()
                roots = [
                    Path(f"{chr(letter)}:\\")
                    for letter in range(ord("A"), ord("Z") + 1)
                    if drive_mask & (1 << (letter - ord("A")))
                ]
                return [root for root in roots if root.is_dir()]
            except (AttributeError, OSError):
                return []

        anchor = Path(Path.home().anchor or os.sep)
        return [anchor] if anchor.is_dir() else []

    def _validate_directory(self, path: Path) -> Path:
        try:
            resolved = path.resolve(strict=True)
        except (OSError, RuntimeError) as error:
            raise FolderBrowserError(
                f"Folder hin argamne ykn hin banamu: {path}"
            ) from error

        if not resolved.is_dir():
            raise FolderBrowserError(
                f"Kun directory miti: {resolved}"
            )
        return resolved

    @staticmethod
    def _is_link_or_junction(path: Path) -> bool:
        if path.is_symlink():
            return True

        is_junction = getattr(os.path, "isjunction", None)
        if is_junction is not None and is_junction(path):
            return True

        try:
            attributes = path.lstat().st_file_attributes
        except (AttributeError, OSError):
            return False

        reparse_point = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
        return bool(attributes & reparse_point)

    def list_directories(self) -> List[str]:
        """Return names of immediate child directories only."""
        folders = []
        try:
            with os.scandir(self.current_directory) as entries:
                for entry in entries:
                    try:
                        entry_path = Path(entry.path)
                        if (
                            entry.is_dir(follow_symlinks=False)
                            and not self._is_link_or_junction(entry_path)
                        ):
                            folders.append(entry.name)
                    except OSError:
                        continue
        except OSError as error:
            raise FolderBrowserError(
                f"Directory kana dubbisuun hin danda'amne: {error}"
            ) from error

        return sorted(folders, key=str.casefold)

    def enter(self, folder_name: str) -> Path:
        """Enter an immediate child by its displayed folder name."""
        if (
            not isinstance(folder_name, str)
            or not folder_name
            or folder_name in {".", ".."}
            or Path(folder_name).name != folder_name
            or "/" in folder_name
            or "\\" in folder_name
        ):
            raise FolderBrowserError(
                "Maqaan folder kun hin hayyamamu."
            )

        candidate = self.current_directory / folder_name
        try:
            if (
                not candidate.is_dir()
                or self._is_link_or_junction(candidate)
            ):
                raise FolderBrowserError(
                    "Folder kun hin argamne ykn safe miti."
                )
            self.current_directory = self._validate_directory(candidate)
        except OSError as error:
            raise FolderBrowserError(
                f"Folder seenuun hin danda'amne: {error}"
            ) from error
        return self.current_directory

    def back(self) -> Path:
        """Move up one directory; stay at a filesystem root."""
        parent = self.current_directory.parent
        if parent == self.current_directory:
            return self.current_directory

        try:
            self.current_directory = self._validate_directory(parent)
        except FolderBrowserError:
            # The parent can become inaccessible while the browser is open.
            raise
        return self.current_directory

    def home(self) -> Path:
        """Return to the user's home directory."""
        self.current_directory = self._validate_directory(
            self.home_directory
        )
        return self.current_directory

    def select_current(self) -> Path:
        """Return the current directory after confirming it still exists."""
        return self._validate_directory(self.current_directory)

    def create_directory(self, name: str) -> Path:
        """Create a new, non-existing child directory."""
        if not isinstance(name, str):
            raise FolderBrowserError("Maqaan folder text ta'uu qaba.")

        clean_name = name.strip()
        if (
            not clean_name
            or clean_name in {".", ".."}
            or Path(clean_name).name != clean_name
            or "/" in clean_name
            or "\\" in clean_name
            or clean_name.endswith((".", " "))
            or re.search(r'[<>:"|?*\x00-\x1f]', clean_name)
        ):
            raise FolderBrowserError(
                "Maqaa folder sirrii galchi; maqaan sun separator "
                "ykn mallattoo Windows hin hayyamamne qabaachuu hin qabu."
            )

        if clean_name.split(".")[0].upper() in {
            "CON", "PRN", "AUX", "NUL",
            "CONIN$", "CONOUT$",
            *(f"COM{index}" for index in range(1, 10)),
            *(f"LPT{index}" for index in range(1, 10)),
            "COM¹", "COM²", "COM³",
            "LPT¹", "LPT²", "LPT³",
        }:
            raise FolderBrowserError(
                "Maqaa folder kun Windows keessatti reserved dha."
            )

        destination = self.current_directory / clean_name
        try:
            destination.mkdir()
        except FileExistsError as error:
            raise FolderBrowserError(
                "Folder maqaa kana qabu duraan jira."
            ) from error
        except OSError as error:
            raise FolderBrowserError(
                f"Folder uumuun hin danda'amne: {error}"
            ) from error

        return destination.resolve()

    def switch_drive(self, drive_root: str) -> Path:
        """Switch to an available filesystem root."""
        requested = Path(drive_root).resolve()
        if requested not in self.drive_roots:
            raise FolderBrowserError(
                "Drive root kun tarree drive banamoo keessatti hin jiru."
            )
        self.current_directory = self._validate_directory(requested)
        return self.current_directory
