"""Registro de módulos OSINT."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Iterable

from ..core.errors import ValidationError
from ..core.results import ModuleResult
from ..security.targets import TargetType
from .context import ModuleContext

_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{1,39}$")


def _target_values(values: Iterable[str | TargetType]) -> frozenset[str]:
    return frozenset(
        value.value if isinstance(value, TargetType) else str(value) for value in values
    )


@dataclass(frozen=True)
class ModuleSpec:
    name: str
    label: str
    description: str
    target_types: frozenset[str]
    runner: Callable[[ModuleContext], ModuleResult]
    timeout: float | None = None
    options: tuple[str, ...] = ()
    available: bool = True
    unstable: bool = False
    unavailable_reason: str = ""

    def __post_init__(self) -> None:
        if not _NAME_RE.match(self.name):
            raise ValueError(f"Nombre de módulo inválido: {self.name}")
        if not self.target_types:
            raise ValueError(f"El módulo {self.name} no declara tipos de objetivo.")


class ModuleRegistry:
    def __init__(self) -> None:
        self._modules: dict[str, ModuleSpec] = {}

    def register(self, spec: ModuleSpec, *, replace: bool = False) -> None:
        if spec.name in self._modules and not replace:
            raise ValueError(f"El módulo ya está registrado: {spec.name}")
        self._modules[spec.name] = spec

    def get(self, name: str) -> ModuleSpec | None:
        return self._modules.get(name)

    def require(self, name: str) -> ModuleSpec:
        spec = self.get(name)
        if spec is None:
            raise ValidationError(f"Módulo desconocido: {name}")
        return spec

    def for_target(self, target_type: str | TargetType) -> list[ModuleSpec]:
        value = target_type.value if isinstance(target_type, TargetType) else str(target_type)
        return [
            spec
            for spec in self._modules.values()
            if spec.available and value in spec.target_types
        ]

    def all_specs(self) -> list[ModuleSpec]:
        return list(self._modules.values())

    def names(self) -> list[str]:
        return list(self._modules)

    def clear(self) -> None:
        self._modules.clear()

    def __len__(self) -> int:
        return len(self._modules)


DEFAULT_REGISTRY = ModuleRegistry()


def register_module(
    *,
    name: str,
    label: str,
    description: str,
    target_types: Iterable[str | TargetType],
    timeout: float | None = None,
    options: Iterable[str] = (),
    available: bool = True,
    unstable: bool = False,
    unavailable_reason: str = "",
    registry: ModuleRegistry | None = None,
):
    """Decorador que registra una función `run(ctx) -> ModuleResult`."""

    def decorator(func: Callable[[ModuleContext], ModuleResult]):
        target = registry or DEFAULT_REGISTRY
        target.register(
            ModuleSpec(
                name=name,
                label=label,
                description=description,
                target_types=_target_values(target_types),
                runner=func,
                timeout=timeout,
                options=tuple(options),
                available=available,
                unstable=unstable,
                unavailable_reason=unavailable_reason,
            )
        )
        return func

    return decorator
