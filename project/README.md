# Multi-Tenant SaaS CRM Backend

Status: **Foundation phase complete.** No feature apps (auth, organizations,
contacts, etc.) have models/serializers/views yet — those are built one at a
time, each reviewed before moving on.

## What exists right now

```
config/
  settings/base.py, development.py, production.py
  urls.py, wsgi.py, asgi.py, celery.py
apps/
  common/
    context.py        # contextvars-based tenant context
    models/tenant.py   # TenantAwareModel, TenantManager, NoTenantContextError
    views.py           # TenantScopedAPIView / TenantScopedViewSet
    pagination.py
    exceptions.py       # custom DRF exception handler
  accounts/ organizations/ users/ contacts/ companies/ deals/
  activities/ notes/ tasks/ notifications/ audit/   # empty shells, apps.py only
docker-compose.yml, docker/Dockerfile
requirements/{base,dev,production}.txt
.github/workflows/ci.yml
pytest.ini
```

## Multi-Tenancy Architecture (the core decision)

**Shared database, shared schema, `organization_id` FK on every tenant-scoped
row**, with isolation enforced at the ORM layer rather than left to
convention.

### Why not schema-per-tenant or DB-per-tenant?
Those give stronger isolation but cost you migration fan-out, connection
routing complexity, and operational overhead that isn't justified for a
standard CRM at this stage. The org-FK model is the default for SaaS CRMs
at small/medium scale, and doesn't block a later migration to
schema-per-tenant for specific enterprise customers if that's ever needed.

### How isolation is enforced (so it's structural, not "remembered")
1. **`TenantAwareModel`** (`apps/common/models/tenant.py`) — abstract base
   with a required, indexed `organization` FK. Every tenant-scoped model
   (Contact, Company, Deal, Task, ...) inherits from this.
2. **`TenantManager`** — the model's default `objects` manager. Its
   `get_queryset()` filters by the organization in the current context, and
   **raises `NoTenantContextError` if no context is set** — there is no
   silent fallback to "all organizations." An unscoped `all_objects`
   manager exists separately, for admin/migrations only.
3. **Tenant context via `contextvars`, not thread-locals** — safe across
   async contexts, always resets when the context exits.
4. **Resolved in DRF's `initial()`, not Django middleware** — this is a
   correction I made while building: Django `MIDDLEWARE` runs before DRF
   authenticates the JWT (`request.user` on the DRF `Request` wrapper
   resolves lazily inside `APIView.dispatch`), so a middleware would only
   ever see `AnonymousUser`. `TenantScopedAPIView`/`TenantScopedViewSet`
   (`apps/common/views.py`) set the context in `initial()`, which runs
   after authentication — every feature viewset inherits from these
   instead of DRF's base classes directly.
5. **`organization` is never trusted from client input** — `perform_create`
   in `TenantContextMixin` always derives it server-side from the
   authenticated user's context, so a serializer can't be tricked into
   writing into another org via a spoofed field.

### Outstanding test
`apps/common/tests/test_tenant_isolation.py` has one test skipped —
`test_tenant_manager_raises_without_context` — pending a real
`TenantAwareModel` subclass. This gets enabled as soon as the Contacts (or
any tenant-scoped) model exists, and should be joined by a cross-tenant
leak test at that point (org A creates data, user authenticated as org B
queries and gets zero results / 404 on direct lookup).

## Next feature: Authentication

Per the spec, next up is user registration/login/logout/refresh/password
reset/email verification, using `AUTH_USER_MODEL = "accounts.User"`
(already pointed at in settings). I'll walk through the User model design
(including how it links to Organization, given "every user belongs to one
organization") before writing any code — let me know when you want to
proceed.
