"""T1 smoke test: one nanobot SDK call through the configured provider."""
import asyncio
import sys
import tempfile
from pathlib import Path

from nanobot import Nanobot

CONFIG = Path(__file__).resolve().parents[1] / "config" / "nanobot.local.json"


async def main() -> None:
    with tempfile.TemporaryDirectory() as ws:
        bot = Nanobot.from_config(CONFIG, workspace=ws)
        result = await bot.run("Reply with the single word: pong", session_key="smoke:1")
        print("content:", repr(result.content))
        for name in ("usage", "model", "tools_used"):
            if hasattr(result, name):
                print(f"{name}:", getattr(result, name))


if __name__ == "__main__":
    asyncio.run(main())
    sys.exit(0)
