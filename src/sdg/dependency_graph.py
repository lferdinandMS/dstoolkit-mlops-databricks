from collections.abc import Iterable
import heapq

from sdg.contracts.generator import Generator


class DependencyGraphError(ValueError):
    """Base error for an invalid generator dependency graph."""


class DuplicateProducerError(DependencyGraphError):
    """Raised when multiple generators produce the same dataset."""


class MissingProducerError(DependencyGraphError):
    """Raised when no generator produces a required dataset."""


class CircularDependencyError(DependencyGraphError):
    """Raised when generator dependencies contain a cycle."""


class InvalidDependencyDeclarationError(DependencyGraphError):
    """Raised when depends_on is not an iterable of dataset names."""


class DependencyGraph:
    def sort(self, generators: Iterable[Generator]) -> list[Generator]:
        generator_list = list(generators)
        producers: dict[str, Generator] = {}

        for generator in generator_list:
            if not generator.produces:
                raise DependencyGraphError(
                    f"{type(generator).__name__} must declare a non-empty produces value"
                )
            if generator.produces in producers:
                existing = producers[generator.produces]
                raise DuplicateProducerError(
                    f"Dataset '{generator.produces}' is produced by both "
                    f"{type(existing).__name__} and {type(generator).__name__}"
                )
            producers[generator.produces] = generator

        dependencies: dict[str, set[str]] = {}
        dependents: dict[str, set[str]] = {
            dataset_name: set() for dataset_name in producers
        }

        for dataset_name, generator in producers.items():
            depends_on = generator.depends_on
            if isinstance(depends_on, str):
                raise InvalidDependencyDeclarationError(
                    f"{type(generator).__name__} must declare depends_on as a tuple/list, "
                    "not a string"

                )

            required = set(depends_on)
            missing = required.difference(producers)
            if missing:
                missing_names = ", ".join(sorted(missing))
                raise MissingProducerError(
                    f"{type(generator).__name__} requires dataset(s) with no producer: "
                    f"{missing_names}"
                )
            dependencies[dataset_name] = required
            for dependency in required:
                dependents[dependency].add(dataset_name)

        ready = [name for name, required in dependencies.items() if not required]
        heapq.heapify(ready)
        ordered: list[Generator] = []

        while ready:
            dataset_name = heapq.heappop(ready)
            ordered.append(producers[dataset_name])

            for dependent in sorted(dependents[dataset_name]):
                dependencies[dependent].remove(dataset_name)
                if not dependencies[dependent]:
                    heapq.heappush(ready, dependent)

        if len(ordered) != len(generator_list):
            blocked = ", ".join(
                sorted(name for name, required in dependencies.items() if required)
            )
            raise CircularDependencyError(
                f"Circular dependency detected among datasets: {blocked}"
            )

        return ordered