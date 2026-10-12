from __future__ import annotations

from dataclasses import dataclass


@dataclass
class SetupSettings:
    setup_completed: bool = False
