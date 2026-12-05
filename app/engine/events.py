"""Bus de eventos por investigación (base para SSE y polling)."""

from __future__ import annotations

import queue
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any

from ..core.results import utc_now_iso


@dataclass
class Event:
    seq: int
    type: str
    investigation_id: int
    ts: str
    payload: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "seq": self.seq,
            "type": self.type,
            "investigation_id": self.investigation_id,
            "ts": self.ts,
            "payload": self.payload,
        }


class InvestigationChannel:
    def __init__(self, investigation_id: int, max_events: int = 1000) -> None:
        self.investigation_id = investigation_id
        self._events: deque[Event] = deque(maxlen=max_events)
        self._subscribers: list[queue.Queue] = []
        self._lock = threading.Lock()
        self._closed = False
        self._closed_at: float | None = None
        self._last_event = time.monotonic()
        self._seq = 0

    def publish(self, event_type: str, payload: dict[str, Any] | None = None) -> Event:
        with self._lock:
            self._seq += 1
            self._last_event = time.monotonic()
            event = Event(
                seq=self._seq,
                type=event_type,
                investigation_id=self.investigation_id,
                ts=utc_now_iso(),
                payload=payload or {},
            )
            self._events.append(event)
            if self._closed:
                return event
            dead: list[queue.Queue] = []
            for subscriber in self._subscribers:
                try:
                    subscriber.put_nowait(event)
                except queue.Full:
                    dead.append(subscriber)
            for subscriber in dead:
                try:
                    self._subscribers.remove(subscriber)
                except ValueError:
                    pass
            return event

    def subscribe(self) -> tuple[list[Event], queue.Queue]:
        with self._lock:
            backlog = list(self._events)
            subscriber: queue.Queue = queue.Queue(maxsize=500)
            if self._closed:
                subscriber.put_nowait(None)
            else:
                self._subscribers.append(subscriber)
            return backlog, subscriber

    def unsubscribe(self, subscriber: queue.Queue) -> None:
        with self._lock:
            try:
                self._subscribers.remove(subscriber)
            except ValueError:
                pass

    def is_subscribed(self, subscriber: queue.Queue) -> bool:
        with self._lock:
            return subscriber in self._subscribers

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            self._closed_at = time.monotonic()
            for subscriber in self._subscribers:
                try:
                    subscriber.put_nowait(None)
                except queue.Full:
                    pass
            self._subscribers.clear()

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def idle_seconds(self) -> float:
        reference = self._closed_at if self._closed_at is not None else self._last_event
        return max(0.0, time.monotonic() - reference)
    def snapshot(self) -> list[Event]:
        with self._lock:
            return list(self._events)


class EventHub:
    def __init__(self) -> None:
        self._channels: dict[int, InvestigationChannel] = {}
        self._lock = threading.Lock()

    def channel(self, investigation_id: int) -> InvestigationChannel:
        with self._lock:
            channel = self._channels.get(investigation_id)
            if channel is None:
                channel = InvestigationChannel(investigation_id)
                self._channels[investigation_id] = channel
            return channel

    def publish(
        self, investigation_id: int, event_type: str, payload: dict[str, Any] | None = None
    ) -> Event:
        return self.channel(investigation_id).publish(event_type, payload)

    def subscribe(self, investigation_id: int) -> tuple[list[Event], queue.Queue]:
        return self.channel(investigation_id).subscribe()

    def close(self, investigation_id: int) -> None:
        self.channel(investigation_id).close()

    def drop(self, investigation_id: int) -> None:
        with self._lock:
            self._channels.pop(investigation_id, None)

    def prune(self, *, max_age: float = 900.0, max_channels: int = 200) -> int:
        """Elimina canales cerrados y antiguos para acotar memoria."""
        removed = 0
        with self._lock:
            candidates = [
                (investigation_id, channel)
                for investigation_id, channel in self._channels.items()
                if channel.closed and channel.idle_seconds > max_age
            ]
            for investigation_id, _ in candidates:
                self._channels.pop(investigation_id, None)
                removed += 1
            if len(self._channels) > max_channels:
                closed = sorted(
                    (
                        (channel.idle_seconds, investigation_id)
                        for investigation_id, channel in self._channels.items()
                        if channel.closed
                    ),
                    reverse=True,
                )
                for _, investigation_id in closed[: len(self._channels) - max_channels]:
                    self._channels.pop(investigation_id, None)
                    removed += 1
        return removed
