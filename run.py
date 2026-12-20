"""Local launcher. Each start generates temporary desk credentials."""

import os
import secrets

import uvicorn

if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv()
    from engine import SEED

    for desk in SEED["shelters"]:
        s = desk["id"]
        key = os.environ.setdefault("DESK_KEY_" + s, secrets.token_hex(6))
        print(f"{s} · {desk['label']}   {key}", flush=True)
    uvicorn.run(
        "main:app",
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
        access_log=False,
    )
