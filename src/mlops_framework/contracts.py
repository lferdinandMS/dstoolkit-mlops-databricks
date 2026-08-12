from typing import Protocol


class LifecycleContract(Protocol):
    """Operations a customer model project provides to the framework."""

    def feature_refresh(self) -> None:
        ...

    def train(self) -> None:
        ...

    def register(self) -> None:
        ...

    def deploy(self) -> None:
        ...

    def monitor(self) -> None:
        ...
