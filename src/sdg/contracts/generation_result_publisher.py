from typing import Protocol

from sdg.contracts.run_manifest import RunManifest


class GenerationResultPublisher(Protocol):
    def publish(self, manifest: RunManifest) -> None: ...