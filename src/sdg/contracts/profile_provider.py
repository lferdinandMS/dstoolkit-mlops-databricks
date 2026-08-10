from typing import Protocol

from sdg.contracts.profile import Profile


class ProfileProvider(Protocol):
    def get_profile(self, profile_name: str) -> Profile: ...