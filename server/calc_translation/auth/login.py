"""Resolve the login providers configured for an organization's domain."""

import logging

from sqlalchemy import select

from calc_translation.storage.database.db import AsyncSessionLocal
from calc_translation.storage.database.models.tenants import TenantAuthConfig, TenantDomain

logger = logging.getLogger(__name__)


class DomainNotConfigured(Exception):
    """The domain has no matching tenant login configuration."""


class PinnedProviderUnavailable(Exception):
    """The domain's pinned provider is missing credentials."""

    def __init__(self, provider: str):
        super().__init__(provider)
        self.provider = provider


async def providers_for_domain(domain: str) -> list[str]:
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(
                TenantAuthConfig.provider_type,
                TenantDomain.provider_type.label("pinned_provider"),
            )
            .join(TenantAuthConfig, TenantAuthConfig.tenant_id == TenantDomain.tenant_id)
            .where(TenantDomain.domain == domain)
        )
        rows = result.all()

    if not rows:
        logger.warning("Login attempt for unconfigured domain: %s", domain)
        raise DomainNotConfigured

    pinned_provider = rows[0].pinned_provider
    configured_providers = list({row.provider_type for row in rows})
    if not pinned_provider:
        return configured_providers

    logger.info("Domain %s is pinned to provider: %s", domain, pinned_provider)
    if pinned_provider not in configured_providers:
        logger.error("Domain %s is pinned to %s, but that provider is not configured.", domain, pinned_provider)
        raise PinnedProviderUnavailable(pinned_provider)

    return [pinned_provider]
