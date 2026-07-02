"""
Request-scoped tenant context.

We use `contextvars.ContextVar` rather than a thread-local because:
- It's copy-safe across `asyncio` tasks, which matters if any part of the
  stack (e.g. Django async views, or Celery's async-capable workers) ever
  runs concurrently within a process.
- It's automatically reset when the context exits, so there's no risk of a
  stale organization leaking into the next request handled by the same
  worker thread (a real bug class with naive thread-locals under
  connection/thread pooling).
"""
from __future__ import annotations

from contextvars import ContextVar
from typing import Optional

_current_organization_id: ContextVar[Optional[int]] = ContextVar(
    "current_organization_id", default=None
)


def set_current_organization_id(organization_id: Optional[int]) -> None:
    _current_organization_id.set(organization_id)


def get_current_organization_id() -> Optional[int]:
    return _current_organization_id.get()


class organization_context:
    """
    Context manager for explicitly scoping code (e.g. management commands,
    Celery tasks) to a given organization, outside of the request cycle.

    Usage:
        with organization_context(org.id):
            Contact.tenant_objects.all()  # scoped to org
    """

    def __init__(self, organization_id: Optional[int]):
        self.organization_id = organization_id
        self._token = None

    def __enter__(self):
        self._token = _current_organization_id.set(self.organization_id)
        return self

    def __exit__(self, *exc):
        _current_organization_id.reset(self._token)
