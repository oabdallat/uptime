import os
import secrets
from functools import lru_cache


@lru_cache(maxsize=1)
def get_launch_token() -> str:
    return os.getenv("LAUNCH_TOKEN") or secrets.token_urlsafe(32)
