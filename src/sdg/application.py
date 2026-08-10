from dataclasses import dataclass
from typing import Protocol

from sdg.contracts.generation_result_publisher import GenerationResultPublisher
from sdg.contracts.profile import Profile
from sdg.contracts.profile_provider import ProfileProvider
from sdg.contracts.run_manifest import RunManifest


class OrchestrationRunner(Protocol):
    def run(self, profile: Profile) -> RunManifest: ...


@dataclass
class GenerationApplication:
    profile_provider: ProfileProvider
    orchestrator: OrchestrationRunner
    publisher: GenerationResultPublisher

    def run(self, profile_name: str) -> RunManifest:
        profile = self.profile_provider.get_profile(profile_name)
        manifest = self.orchestrator.run(profile)
        self.publisher.publish(manifest)
        return manifest