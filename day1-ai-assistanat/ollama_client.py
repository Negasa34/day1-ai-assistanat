"""Local Ollama API client for OdaaCoding."""

import json
from typing import Dict, Generator, List, Optional

import requests


class OllamaError(Exception):
    """Raised when an Ollama operation fails."""


class OllamaClient:
    """Communicate with a locally running Ollama server."""

    def __init__(
        self,
        base_url: str,
        timeout: int = 180,
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

        self.session = requests.Session()

    def _handle_connection_error(self, error: Exception) -> OllamaError:
        return OllamaError(
            "Ollama server waliin wal qunnamuun hin danda'amne.\n\n"
            "Maaloo:\n"
            "1. Ollama installed ta'uu mirkaneessi.\n"
            "2. Ollama banamuu isaa mirkaneessi.\n"
            "3. PowerShell keessatti 'ollama list' yaali.\n\n"
            f"Technical detail: {error}"
        )

    def list_models(self) -> List[str]:
        """Return installed Ollama model names."""

        url = f"{self.base_url}/api/tags"

        try:
            response = self.session.get(
                url,
                timeout=15,
            )

            response.raise_for_status()

            data = response.json()

            models = data.get("models", [])

            return sorted(
                model["name"]
                for model in models
                if model.get("name")
            )

        except requests.RequestException as error:
            raise self._handle_connection_error(error) from error

        except (ValueError, KeyError) as error:
            raise OllamaError(
                f"Ollama response sirrii miti: {error}"
            ) from error

    def is_available(self) -> bool:
        """Check whether Ollama is reachable."""

        try:
            self.list_models()
            return True

        except OllamaError:
            return False

    def chat(
        self,
        model: str,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 2048,
    ) -> str:
        """Generate a complete response."""

        return "".join(
            self.stream_chat(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        )

    def stream_chat(
        self,
        model: str,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 2048,
    ) -> Generator[str, None, None]:
        """Stream response tokens from Ollama."""

        if not model:
            raise OllamaError(
                "Model hin filatamne. Ollama model filadhu."
            )

        if not messages:
            raise OllamaError(
                "Ergaan gara AI ergamu hin jiru."
            )

        url = f"{self.base_url}/api/chat"

        payload = {
            "model": model,
            "messages": messages,
            "stream": True,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }

        try:
            with self.session.post(
                url,
                json=payload,
                stream=True,
                timeout=(15, self.timeout),
            ) as response:

                if response.status_code == 404:
                    raise OllamaError(
                        f"Model '{model}' hin argamne. "
                        "PowerShell keessatti ollama list ilaali."
                    )

                if response.status_code >= 400:
                    detail = response.text[:1000]

                    raise OllamaError(
                        "Ollama request fudhachuu dide.\n"
                        f"HTTP status: {response.status_code}\n"
                        f"Detail: {detail}"
                    )

                for line in response.iter_lines(
                    decode_unicode=True
                ):

                    if not line:
                        continue

                    try:
                        data = json.loads(line)

                    except json.JSONDecodeError:
                        continue

                    if data.get("error"):
                        raise OllamaError(
                            str(data["error"])
                        )

                    message = data.get("message", {})

                    content = message.get("content", "")

                    if content:
                        yield content

                    if data.get("done", False):
                        break

        except OllamaError:
            raise

        except requests.Timeout as error:
            raise OllamaError(
                "AI yeroo kenname keessatti deebii hin kennine. "
                "Model CPU irratti hojjechaa jiraachuu danda'a. "
                "Yeroo muraasa booda irra deebi'i."
            ) from error

        except requests.RequestException as error:
            raise self._handle_connection_error(error) from error

    def generate(
        self,
        model: str,
        prompt: str,
        system_prompt: Optional[str] = None,
    ) -> str:
        """Generate text from a single prompt."""

        messages = []

        if system_prompt:
            messages.append(
                {
                    "role": "system",
                    "content": system_prompt,
                }
            )

        messages.append(
            {
                "role": "user",
                "content": prompt,
            }
        )

        return self.chat(
            model=model,
            messages=messages,
        )