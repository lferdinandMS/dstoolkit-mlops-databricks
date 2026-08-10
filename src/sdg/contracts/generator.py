from abc import ABC, abstractmethod
from collections.abc import Mapping
from typing import Any, ClassVar

from sdg.contracts.generation_result import GenerationResult
from sdg.contracts.profile import Profile


class Generator(ABC):
    produces: ClassVar[str] = ""
    depends_on: ClassVar[tuple[str, ...]] = ()

    @abstractmethod
    def run(
        self,
        profile: Profile,
        context: Mapping[str, list[dict[str, Any]]],
    ) -> GenerationResult:
        raise NotImplementedError