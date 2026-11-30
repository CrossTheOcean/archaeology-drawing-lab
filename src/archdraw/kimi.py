"""Optional Kimi/OpenAI-compatible client; credentials come only from the environment."""
from __future__ import annotations

import base64
import json
import mimetypes
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .models import Revision


@dataclass(frozen=True)
class KimiConfig:
    api_key: str
    base_url: str
    model: str

    @classmethod
    def from_env(cls) -> "KimiConfig":
        values = {name: os.environ.get(name, "").strip() for name in
                  ("KIMI_API_KEY", "KIMI_BASE_URL", "KIMI_MODEL")}
        missing = [name for name, value in values.items() if not value]
        if missing:
            raise RuntimeError("Kimi is not configured; missing " + ", ".join(missing) +
                               ". Use an offline revision JSON instead.")
        return cls(values["KIMI_API_KEY"], values["KIMI_BASE_URL"], values["KIMI_MODEL"])

    @property
    def endpoint(self) -> str:
        base = self.base_url.rstrip("/")
        return base if base.endswith("/chat/completions") else base + "/chat/completions"


def image_content(path: str | Path) -> dict:
    path = Path(path)
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    if mime not in ("image/png", "image/jpeg", "image/webp"):
        raise ValueError(f"unsupported image type: {mime}")
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{encoded}"}}


def build_request(config: KimiConfig, prompt: str, image_paths: list[str | Path]) -> dict:
    content = [{"type": "text", "text": prompt +
               "\nReturn only a revision JSON matching the archdraw 1.0 schema; do not return executable code."}]
    content.extend(image_content(path) for path in image_paths)
    return {
        "model": config.model, "temperature": 0,
        "messages": [{"role": "user", "content": content}],
        "response_format": {"type": "json_object"},
    }


def extract_revision(response: dict) -> Revision:
    try:
        text = response["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ValueError("response has no choices[0].message.content") from exc
    if not isinstance(text, str):
        raise ValueError("expected textual JSON content")
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        stripped = "\n".join(lines).strip()
    return Revision.model_validate(json.loads(stripped))


class KimiClient:
    def __init__(self, config: KimiConfig, timeout: float = 120):
        self.config = config
        self.timeout = timeout

    def request_revision(self, prompt: str, image_paths: list[str | Path]) -> Revision:
        payload = build_request(self.config, prompt, image_paths)
        request = Request(self.config.endpoint, data=json.dumps(payload).encode("utf-8"),
                          headers={"Authorization": f"Bearer {self.config.api_key}",
                                   "Content-Type": "application/json"}, method="POST")
        try:
            with urlopen(request, timeout=self.timeout) as response:
                data = json.load(response)
        except HTTPError as exc:
            raise RuntimeError(f"Kimi HTTP error {exc.code}; inspect service configuration") from exc
        except URLError as exc:
            raise RuntimeError(f"Kimi connection failed: {exc.reason}") from exc
        return extract_revision(data)
