import argparse

import uvicorn

from app.logging_config import configure_logging


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--reload", action="store_true")
    args = parser.parse_args()
    configure_logging()
    uvicorn.run(
        "app.main:create_app", factory=True, host=args.host, port=args.port,
        reload=args.reload, log_config=None, access_log=False,
        timeout_graceful_shutdown=20,
    )


if __name__ == "__main__":
    main()
