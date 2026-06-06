import os
from dataclasses import dataclass


DEFAULT_NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"
DEFAULT_NVIDIA_MODEL = "nvidia/nemotron-3.5-content-safety"


@dataclass(frozen=True)
class Settings:
    openai_api_key_set: bool
    openai_model: str | None
    nvidia_api_key: str | None
    nvidia_base_url: str
    nvidia_content_safety_model: str
    gateway_host: str
    gateway_port: int
    data_dir: str

    @property
    def nvidia_api_key_set(self) -> bool:
        return bool(self.nvidia_api_key)

    def public_health(self) -> dict[str, object]:
        return {
            "status": "ok",
            "openai_api_key": "set" if self.openai_api_key_set else "missing",
            "nvidia_api_key": "set" if self.nvidia_api_key_set else "missing",
            "nvidia_base_url": self.nvidia_base_url,
            "nvidia_content_safety_model": self.nvidia_content_safety_model,
        }


def get_settings() -> Settings:
    port = os.getenv("GATEWAY_PORT", "8000")
    return Settings(
        openai_api_key_set=bool(os.getenv("OPENAI_API_KEY")),
        openai_model=os.getenv("OPENAI_MODEL") or None,
        nvidia_api_key=os.getenv("NVIDIA_API_KEY") or None,
        nvidia_base_url=os.getenv("NVIDIA_BASE_URL", DEFAULT_NVIDIA_BASE_URL),
        nvidia_content_safety_model=os.getenv(
            "NVIDIA_CONTENT_SAFETY_MODEL",
            DEFAULT_NVIDIA_MODEL,
        ),
        gateway_host=os.getenv("GATEWAY_HOST", "127.0.0.1"),
        gateway_port=int(port) if port.isdigit() else 8000,
        data_dir=os.getenv("DATA_DIR", "data"),
    )
