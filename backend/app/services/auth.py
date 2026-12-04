import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol

from app.core.config import Settings
from app.core.errors import AppError
from app.core.personas import get_persona_definition, list_active_persona_definitions
from app.schemas.auth import AdministratorIdentity, DevelopmentPersonaOption


@dataclass(slots=True)
class SessionRecord:
    """Server-side authenticated administrator session."""

    session_id: str
    csrf_token: str
    identity: AdministratorIdentity
    issued_at: datetime
    expires_at: datetime


class AuthService(Protocol):
    """Auth provider boundary separating dev persona auth from future production auth."""

    def list_personas(self) -> list[DevelopmentPersonaOption]:
        """List fictional development personas (dev/test only)."""
        ...

    def login(self, persona_id: str) -> SessionRecord:
        """Authenticate and issue an isolated server-side session."""
        ...

    def resolve_session_with_reason(
        self, session_id: str | None
    ) -> tuple[SessionRecord | None, str | None]:
        """Resolve an active session or return the denial reason code."""
        ...

    def logout(self, session_id: str | None) -> bool:
        """Invalidate the server-side session."""
        ...


class DevSessionStore:
    """In-memory server-authoritative session store for development/test mode."""

    def __init__(
        self,
        *,
        ttl_seconds: int = 3600,
        now_fn: Callable[[], datetime] | None = None,
    ) -> None:
        self._ttl_seconds = ttl_seconds
        self._now_fn = now_fn or (lambda: datetime.now(UTC))
        self._sessions: dict[str, SessionRecord] = {}

    def create_session(self, identity: AdministratorIdentity) -> SessionRecord:
        now = self._now_fn()
        record = SessionRecord(
            session_id=secrets.token_urlsafe(32),
            csrf_token=secrets.token_urlsafe(32),
            identity=identity,
            issued_at=now,
            expires_at=now + timedelta(seconds=self._ttl_seconds),
        )
        self._sessions[record.session_id] = record
        return record

    def resolve(self, session_id: str | None) -> tuple[SessionRecord | None, str | None]:
        if not session_id:
            return None, "AUTHENTICATION_REQUIRED"
        record = self._sessions.get(session_id)
        if record is None:
            return None, "AUTHENTICATION_REQUIRED"
        if self._now_fn() >= record.expires_at:
            self._sessions.pop(session_id, None)
            return None, "SESSION_EXPIRED"
        return record, None

    def revoke(self, session_id: str | None) -> bool:
        if not session_id:
            return False
        return self._sessions.pop(session_id, None) is not None


class DevCookieAuthService:
    """Isolated cookie+CSRF development authentication provider (dev/test only)."""

    def __init__(self, settings: Settings, store: DevSessionStore | None = None) -> None:
        self._settings = settings
        self.store = store or DevSessionStore(ttl_seconds=settings.session_ttl_seconds)

    def _ensure_dev_allowed(self) -> None:
        if not self._settings.dev_auth_enabled:
            raise AppError(
                status_code=403,
                code="DEV_AUTH_DISABLED",
                title="Development Authentication Disabled",
                message="Development authentication is strictly disabled in this environment.",
            )

    def list_personas(self) -> list[DevelopmentPersonaOption]:
        self._ensure_dev_allowed()
        return [persona.to_option() for persona in list_active_persona_definitions()]

    def login(self, persona_id: str) -> SessionRecord:
        self._ensure_dev_allowed()
        persona = get_persona_definition(persona_id)
        if persona is None:
            raise AppError(
                status_code=400,
                code="INVALID_PERSONA",
                title="Unknown Development Persona",
                message="Requested development persona does not exist.",
            )
        if not persona.is_active:
            raise AppError(
                status_code=403,
                code="ACCOUNT_INACTIVE",
                title="Account Inactive",
                message="This development persona is deactivated and cannot sign in.",
            )
        return self.store.create_session(persona.to_identity())

    def resolve_session_with_reason(
        self, session_id: str | None
    ) -> tuple[SessionRecord | None, str | None]:
        if not self._settings.dev_auth_enabled:
            return None, "DEV_AUTH_DISABLED"
        return self.store.resolve(session_id)

    def logout(self, session_id: str | None) -> bool:
        return self.store.revoke(session_id)


class ProductionAuthUnavailableService:
    """Fail-closed auth service active outside development/test until D05+ SSO/JWT lands."""

    def list_personas(self) -> list[DevelopmentPersonaOption]:
        raise AppError(
            status_code=404,
            code="DEV_AUTH_DISABLED",
            title="Development Personas Unavailable",
            message=(
                "Development personas are disabled outside development and test environments."
            ),
        )

    def login(self, persona_id: str) -> SessionRecord:
        raise AppError(
            status_code=403,
            code="DEV_AUTH_DISABLED",
            title="Development Authentication Disabled",
            message=(
                "Development persona sign-in is disabled in staging and production "
                "environments."
            ),
        )

    def resolve_session_with_reason(
        self, session_id: str | None
    ) -> tuple[SessionRecord | None, str | None]:
        return None, "AUTHENTICATION_REQUIRED"

    def logout(self, session_id: str | None) -> bool:
        return False


def create_auth_service(settings: Settings) -> AuthService:
    """Instantiate the isolated auth provider matching validated runtime settings."""
    if settings.dev_auth_enabled:
        return DevCookieAuthService(settings=settings)
    return ProductionAuthUnavailableService()
