"""Authenticated real-time collaboration event broker (SSE + polling fallback).

Database state remains the authoritative source of truth. Events carry revision
numbers so reconnecting clients can recover missed updates via Last-Event-ID or since_rev.
"""

import asyncio
import json
import threading
from collections import defaultdict
from dataclasses import dataclass
from typing import Any


@dataclass(eq=False)
class Subscriber:
    loop: asyncio.AbstractEventLoop
    queue: asyncio.Queue


class ProjectEventBroker:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subs: dict[str, set[Subscriber]] = defaultdict(set)

    def subscribe(self, project_id: str) -> Subscriber:
        loop = asyncio.get_running_loop()
        sub = Subscriber(loop=loop, queue=asyncio.Queue(maxsize=64))
        with self._lock:
            self._subs[project_id].add(sub)
        return sub

    def unsubscribe(self, project_id: str, sub: Subscriber) -> None:
        with self._lock:
            subs = self._subs.get(project_id)
            if subs:
                subs.discard(sub)
                if not subs:
                    self._subs.pop(project_id, None)

    def publish(self, project_id: str, event_type: str, rev: int, payload: dict[str, Any]) -> None:
        message = dict(event=event_type, rev=rev, data=payload)
        with self._lock:
            targets = list(self._subs.get(project_id, ()))
        for sub in targets:
            try:
                sub.loop.call_soon_threadsafe(_enqueue_latest, sub.queue, message)
            except RuntimeError:
                self.unsubscribe(project_id, sub)


def _enqueue_latest(q: asyncio.Queue, item: dict[str, Any]) -> None:
    if q.full():
        try:
            q.get_nowait()
        except asyncio.QueueEmpty:
            pass
    try:
        q.put_nowait(item)
    except asyncio.QueueFull:
        pass


def format_sse(event: str, rev: int, data: dict[str, Any]) -> str:
    return f"id: {rev}\nevent: {event}\ndata: {json.dumps(data)}\n\n"


broker = ProjectEventBroker()
