from dataclasses import dataclass


@dataclass(frozen=True)
class Profile:
    name: str
    seed: int = 42
    fail_fast: bool = False