#!/usr/bin/env python3
"""Entry point for AppGen server."""

import os
import sys
import subprocess


def check_dependencies():
    """Check if required dependencies are installed."""
    missing = []

    try:
        import fastapi
    except ImportError:
        missing.append("fastapi")

    try:
        import uvicorn
    except ImportError:
        missing.append("uvicorn")

    try:
        import litellm
    except ImportError:
        missing.append("litellm")

    try:
        import chromadb
    except ImportError:
        missing.append("chromadb")

    try:
        import sqlalchemy
    except ImportError:
        missing.append("sqlalchemy")

    try:
        import yaml
    except ImportError:
        missing.append("pyyaml")

    if missing:
        print(f"Missing dependencies: {', '.join(missing)}")
        print("Install with: pip install -r requirements.txt")
        return False

    return True


def check_node_dependencies():
    """Check if Node.js dependencies are installed."""
    import shutil
    from pathlib import Path

    # Check if node is available
    if not shutil.which("node"):
        print("Warning: Node.js not found. Runtime execution will not work.")
        return False

    # Check if node_modules exists
    node_modules = Path(__file__).parent / "node_modules"
    if not node_modules.exists():
        print("Node modules not found. Installing...")
        subprocess.run(["npm", "install"], cwd=str(Path(__file__).parent))

    return True


def check_api_key():
    """Check if API key is configured."""
    if not os.environ.get("GEMINI_API_KEY") and not os.environ.get("OPENAI_API_KEY"):
        print("Warning: No API key found.")
        print("Set GEMINI_API_KEY or OPENAI_API_KEY environment variable.")
        print("The server will start but generation will fail without an API key.")


def main():
    """Run the AppGen server."""
    print("=" * 50)
    print("AppGen - LLM-driven Front-end Code Generator")
    print("=" * 50)

    # Check dependencies
    if not check_dependencies():
        sys.exit(1)

    check_node_dependencies()
    check_api_key()

    # Import and run
    import uvicorn
    from src.config import get_config

    config = get_config()

    print(f"\nStarting server at http://{config.server.host}:{config.server.port}")
    print("API docs at /docs")
    print("Press Ctrl+C to stop\n")

    uvicorn.run(
        "src.api:app",
        host=config.server.host,
        port=config.server.port,
        reload=True,
    )


if __name__ == "__main__":
    main()
