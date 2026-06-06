import asyncio
import os
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from agents import Agent, Runner, function_tool
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


@function_tool
def workspace_snapshot() -> str:
    """Return a short summary of visible project files in the workspace."""
    visible_files = []
    ignored_dirs = {".git", ".venv", "__pycache__", ".pytest_cache", ".mypy_cache"}

    for path in sorted(PROJECT_ROOT.rglob("*")):
        if any(part in ignored_dirs for part in path.parts):
            continue
        if path.is_file():
            visible_files.append(path.relative_to(PROJECT_ROOT).as_posix())
        if len(visible_files) >= 25:
            break

    if not visible_files:
        return "The workspace currently has no visible project files."

    return "Visible workspace files:\n" + "\n".join(f"- {name}" for name in visible_files)


def build_agent() -> Agent:
    model = os.getenv("OPENAI_MODEL") or None
    kwargs = {"model": model} if model else {}

    return Agent(
        name="Hackathon Agent",
        instructions=(
            "You are a practical hackathon assistant. Help the user clarify goals, "
            "break work into concrete steps, and use the workspace_snapshot tool "
            "when project context would help."
        ),
        tools=[workspace_snapshot],
        **kwargs,
    )


def package_version(package_name: str) -> str:
    try:
        return version(package_name)
    except PackageNotFoundError:
        return "not installed"


def print_healthcheck() -> None:
    from app.config import get_settings

    settings = get_settings()
    print("Agent environment OK")
    print(f"openai-agents: {package_version('openai-agents')}")
    print(f"python-dotenv: {package_version('python-dotenv')}")
    print(f"fastapi: {package_version('fastapi')}")
    print(f"openai: {package_version('openai')}")
    print(f"OPENAI_API_KEY: {'set' if settings.openai_api_key_set else 'missing'}")
    print(f"NVIDIA_API_KEY: {'set' if settings.nvidia_api_key_set else 'missing'}")
    print(f"NVIDIA_BASE_URL: {settings.nvidia_base_url}")
    print(f"NVIDIA_CONTENT_SAFETY_MODEL: {settings.nvidia_content_safety_model}")


async def serve_gateway() -> None:
    from app.config import get_settings

    try:
        import uvicorn
    except ImportError as exc:
        raise SystemExit("uvicorn is not installed. Run: python -m pip install -r requirements.txt") from exc

    settings = get_settings()
    config = uvicorn.Config(
        "app.api:app",
        host=settings.gateway_host,
        port=settings.gateway_port,
        reload=False,
    )
    server = uvicorn.Server(config)
    await server.serve()


async def run(prompt: str) -> str:
    agent = build_agent()
    result = await Runner.run(agent, prompt)
    return result.final_output


def get_prompt() -> str:
    if len(sys.argv) > 1:
        return " ".join(sys.argv[1:])

    return input("Ask the agent: ").strip()


async def main() -> None:
    load_dotenv(PROJECT_ROOT / ".env")

    if len(sys.argv) > 1 and sys.argv[1] == "--healthcheck":
        print_healthcheck()
        return

    if len(sys.argv) > 1 and sys.argv[1] == "--serve":
        await serve_gateway()
        return

    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("OPENAI_API_KEY is not set. Add it to .env before running the agent.")

    prompt = get_prompt()
    if not prompt:
        raise SystemExit("Please provide a prompt.")

    output = await run(prompt)
    print(output)


if __name__ == "__main__":
    asyncio.run(main())
