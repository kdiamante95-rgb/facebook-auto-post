import os
from pathlib import Path


DEFAULT_ENV_FILE = Path(__file__).resolve().parent / ".env"


def get_env_file_path() -> Path:
    configured = (os.getenv("APP_ENV_FILE") or "").strip()
    if configured:
        return Path(configured).expanduser()
    return DEFAULT_ENV_FILE


def write_env_value(key: str, value: str, env_file: str | None = None) -> None:
    path = Path(env_file).expanduser() if env_file else get_env_file_path()
    lines: list[str] = []
    if path.exists():
        lines = path.read_text(encoding="utf-8").splitlines()

    updated = False
    new_lines: list[str] = []
    for line in lines:
        if line.startswith(f"{key}="):
            new_lines.append(f"{key}={value}")
            updated = True
        else:
            new_lines.append(line)

    if not updated:
        new_lines.append(f"{key}={value}")

    path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    os.environ[key] = value