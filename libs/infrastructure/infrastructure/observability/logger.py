import sys
from typing import Any

from loguru import logger


def setup_global_logger(service_name: str = "APP") -> None:
    logger.remove()

    def patch_record(record: Any) -> None:
        if "request_id" not in record["extra"]:
            record["extra"]["request_id"] = service_name

    def custom_format(record: Any) -> str:
        tag = record["extra"].get("media")
        tag_fmt = f"<cyan>[{tag: ^3}]</cyan> " if tag else ""
        return (
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{extra[request_id]}</cyan> - "
            f"{tag_fmt}"
            "<level>{message}</level>\n"
        )

    logger.configure(patcher=patch_record)
    if hasattr(sys.stdout, "reconfigure"):
        import contextlib

        with contextlib.suppress(Exception):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    logger.add(sys.stdout, format=custom_format, level="INFO", colorize=True)
