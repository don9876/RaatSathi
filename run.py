"""Local launcher. Each start generates temporary desk credentials."""

import os
import secrets

import uvicorn

if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv()
    for s in "ABC":
        key = os.environ.setdefault("DESK_KEY_" + s, secrets.token_hex(6))
        print(f"Desk {s}   {key}", flush=True)
    uvicorn.run(
        "main:app",
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
        access_log=False,
    )
