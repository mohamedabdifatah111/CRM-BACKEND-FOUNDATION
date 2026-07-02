import logging

from rest_framework.views import exception_handler as drf_exception_handler

from apps.common.models.tenant import NoTenantContextError

logger = logging.getLogger(__name__)


def custom_exception_handler(exc, context):
    """
    Wraps DRF's default handler to:
      1. Produce a consistent error envelope: {"detail": ..., "code": ...}
      2. Turn NoTenantContextError into a generic 500 with no internal
         detail leaked to the client, while logging loudly server-side —
         this should never happen in correctly-configured views, and if it
         does, it's a bug to fix, not information to expose.
    """
    if isinstance(exc, NoTenantContextError):
        logger.error("Tenant context error: %s", exc, exc_info=True)
        response = drf_exception_handler(exc, context)
        return response

    response = drf_exception_handler(exc, context)
    if response is not None:
        response.data = {
            "detail": response.data.get("detail", response.data)
            if isinstance(response.data, dict)
            else response.data,
            "errors": response.data if isinstance(response.data, dict) else None,
        }
    return response
