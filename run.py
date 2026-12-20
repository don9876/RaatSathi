"""Local launcher. Each start generates temporary desk credentials."""

import os
import secrets

import uvicorn

if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv()
    key = os.environ.setdefault("OPERATOR_KEY", secrets.token_hex(8))
    print(f"Local caretaker console · {key}", flush=True)
    uvicorn.run(
        "main:app",
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
        access_log=False,
    )
