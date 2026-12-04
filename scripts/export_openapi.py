"""Export the deterministic OpenAPI 3.1 schema from CIPHER FastAPI backend."""

from __future__ import annotations

import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings  # noqa: E402
from app.core.config_loader import load_and_validate_frozen_configs  # noqa: E402
from app.main import create_app  # noqa: E402


def main() -> None:
    output_path = REPO_ROOT / "shared" / "openapi" / "openapi.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    settings = Settings(
        env="test",
        database_url="postgresql+psycopg://placeholder:placeholder@127.0.0.1:5432/placeholder",
        shared_configs_dir=REPO_ROOT / "shared" / "configs",
    )
    load_and_validate_frozen_configs(settings.shared_configs_dir)
    app = create_app(settings=settings)
    schema = app.openapi()

    output_path.write_text(
        json.dumps(schema, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"Exported OpenAPI schema ({len(schema.get('paths', {}))} paths) to {output_path}")


if __name__ == "__main__":
    main()
