"""
These tests exercise the tenant-isolation primitives in isolation, without
depending on any concrete model yet (Organization/Contact don't exist until
their respective features are built). Once Organizations exists, add an
integration-level test here using a real TenantAwareModel subclass that
asserts: querying org A's data while scoped to org B returns nothing.
"""
import pytest

from apps.common.context import (
    get_current_organization_id,
    organization_context,
    set_current_organization_id,
)


def test_context_defaults_to_none():
    assert get_current_organization_id() is None


def test_organization_context_sets_and_resets():
    assert get_current_organization_id() is None
    with organization_context(42):
        assert get_current_organization_id() == 42
    assert get_current_organization_id() is None


def test_nested_organization_context_restores_outer_value():
    with organization_context(1):
        with organization_context(2):
            assert get_current_organization_id() == 2
        assert get_current_organization_id() == 1
    assert get_current_organization_id() is None


def test_set_current_organization_id_directly():
    set_current_organization_id(7)
    assert get_current_organization_id() == 7
    set_current_organization_id(None)
    assert get_current_organization_id() is None


@pytest.mark.django_db
def test_tenant_manager_raises_without_context():
    """
    A TenantAwareModel subclass queried with no organization context set
    must raise NoTenantContextError rather than silently returning
    unscoped (potentially cross-tenant) data. Enable once a concrete
    TenantAwareModel subclass exists (e.g. apps.contacts.Contact).
    """
    pytest.skip("Enable once the first TenantAwareModel subclass exists (Contacts feature).")
