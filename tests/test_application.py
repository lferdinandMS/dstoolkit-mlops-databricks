from sdg.application import GenerationApplication
from sdg.contracts.profile import Profile
from sdg.contracts.run_manifest import RunManifest


class FakeProfileProvider:
    def __init__(self, profile: Profile) -> None:
        self.profile = profile
        self.requested_names: list[str] = []

    def get_profile(self, profile_name: str) -> Profile:
        self.requested_names.append(profile_name)
        return self.profile


class FakeOrchestrator:
    def __init__(self, manifest: RunManifest) -> None:
        self.manifest = manifest
        self.received_profiles: list[Profile] = []

    def run(self, profile: Profile) -> RunManifest:
        self.received_profiles.append(profile)
        return self.manifest


class FakePublisher:
    def __init__(self) -> None:
        self.published_manifests: list[RunManifest] = []

    def publish(self, manifest: RunManifest) -> None:
        self.published_manifests.append(manifest)


def test_application_uses_composed_profile_and_publishes_completed_manifest():
    profile = Profile(name="composed", seed=7)
    manifest = RunManifest(profile_name=profile.name)
    profile_provider = FakeProfileProvider(profile)
    orchestrator = FakeOrchestrator(manifest)
    publisher = FakePublisher()

    result = GenerationApplication(
        profile_provider=profile_provider,
        orchestrator=orchestrator,
        publisher=publisher,
    ).run("requested")

    assert profile_provider.requested_names == ["requested"]
    assert orchestrator.received_profiles == [profile]
    assert publisher.published_manifests == [manifest]
    assert result is manifest


def test_application_does_not_publish_when_orchestration_fails():
    class FailingOrchestrator:
        def run(self, profile: Profile) -> RunManifest:
            raise RuntimeError("generation failed")

    publisher = FakePublisher()
    application = GenerationApplication(
        profile_provider=FakeProfileProvider(Profile(name="composed")),
        orchestrator=FailingOrchestrator(),
        publisher=publisher,
    )

    try:
        application.run("requested")
    except RuntimeError as error:
        assert str(error) == "generation failed"
    else:
        raise AssertionError("Expected orchestration failure")

    assert publisher.published_manifests == []


def test_application_propagates_publisher_errors():
    class FailingPublisher:
        def publish(self, manifest: RunManifest) -> None:
            raise RuntimeError("publication failed")

    profile = Profile(name="composed")
    application = GenerationApplication(
        profile_provider=FakeProfileProvider(profile),
        orchestrator=FakeOrchestrator(RunManifest(profile_name=profile.name)),
        publisher=FailingPublisher(),
    )

    try:
        application.run("requested")
    except RuntimeError as error:
        assert str(error) == "publication failed"
    else:
        raise AssertionError("Expected publication failure")


def test_application_supports_multiple_independent_runs():
    first = Profile(name="first")
    second = Profile(name="second")
    first_manifest = RunManifest(profile_name=first.name)
    second_manifest = RunManifest(profile_name=second.name)

    class SequencedProfileProvider:
        def __init__(self) -> None:
            self.profiles = [first, second]
            self.requested: list[str] = []

        def get_profile(self, profile_name: str) -> Profile:
            self.requested.append(profile_name)
            return self.profiles.pop(0)

    class SequencedOrchestrator:
        def __init__(self) -> None:
            self.manifests = [first_manifest, second_manifest]
            self.received: list[Profile] = []

        def run(self, profile: Profile) -> RunManifest:
            self.received.append(profile)
            return self.manifests.pop(0)

    provider = SequencedProfileProvider()
    orchestrator = SequencedOrchestrator()
    publisher = FakePublisher()
    application = GenerationApplication(provider, orchestrator, publisher)

    assert application.run("requested_first") is first_manifest
    assert application.run("requested_second") is second_manifest
    assert provider.requested == ["requested_first", "requested_second"]
    assert orchestrator.received == [first, second]
    assert publisher.published_manifests == [first_manifest, second_manifest]