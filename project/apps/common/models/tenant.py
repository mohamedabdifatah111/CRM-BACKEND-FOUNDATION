from django.db import models

from apps.common.context import get_current_organization_id
from apps.common.models.base import TimeStampedModel


class NoTenantContextError(Exception):
    """
    Raised when tenant-scoped data is queried without an organization
    context set. This is intentional and should never be silently caught —
    it means either:
      1. A view isn't using TenantScopedAPIView / TenantScopedViewSet, or
      2. Code outside the request cycle (a shell, script, management
         command, Celery task) is querying tenant data without wrapping
         itself in `with organization_context(org_id): ...`.

    Failing loudly here is the whole point: it converts a silent
    cross-tenant data leak into an immediate, obvious exception.
    """


class TenantManager(models.Manager):
    """
    Default manager for tenant-scoped models. `get_queryset()` ALWAYS
    filters by the organization in the current context — there is no way
    to call `Contact.objects.all()` and get every organization's contacts
    by accident. If you genuinely need unscoped access (e.g. a Django
    admin superuser view, or a data migration), use the model's
    `all_objects` manager explicitly and be able to justify why.
    """

    def get_queryset(self):
        organization_id = get_current_organization_id()
        if organization_id is None:
            raise NoTenantContextError(
                f"Attempted to query {self.model.__name__} without an "
                "organization context set. Use TenantScopedAPIView, or "
                "wrap this code in `with organization_context(org_id):`."
            )
        return super().get_queryset().filter(organization_id=organization_id)


class TenantAwareModel(TimeStampedModel):
    """
    Abstract base for every model that belongs to an organization
    (Contact, Company, Deal, Task, Activity, Note, ...).

    `organization` is a required FK, indexed, and included as the leading
    column in any composite index we add later (Postgres uses the leading
    column of a multi-column index efficiently for org-scoped queries,
    which is the overwhelming majority of our query pattern).

    Two managers are exposed:
      - `objects`     -> TenantManager, always org-filtered. Use this
                         everywhere in views/services/serializers.
      - `all_objects` -> unscoped, raw Manager. Only for admin, data
                         migrations, and cross-tenant reporting/audit
                         tooling that has its own explicit authorization.
    """

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="%(class)ss",
        db_index=True,
    )

    objects = TenantManager()
    all_objects = models.Manager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        # Defense in depth: if organization_id wasn't explicitly set,
        # fall back to the current request context rather than allowing a
        # NULL / wrong-tenant row to be written by mistake.
        if not self.organization_id:
            from apps.common.context import get_current_organization_id

            organization_id = get_current_organization_id()
            if organization_id is not None:
                self.organization_id = organization_id
        super().save(*args, **kwargs)
