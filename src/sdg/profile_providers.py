from sdg.contracts.profile import Profile


class NamedProfileProvider:
    def get_profile(self, profile_name: str) -> Profile:
        return Profile(name=profile_name)