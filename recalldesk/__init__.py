"""RecallDesk: a food-warehouse recall desk to practise on, built on Future AGI's Agent Learning Kit."""
import os

# The kit runs every tool handler in a separate process. Hosts without user namespaces (most
# laptops and containers) need this mode; an existing setting is left alone.
os.environ.setdefault("ALK_HANDLER_ISOLATION", "process")

from .env import RecallDesk  # noqa: E402
from .generate import LEVELS, make_case  # noqa: E402

__all__ = ["LEVELS", "RecallDesk", "make_case"]
