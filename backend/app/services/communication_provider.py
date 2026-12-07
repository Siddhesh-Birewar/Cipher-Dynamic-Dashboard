"""Communication provider abstraction, honest UNAVAILABLE defaults, and HMAC helpers."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from dataclasses import dataclass
from typing import Literal

from app.core.config import Settings
from app.schemas.communication import (
    ChannelLiteral,
    CommunicationProviderStatusModel,
    DeliveryStatusLiteral,
)


@dataclass(frozen=True, slots=True)
class DispatchResult:
    delivery_status: DeliveryStatusLiteral
    delivery_mode_label: Literal["INTERNAL_PORTAL", "LOCAL_TEST_SIMULATED", "UNCONFIGURED"]
    is_simulated: bool
    provider_name: str
    provider_message_ref: str | None
    failure_reason: str | None


def verify_hmac_signature(
    *,
    secret: str | None,
    payload_bytes: bytes,
    provided_signature: str | None,
) -> tuple[bool, str]:
    """Verify SHA-256 HMAC signature header ('sha256=<hex>' or '<hex>') safely."""
    if not secret:
        return False, "SECRET_NOT_CONFIGURED"
    if not provided_signature:
        return False, "SIGNATURE_MISSING"
    cleaned = provided_signature.strip()
    if cleaned.lower().startswith("sha256="):
        cleaned = cleaned[7:]
    expected = hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()
    if not secrets.compare_digest(cleaned.lower(), expected.lower()):
        return False, "SIGNATURE_MISMATCH"
    return True, "VERIFIED"


class CommunicationProviderRouter:
    """Routes channel dispatch across Internal Portal, Local Test Simulator, or UNAVAILABLE."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def local_test_active(self) -> bool:
        return (
            self._settings.env in {"development", "test"}
            and self._settings.comm_provider_mode == "local_test"
        )

    def get_provider_statuses(self) -> list[CommunicationProviderStatusModel]:
        portal = CommunicationProviderStatusModel(
            channel="INTERNAL_PORTAL",
            available=True,
            mode="INTERNAL_PORTAL",
            is_simulated=False,
            provider_label="CIPHER Internal Portal Thread",
            reason=(
                "Always available for internal citizen portal threads "
                "(delivery pending integrated citizen portal authentication)."
            ),
        )
        if self.local_test_active:
            ext_mode: Literal["LOCAL_TEST_SIMULATOR", "UNCONFIGURED"] = "LOCAL_TEST_SIMULATOR"
            ext_avail = True
            ext_sim = True
            email_label = "LOCAL_TEST_SIMULATOR (Non-Production Email)"
            sms_label = "LOCAL_TEST_SIMULATOR (Non-Production SMS)"
            ext_reason = (
                "Development-only local simulator enabled via CIPHER_COMM_PROVIDER_MODE="
                "local_test. No real SMS or emails are sent; external DELIVERED state "
                "requires signed provider acknowledgment."
            )
        else:
            ext_mode = "UNCONFIGURED"
            ext_avail = False
            ext_sim = False
            email_label = "Unconfigured External Email Provider"
            sms_label = "Unconfigured External SMS Provider"
            ext_reason = (
                "External delivery disabled by default (CIPHER_COMM_EXTERNAL_DELIVERY_"
                "ENABLED=false, CIPHER_COMM_PROVIDER_MODE=disabled). Configure "
                "provider adapter or set CIPHER_COMM_PROVIDER_MODE=local_test in dev/test."
            )
        return [
            portal,
            CommunicationProviderStatusModel(
                channel="EMAIL",
                available=ext_avail,
                mode=ext_mode,
                is_simulated=ext_sim,
                provider_label=email_label,
                reason=ext_reason,
            ),
            CommunicationProviderStatusModel(
                channel="SMS",
                available=ext_avail,
                mode=ext_mode,
                is_simulated=ext_sim,
                provider_label=sms_label,
                reason=ext_reason,
            ),
        ]

    def dispatch(self, *, channel: ChannelLiteral, message_id: str) -> DispatchResult:
        if channel == "INTERNAL_PORTAL":
            return DispatchResult(
                delivery_status="SENT",
                delivery_mode_label="INTERNAL_PORTAL",
                is_simulated=False,
                provider_name="INTERNAL_PORTAL_INBOX",
                provider_message_ref=f"portal_{message_id}",
                failure_reason=None,
            )
        if self.local_test_active:
            # Never claim DELIVERED without signed provider acknowledgment
            return DispatchResult(
                delivery_status="QUEUED",
                delivery_mode_label="LOCAL_TEST_SIMULATED",
                is_simulated=True,
                provider_name="LOCAL_TEST_SIMULATOR",
                provider_message_ref=f"sim_{channel.lower()}_{uuid.uuid4().hex[:12]}",
                failure_reason=None,
            )
        return DispatchResult(
            delivery_status="UNAVAILABLE",
            delivery_mode_label="UNCONFIGURED",
            is_simulated=False,
            provider_name=f"UNCONFIGURED_{channel}",
            provider_message_ref=None,
            failure_reason=(
                f"{channel} provider is not configured (external delivery disabled)."
            ),
        )
