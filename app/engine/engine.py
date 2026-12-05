"""Motor de investigaciones: concurrencia, timeouts, cancelación y persistencia."""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass
from typing import Any

from ..core.config import Settings
from ..core.errors import CancelledError, ModuleTimeoutError, ValidationError
from ..core.results import ModuleResult, utc_now_iso
from ..database.repository import Repository
from ..security.net import SafeHTTPClient
from ..security.targets import Target, build_target
from .context import ModuleContext
from .events import EventHub
from .planner import plan_for, plan_for_modules, validate_mode
from .registry import ModuleRegistry

logger = logging.getLogger("engine")


@dataclass
class _RunState:
    name: str
    status: str = "queued"
    started_at: str | None = None
    started_monotonic: float | None = None
    deadline: float | None = None
    finalized: bool = False


def _safe_error(exc: BaseException) -> str:
    message = " ".join(str(exc).split())
    if len(message) > 500:
        message = message[:499] + "…"
    return message or exc.__class__.__name__


class InvestigationEngine:
    def __init__(
        self,
        registry: ModuleRegistry,
        repository: Repository,
        settings: Settings,
        *,
        hub: EventHub | None = None,
    ) -> None:
        self.registry = registry
        self.repository = repository
        self.settings = settings
        self.hub = hub or EventHub()
        self._active: dict[int, threading.Event] = {}
        self._lock = threading.Lock()

    def _redact_text(self, value: str) -> str:
        text = str(value)
        for secret in self.settings.redaction_values():
            text = text.replace(secret, "[REDACTED]")
        return text

    def _error_text(self, exc: BaseException) -> str:
        return self._redact_text(_safe_error(exc))

    # public
    def start(
        self,
        raw_target: str,
        mode: str = "fast",
        modules: list[str] | None = None,
        options: dict[str, Any] | None = None,
        target_type: str | None = None,
        include_dorks: bool = True,
    ) -> dict[str, Any]:
        target = build_target(raw_target, target_type)
        plan, rejected = self._build_plan(target, mode, modules, include_dorks)
        if not plan:
            raise ValidationError(
                "No hay módulos compatibles con este objetivo.",
                details={"rejected": rejected} if rejected else None,
            )

        stored_mode = "custom" if modules else validate_mode(mode)
        investigation_id = self.repository.create_investigation(
            target.value, target.type.value, stored_mode, plan
        )
        cancel = threading.Event()
        with self._lock:
            self._active[investigation_id] = cancel
        self.hub.channel(investigation_id)

        thread = threading.Thread(
            target=self._background,
            args=(investigation_id, target, plan, stored_mode, dict(options or {}), cancel),
            name=f"investigation-{investigation_id}",
            daemon=True,
        )
        thread.start()

        return {
            "id": investigation_id,
            "target": target.value,
            "target_type": target.type.value,
            "mode": stored_mode,
            "modules": plan,
            "rejected": rejected,
            "status": "queued",
        }

    def run_sync(
        self,
        raw_target: str,
        mode: str = "fast",
        modules: list[str] | None = None,
        options: dict[str, Any] | None = None,
        *,
        cancel: threading.Event | None = None,
        target_type: str | None = None,
        include_dorks: bool = True,
    ) -> dict[str, Any]:
        target = build_target(raw_target, target_type)
        plan, rejected = self._build_plan(target, mode, modules, include_dorks)
        if not plan:
            raise ValidationError(
                "No hay módulos compatibles con este objetivo.",
                details={"rejected": rejected} if rejected else None,
            )
        stored_mode = "custom" if modules else validate_mode(mode)
        investigation_id = self.repository.create_investigation(
            target.value, target.type.value, stored_mode, plan
        )
        cancel_event = cancel or threading.Event()
        with self._lock:
            self._active[investigation_id] = cancel_event
        self.hub.channel(investigation_id)
        try:
            self._execute(
                investigation_id,
                target,
                plan,
                stored_mode,
                dict(options or {}),
                cancel_event,
            )
        finally:
            with self._lock:
                self._active.pop(investigation_id, None)
        result = self.repository.get_investigation(investigation_id)
        assert result is not None
        if rejected:
            result["rejected"] = rejected
        return result

    def cancel(self, investigation_id: int) -> bool:
        with self._lock:
            event = self._active.get(investigation_id)
        if event is None:
            return False
        event.set()
        try:
            self.repository.request_cancel(investigation_id)
            self.hub.publish(
                investigation_id,
                "investigation.cancel_requested",
                {"message": "Cancelación solicitada."},
            )
        except Exception:
            logger.exception("No se pudo registrar la cancelación")
        return True

    def get(self, investigation_id: int) -> dict[str, Any] | None:
        return self.repository.get_investigation(investigation_id)

    def list(self, **filters) -> dict[str, Any]:
        return self.repository.list_investigations(**filters)

    def active_count(self) -> int:
        with self._lock:
            return len(self._active)

    def shutdown(self) -> None:
        with self._lock:
            events = list(self._active.values())
        for event in events:
            event.set()
        deadline = time.time() + 2.0
        while self.active_count() and time.time() < deadline:
            time.sleep(0.05)

    # plan
    def _build_plan(
        self,
        target: Target,
        mode: str,
        modules: list[str] | None,
        include_dorks: bool = True,
    ) -> tuple[list[str], list[dict[str, str]]]:
        if modules:
            return plan_for_modules(target, modules, self.registry)
        plan = plan_for(target, mode, self.registry)
        if include_dorks and "dorks" not in plan:
            spec = self.registry.get("dorks")
            if spec and target.type.value in spec.target_types:
                plan.append("dorks")
        return plan, []

    # execution
    def _background(
        self,
        investigation_id: int,
        target: Target,
        plan: list[str],
        mode: str,
        options: dict[str, Any],
        cancel: threading.Event,
    ) -> None:
        try:
            self._execute(investigation_id, target, plan, mode, options, cancel)
        except Exception as exc:  # noqa: BLE001 - límite del hilo
            logger.exception("La investigación %s falló", investigation_id)
            try:
                self.repository.finish_investigation(
                    investigation_id, "failed", error=self._error_text(exc)
                )
                self.hub.publish(
                    investigation_id,
                    "investigation.error",
                    {"error": self._error_text(exc)},
                )
                self.hub.close(investigation_id)
            except Exception:
                logger.exception("No se pudo cerrar la investigación fallida")
        finally:
            with self._lock:
                self._active.pop(investigation_id, None)

    def _execute(
        self,
        investigation_id: int,
        target: Target,
        plan: list[str],
        mode: str,
        options: dict[str, Any],
        cancel: threading.Event,
    ) -> None:
        started = time.monotonic()
        self.repository.start_investigation(investigation_id)
        self.hub.publish(
            investigation_id,
            "investigation.started",
            {
                "target": target.value,
                "target_type": target.type.value,
                "mode": mode,
                "modules": plan,
            },
        )

        runs: dict[str, _RunState] = {name: _RunState(name=name) for name in plan}
        state_lock = threading.Lock()
        active: set[str] = set()
        pending: list[str] = list(plan)
        client = SafeHTTPClient(self.settings)

        def finalize(name: str, result: ModuleResult) -> None:
            with state_lock:
                state = runs[name]
                if state.finalized:
                    return
                state.finalized = True
                state.status = result.status
                active.discard(name)
                if state.started_at:
                    result.started_at = state.started_at
                result.finished_at = utc_now_iso()
                if state.started_monotonic is not None:
                    result.duration_ms = max(
                        0, int((time.monotonic() - state.started_monotonic) * 1000)
                    )
                result.module = name
                result.target = target.value
                result.target_type = target.type.value
                result.warnings = [self._redact_text(item) for item in result.warnings]
                for error in result.errors:
                    error["message"] = self._redact_text(error.get("message", ""))
                payload = result.to_dict()
                try:
                    self.repository.complete_module(investigation_id, name, payload)
                except Exception:
                    logger.exception("No se pudo guardar el módulo %s", name)
                try:
                    self.hub.publish(
                        investigation_id,
                        "module.finished",
                        {"module": name, "status": result.status, "result": payload},
                    )
                except Exception:
                    logger.exception("No se pudo emitir el evento del módulo %s", name)

        def worker(name: str) -> None:
            state = runs[name]
            try:
                with state_lock:
                    if state.finalized or cancel.is_set():
                        return
                    state.status = "running"
                    state.started_at = utc_now_iso()
                    state.started_monotonic = time.monotonic()
                spec = self.registry.require(name)
                timeout = spec.timeout or self.settings.module_timeout
                with state_lock:
                    state.deadline = state.started_monotonic + timeout
                try:
                    self.repository.mark_module_started(investigation_id, name)
                except Exception:
                    logger.exception("No se pudo marcar el inicio de %s", name)
                self.hub.publish(
                    investigation_id,
                    "module.started",
                    {"module": name, "label": spec.label, "timeout": timeout},
                )

                context = ModuleContext(
                    target=target,
                    options=options,
                    settings=self.settings,
                    client=client,
                    logger=logging.getLogger(f"module.{name}"),
                    cancel=cancel,
                    deadline=state.deadline,
                )
                try:
                    result = spec.runner(context)
                    if not isinstance(result, ModuleResult):
                        raise TypeError("El módulo no devolvió un ModuleResult.")
                except CancelledError:
                    result = ModuleResult.cancelled(
                        module=name,
                        target=target.value,
                        target_type=target.type.value,
                        warnings=["Cancelado por el usuario."],
                    )
                except ModuleTimeoutError as exc:
                    result = ModuleResult.failure(
                        module=name,
                        target=target.value,
                        target_type=target.type.value,
                        code="module_timeout",
                        message=self._error_text(exc) or "Tiempo de espera agotado.",
                    )
                except Exception as exc:  # noqa: BLE001 - se informa al cliente
                    context.logger.exception("Módulo %s falló", name)
                    result = ModuleResult.failure(
                        module=name,
                        target=target.value,
                        target_type=target.type.value,
                        code="module_error",
                        message=self._error_text(exc),
                    )
                except BaseException as exc:  # noqa: BLE001 - el hilo no debe morir sin resultado
                    context.logger.exception("Módulo %s abortó de forma inesperada", name)
                    result = ModuleResult.failure(
                        module=name,
                        target=target.value,
                        target_type=target.type.value,
                        code="module_aborted",
                        message=self._error_text(exc),
                    )
                finalize(name, result)
            finally:
                with state_lock:
                    already_finalized = state.finalized
                if not already_finalized:
                    if cancel.is_set():
                        fallback = ModuleResult.cancelled(
                            module=name,
                            target=target.value,
                            target_type=target.type.value,
                            warnings=["Cancelado por el usuario."],
                        )
                    else:
                        fallback = ModuleResult.failure(
                            module=name,
                            target=target.value,
                            target_type=target.type.value,
                            code="module_aborted",
                            message="El módulo terminó sin producir un resultado.",
                        )
                    finalize(name, fallback)

        def launch(name: str) -> None:
            threading.Thread(
                target=worker,
                args=(name,),
                name=f"module-{name}",
                daemon=True,
            ).start()

        while True:
            if cancel.is_set():
                with state_lock:
                    pending_states = [
                        state for state in runs.values() if not state.finalized
                    ]
                for state in pending_states:
                    timed = ModuleResult.cancelled(
                        module=state.name,
                        target=target.value,
                        target_type=target.type.value,
                        warnings=["Cancelado por el usuario."],
                    )
                    finalize(state.name, timed)
                break

            to_launch: list[str] = []
            with state_lock:
                while pending and len(active) < max(1, self.settings.max_workers):
                    name = pending.pop(0)
                    if runs[name].finalized:
                        continue
                    active.add(name)
                    to_launch.append(name)
            for name in to_launch:
                launch(name)

            now = time.monotonic()
            expired: list[_RunState] = []
            with state_lock:
                for state in runs.values():
                    if (
                        not state.finalized
                        and state.deadline is not None
                        and now > state.deadline
                    ):
                        expired.append(state)
            for state in expired:
                timed = ModuleResult.failure(
                    module=state.name,
                    target=target.value,
                    target_type=target.type.value,
                    code="module_timeout",
                    message="El módulo superó el tiempo máximo de ejecución.",
                )
                finalize(state.name, timed)

            with state_lock:
                if not pending and not active:
                    break
            time.sleep(0.05)

        statuses = [state.status for state in runs.values()]
        if cancel.is_set() or (statuses and all(item == "cancelled" for item in statuses)):
            final_status = "cancelled"
        elif statuses and all(item == "error" for item in statuses):
            final_status = "failed"
        elif any(item in ("error", "cancelled") for item in statuses):
            final_status = "partial"
        else:
            final_status = "completed"

        duration_ms = int((time.monotonic() - started) * 1000)
        error = None
        if final_status == "failed":
            error = "Todos los módulos fallaron."
        self.repository.finish_investigation(
            investigation_id, final_status, duration_ms=duration_ms, error=error
        )
        self.hub.publish(
            investigation_id,
            "investigation.finished",
            {
                "status": final_status,
                "duration_ms": duration_ms,
                "modules": {state.name: state.status for state in runs.values()},
            },
        )
        self.hub.close(investigation_id)
