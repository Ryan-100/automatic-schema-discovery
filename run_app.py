"""One-command launcher for the Literature-to-Database Scientific Research App."""
from __future__ import annotations

import argparse
import sys
import uvicorn

from app.config import WORKSPACE_DIR, runtime_config
from app.storage import storage


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Launch the Lit2DB Literature-to-Database Scientific Research Workspace."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Port number (default: 8000)")
    args = parser.parse_args()

    cfg = runtime_config.public_dict()
    quota = storage.get_quota_status()
    print("=" * 68)
    print("  Lit2DB | Automatic Relational Schema Discovery Prototype")
    print("=" * 68)
    print(f"  App URL:        http://{args.host}:{args.port}")
    print(f"  Workspace dir:  {WORKSPACE_DIR}")
    print(f"  API status:     {'Configured (' + cfg['api_key_masked'] + ')' if cfg['api_key_configured'] else 'NOT SET (configure in .env or UI Settings)'}")
    print(f"  LLM endpoint:   {cfg['base_url']}  |  Model: {cfg['model']}")
    print(f"  Demo quota:     {quota['used']} / {quota['limit']} papers extracted ({quota['remaining']} remaining)")
    print("=" * 68)
    print("  Press Ctrl+C to stop. All extracted schemas, databases, and Q&A persist on disk.\n")

    uvicorn.run("app.server:app", host=args.host, port=args.port, log_level="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
