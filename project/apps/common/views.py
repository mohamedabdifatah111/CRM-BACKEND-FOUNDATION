from rest_framework.generics import GenericAPIView
from rest_framework.viewsets import GenericViewSet

from apps.common.context import set_current_organization_id


class TenantContextMixin:
    """
    Resolves `request.user.organization_id` into the tenant contextvar
    AFTER DRF has authenticated the request.

    `initial()` is the correct hook: DRF's APIView.dispatch() calls
    perform_authentication() -> initial() -> the handler. By the time
    `initial()` runs, `request.user` is resolved (JWT verified), so this
    is the earliest point at which we reliably know the tenant.

    Every tenant-scoped view/viewset should inherit from
    TenantScopedAPIView or TenantScopedViewSet below rather than DRF's
    base classes directly — this is what makes org-scoping structural
    rather than a convention someone has to remember per view.
    """

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        organization_id = getattr(request.user, "organization_id", None)
        set_current_organization_id(organization_id)

    def get_queryset(self):
        # Cooperates with TenantManager: as long as the model's default
        # manager is TenantManager, super().get_queryset() is already
        # org-filtered once the context is set above. This override just
        # documents that guarantee at the view layer and is a safe place
        # for subclasses to add `.select_related()/.prefetch_related()`.
        return super().get_queryset()

    def perform_create(self, serializer):
        # Ensures organization is never taken from client-supplied input
        # (which would let a malicious/buggy client write into another
        # org). It is always derived server-side from the authenticated
        # user's context.
        from apps.common.context import get_current_organization_id

        serializer.save(organization_id=get_current_organization_id())


class TenantScopedAPIView(TenantContextMixin, GenericAPIView):
    pass


class TenantScopedViewSet(TenantContextMixin, GenericViewSet):
    pass
