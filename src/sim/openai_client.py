from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any
from urllib import error, request


DEFAULT_SIM_MODEL = "gpt-5-mini"
OPENAI_RESPONSES_URL = "https://api.openai.com/v1/responses"


class OpenAIClientError(RuntimeError):
    pass


class OpenAITextClient:
    def __init__(
        self,
        *,
        api_key: str,
        default_model: str = DEFAULT_SIM_MODEL,
        api_url: str = OPENAI_RESPONSES_URL,
        timeout_seconds: int = 60,
    ) -> None:
        self.api_key = api_key
        self.default_model = default_model
        self.api_url = api_url
        self.timeout_seconds = timeout_seconds

    @classmethod
    def from_env(
        cls,
        *,
        env_path: str | Path | None = None,
        default_model_env: str = "OPENAI_MODEL_SIM_DEFAULT",
    ) -> "OpenAITextClient":
        _load_dotenv(env_path)
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise OpenAIClientError(
                "OPENAI_API_KEY is missing. Add it to the environment or repo-root .env file."
            )
        model = os.getenv(default_model_env) or DEFAULT_SIM_MODEL
        return cls(api_key=api_key, default_model=model)

    def generate_text(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        max_output_tokens: int = 300,
    ) -> str:
        payload = {
            "model": model or self.default_model,
            "input": [
                {
                    "role": "system",
                    "content": [{"type": "input_text", "text": system_prompt}],
                },
                {
                    "role": "user",
                    "content": [{"type": "input_text", "text": user_prompt}],
                },
            ],
            "max_output_tokens": max_output_tokens,
            "reasoning": {"effort": "low"},
            "text": {"verbosity": "low"},
        }
        request_body = json.dumps(payload).encode("utf-8")
        req = request.Request(
            self.api_url,
            data=request_body,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=self.timeout_seconds) as response:
                parsed = json.loads(response.read().decode("utf-8"))
        except error.HTTPError as exc:  # pragma: no cover - exercised through real API runs
            body = exc.read().decode("utf-8", errors="replace")
            raise OpenAIClientError(f"OpenAI API request failed with {exc.code}: {body}") from exc
        except error.URLError as exc:  # pragma: no cover - exercised through real API runs
            raise OpenAIClientError(f"OpenAI API request failed: {exc.reason}") from exc

        text = _extract_output_text(parsed)
        if not text:
            raise OpenAIClientError("OpenAI API response did not contain output text.")
        return text.strip()


def model_for_role(role: str) -> str:
    _load_dotenv(None)
    role_env = {
        "sme": "OPENAI_MODEL_SIM_SME",
        "interpreter": "OPENAI_MODEL_SIM_INTERPRETER",
        "reviewer": "OPENAI_MODEL_SIM_REVIEWER",
    }
    return os.getenv(role_env.get(role, ""), "") or os.getenv("OPENAI_MODEL_SIM_DEFAULT", "") or DEFAULT_SIM_MODEL


def _extract_output_text(payload: dict[str, Any]) -> str:
    if isinstance(payload.get("output_text"), str) and payload["output_text"].strip():
        return payload["output_text"]

    chunks: list[str] = []
    for output_item in payload.get("output", []):
        for content_item in output_item.get("content", []):
            text = content_item.get("text")
            if isinstance(text, str):
                chunks.append(text)
    return "\n".join(chunk for chunk in chunks if chunk).strip()


def _load_dotenv(env_path: str | Path | None) -> None:
    path = Path(env_path) if env_path is not None else Path(__file__).resolve().parents[2] / ".env"
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("'").strip('"'))
