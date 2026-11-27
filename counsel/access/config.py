"""Access and payment configuration for Counsel surfaces."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

SANDBOX_GATEWAY = "https://openapi-sandbox.dl.alipaydev.com/gateway.do"
PRODUCTION_GATEWAY = "https://openapi.alipay.com/gateway.do"
SANDBOX_SERVICE_ID = "api_mock_service_id"


@dataclass(frozen=True)
class AipayConfig:
    """Retained A2M paywall configuration value object."""

    enabled: bool
    app_id: str
    private_key: str
    alipay_public_key: str
    gateway: str
    seller_id: str
    service_id: str
    amount: str
    goods_name: str
    seller_name: str
    paid_tools: frozenset[str]
    db_path: str

    @property
    def is_exact_sandbox(self) -> bool:
        return self.gateway == SANDBOX_GATEWAY and self.service_id == SANDBOX_SERVICE_ID


def normalize_amount(value: str) -> str | None:
    """Normalize an AI A2M amount to a positive two-decimal CNY string."""
    text = str(value or "").strip()
    try:
        amount = Decimal(text)
    except (InvalidOperation, ValueError):
        return None
    if amount <= 0 or amount.as_tuple().exponent < -2:
        return None
    return f"{amount:.2f}"
