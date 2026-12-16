"""
Core OdaaCoding agent foundation.

Filesystem and terminal operations are deliberately not implemented here.
"""

from dataclasses import dataclass, field
from typing import Dict, Generator, Iterable, List, Optional

from ai_agent import get_system_prompt, prepare_messages
from tools.file_tools import WorkspaceFileTools
from tools.project_scanner import ProjectScanner, ProjectSummary


@dataclass
class ToolSpec:
    name: str
    description: str


@dataclass
class ToolResult:
    tool_name: str
    success: bool
    output: str


@dataclass
class AgentPlan:
    language: str
    mode: str
    instruction: str
    steps: List[str] = field(default_factory=list)
    selected_tools: List[str] = field(default_factory=list)


class AgentTool:
    """Base interface for future registered tools."""

    name = ""
    description = ""

    def get_spec(self) -> ToolSpec:
        return ToolSpec(
            name=self.name,
            description=self.description,
        )

    def execute(self, arguments: Dict) -> ToolResult:
        raise NotImplementedError


class ToolRegistry:
    """A controlled registry for explicitly registered tools."""

    def __init__(self) -> None:
        self._tools: Dict[str, AgentTool] = {}

    def register(self, tool: AgentTool) -> None:
        if not tool.name:
            raise ValueError("Tool name is required.")

        if tool.name in self._tools:
            raise ValueError(
                f"Tool '{tool.name}' is already registered."
            )

        self._tools[tool.name] = tool

    def list_specs(self) -> List[ToolSpec]:
        return [
            tool.get_spec()
            for tool in self._tools.values()
        ]

    def clear(self) -> None:
        self._tools.clear()

    def execute(
        self,
        tool_name: str,
        arguments: Optional[Dict] = None,
    ) -> ToolResult:
        tool = self._tools.get(tool_name)

        if tool is None:
            return ToolResult(
                tool_name=tool_name,
                success=False,
                output=f"Tool '{tool_name}' is not registered.",
            )

        return tool.execute(arguments or {})


class FileReadTool(AgentTool):
    name = "file_read"
    description = "Read one text file inside the selected workspace."

    def __init__(self, file_tools: WorkspaceFileTools) -> None:
        self.file_tools = file_tools

    def execute(self, arguments: Dict) -> "ToolResult":
        try:
            text = self.file_tools.read_text(
                arguments.get("path", "")
            )
            return ToolResult(
                tool_name=self.name,
                success=True,
                output=text,
            )
        except Exception as error:
            return ToolResult(
                tool_name=self.name,
                success=False,
                output=str(error),
            )


class FileListTool(AgentTool):
    name = "file_list"
    description = "List safe project files and directories."

    def __init__(self, file_tools: WorkspaceFileTools) -> None:
        self.file_tools = file_tools

    def execute(self, arguments: Dict) -> "ToolResult":
        try:
            paths = self.file_tools.list_files(
                arguments.get("path", "."),
                arguments.get("max_items", 1000),
            )
            return ToolResult(
                tool_name=self.name,
                success=True,
                output="\n".join(paths),
            )
        except Exception as error:
            return ToolResult(
                tool_name=self.name,
                success=False,
                output=str(error),
            )


class FileCreateTool(AgentTool):
    name = "file_create"
    description = "Create a new file without overwriting an existing file."

    def __init__(self, file_tools: WorkspaceFileTools) -> None:
        self.file_tools = file_tools

    def execute(self, arguments: Dict) -> "ToolResult":
        try:
            path = self.file_tools.create_file(
                arguments.get("path", ""),
                arguments.get("content", ""),
                bool(arguments.get("overwrite", False)),
            )
            return ToolResult(
                tool_name=self.name,
                success=True,
                output=f"Created {path}",
            )
        except Exception as error:
            return ToolResult(
                tool_name=self.name,
                success=False,
                output=str(error),
            )


class FileEditTool(AgentTool):
    name = "file_edit"
    description = "Propose or apply an approved workspace file edit."

    def __init__(self, file_tools: WorkspaceFileTools) -> None:
        self.file_tools = file_tools

    def execute(self, arguments: Dict) -> "ToolResult":
        try:
            if not arguments.get("apply", False):
                proposal = self.file_tools.propose_edit(
                    arguments.get("path", ""),
                    arguments.get("content", ""),
                )
                return ToolResult(
                    tool_name=self.name,
                    success=True,
                    output=proposal.unified_diff,
                )

            path = self.file_tools.apply_edit(
                relative_path=arguments.get("path", ""),
                proposed_content=arguments.get("content", ""),
                approved=bool(arguments.get("approved", False)),
                original_content=arguments.get("original"),
            )
            return ToolResult(
                tool_name=self.name,
                success=True,
                output=f"Updated {path}",
            )
        except Exception as error:
            return ToolResult(
                tool_name=self.name,
                success=False,
                output=str(error),
            )


class ProjectScanTool(AgentTool):
    name = "project_scan"
    description = "Scan project structure and identify safe context."

    def __init__(self, scanner: ProjectScanner) -> None:
        self.scanner = scanner

    def execute(self, arguments: Dict) -> "ToolResult":
        try:
            summary = self.scanner.scan(
                arguments.get("max_source_files", 12)
            )
            output = (
                f"Project types: {', '.join(summary.project_types)}\n"
                f"Languages: {', '.join(summary.languages)}\n"
                f"Frameworks: {', '.join(summary.frameworks)}\n"
                f"Important files: {', '.join(summary.important_files)}"
            )
            return ToolResult(
                tool_name=self.name,
                success=True,
                output=output,
            )
        except Exception as error:
            return ToolResult(
                tool_name=self.name,
                success=False,
                output=str(error),
            )


class OdaaCodingAgent:
    """Coordinates prompts, plans, model calls and registered tools."""

    def __init__(
        self,
        ollama_client,
        tool_registry: Optional[ToolRegistry] = None,
    ) -> None:
        self.ollama = ollama_client
        self.tools = tool_registry or ToolRegistry()
        self.workspace: Optional[str] = None
        self.file_tools: Optional[WorkspaceFileTools] = None
        self.project_scanner: Optional[ProjectScanner] = None
        self.project_summary: Optional[ProjectSummary] = None

    def set_workspace(
        self,
        workspace: str,
        summary: Optional[ProjectSummary] = None,
    ) -> ProjectSummary:
        """Select one workspace and register safe project tools."""
        self.file_tools = WorkspaceFileTools(workspace)
        self.project_scanner = ProjectScanner(workspace)
        self.workspace = str(self.file_tools.workspace)
        if summary is not None and summary.workspace == self.workspace:
            self.project_summary = summary
        else:
            self.project_summary = self.project_scanner.scan()

        self.tools.clear()
        self.tools.register(FileReadTool(self.file_tools))
        self.tools.register(FileListTool(self.file_tools))
        self.tools.register(FileCreateTool(self.file_tools))
        self.tools.register(FileEditTool(self.file_tools))
        self.tools.register(ProjectScanTool(self.project_scanner))
        return self.project_summary

    def project_context(
        self,
        instruction: str,
        max_files: int = 6,
    ) -> str:
        """Build bounded project context for the current user request."""
        if self.project_summary is None:
            return ""

        words = {
            word.lower().strip(".,!?;:()[]{}\"'")
            for word in instruction.split()
            if len(word.strip(".,!?;:()[]{}\"'")) > 3
        }

        scored = []
        for relative, content in self.project_summary.source_context.items():
            haystack = (relative + "\n" + content).lower()
            score = sum(
                1 for word in words
                if word in haystack
            )
            scored.append((score, relative, content))

        scored.sort(
            key=lambda item: (item[0], item[1]),
            reverse=True,
        )

        sections = [
            "SELECTED WORKSPACE:",
            self.workspace or "",
            "PROJECT TYPES:",
            ", ".join(self.project_summary.project_types),
            "LANGUAGES:",
            ", ".join(self.project_summary.languages),
            "FRAMEWORKS:",
            ", ".join(self.project_summary.frameworks),
        ]

        if self.project_summary.readme:
            sections.extend([
                "README (truncated):",
                self.project_summary.readme[:6000],
            ])

        for _, relative, content in scored[:max_files]:
            sections.extend([
                f"FILE: {relative}",
                content[:10000],
            ])

        return "\n\n".join(sections)

    def prepare_plan(
        self,
        instruction: str,
        language: str,
        mode: str,
    ) -> AgentPlan:
        return AgentPlan(
            language=language,
            mode=mode,
            instruction=instruction.strip(),
            steps=[
                "Understand the user's request and selected language.",
                "Prepare a focused answer or implementation approach.",
                "Use only explicitly registered tools when needed.",
                "Check uncertainty and produce the final response.",
            ],
            selected_tools=[],
        )

    def prepare_messages(
        self,
        messages: Iterable[Dict[str, str]],
        language: str,
        mode: str,
    ) -> List[Dict[str, str]]:
        return prepare_messages(
            list(messages),
            language=language,
            mode=mode,
        )

    def execute_tool(
        self,
        tool_name: str,
        arguments: Optional[Dict] = None,
    ) -> ToolResult:
        return self.tools.execute(tool_name, arguments)

    def stream_chat(
        self,
        model: str,
        messages: List[Dict[str, str]],
        temperature: float,
        max_tokens: int,
    ) -> Generator[str, None, None]:
        return self.ollama.stream_chat(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    def generate(
        self,
        model: str,
        prompt: str,
        language: str,
        mode: str,
    ) -> str:
        return self.ollama.generate(
            model=model,
            prompt=prompt,
            system_prompt=get_system_prompt(
                language=language,
                mode=mode,
            ),
        )

    def continue_after_tool(
        self,
        model: str,
        instruction: str,
        tool_result: ToolResult,
        language: str,
        mode: str,
    ) -> str:
        """Continue a task using an explicitly obtained tool result."""
        prompt = (
            "Continue the user's task using the tool result below.\n"
            "Do not claim more tool access or changes than the result proves.\n"
            "If the tool failed, explain the failure and propose a safe next step.\n\n"
            f"Original instruction:\n{instruction}\n\n"
            f"Tool: {tool_result.tool_name}\n"
            f"Success: {tool_result.success}\n"
            f"Result:\n{tool_result.output}"
        )

        return self.generate(
            model=model,
            prompt=prompt,
            language=language,
            mode=mode,
        )
