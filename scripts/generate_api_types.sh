#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UV_BIN="${UV_BIN:-$(command -v uv || echo "$HOME/.local/bin/uv")}"

if [ ! -x "$UV_BIN" ]; then
  echo "Error: uv executable not found. Install uv or set UV_BIN." >&2
  exit 1
fi

echo "1. Exporting FastAPI OpenAPI specification..."
(cd "$REPO_ROOT/backend" && "$UV_BIN" run python "$REPO_ROOT/scripts/export_openapi.py")

echo "2. Generating TypeScript API types via openapi-typescript..."
(cd "$REPO_ROOT/frontend" && npx openapi-typescript "$REPO_ROOT/shared/openapi/openapi.json" -o "$REPO_ROOT/frontend/src/shared/api/types.generated.ts")

echo "3. Formatting generated TypeScript file with Prettier..."
(cd "$REPO_ROOT/frontend" && npx prettier --write src/shared/api/types.generated.ts)

echo "OpenAPI export and TypeScript type generation complete."
