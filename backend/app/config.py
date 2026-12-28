import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

from app.csrf import format_origin, parse_origin

POSTGRES_DRIVER = "postgresql+psycopg"

BACKEND_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BACKEND_DIR / ".env"

MIN_JWT_SECRET_LENGTH = 32
MIN_INTEGRITY_SECRET_BYTES = 32
LOCAL_HTTP_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
SESSION_COOKIE_NAME = "auction_session"
SECURE_SESSION_COOKIE_NAME = f"__Host-{SESSION_COOKIE_NAME}"


def normalize_database_url(url: str) -> str:
    """Normaliza para o dialect psycopg 3, por componentes da URL.

    Aceita `postgresql` (formato do Render) e `postgresql+psycopg`; qualquer
    outro driver é recusado. A mensagem de erro nunca inclui a URL.
    """
    try:
        parsed = make_url(url)
    except Exception:
        raise ValueError("database URL is not a valid SQLAlchemy URL") from None
    if parsed.drivername == "postgresql":
        parsed = parsed.set(drivername=POSTGRES_DRIVER)
    elif parsed.drivername != POSTGRES_DRIVER:
        raise ValueError(
            f"unsupported database driver {parsed.drivername!r}; "
            "use postgresql:// or postgresql+psycopg://"
        )
    return parsed.render_as_string(hide_password=False)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        extra="ignore",
        hide_input_in_errors=True,
    )

    database_url: SecretStr
    test_database_url: SecretStr | None = None

    @field_validator("database_url", "test_database_url", mode="before")
    @classmethod
    def _normalize_url(cls, value: object) -> object:
        if isinstance(value, str):
            return normalize_database_url(value)
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # database_url vem do ambiente


class SpaSettings(BaseSettings):
    """Onde está o build da SPA. Separado de `Settings` para que importar a
    aplicação não exija `DATABASE_URL`."""

    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    spa_dist_dir: Path | None = None

    @field_validator("spa_dist_dir")
    @classmethod
    def _relative_to_backend_dir(cls, value: Path | None) -> Path | None:
        # Caminho relativo vale a partir de backend/, nunca do cwd do processo.
        if value is not None and not value.is_absolute():
            return BACKEND_DIR / value
        return value


@lru_cache
def get_spa_settings() -> SpaSettings:
    return SpaSettings()


class OriginSettings(BaseSettings):
    """A origem pública que aceita escritas (AD-29, Story 2.1 P3). Separado de
    `Settings` para que importar a aplicação não exija `DATABASE_URL`."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE, extra="ignore", hide_input_in_errors=True
    )

    app_origin: str

    @field_validator("app_origin")
    @classmethod
    def _canonical_origin(cls, value: str) -> str:
        origin = parse_origin(value) if value == value.strip() else None
        if origin is None:
            raise ValueError(
                "APP_ORIGIN must be scheme://host[:port] (http or https), "
                "with no path, query, fragment or credentials"
            )
        return format_origin(origin)


@lru_cache
def get_origin_settings() -> OriginSettings:
    return OriginSettings()  # type: ignore[call-arg]  # app_origin vem do ambiente


class AuthSettings(BaseSettings):
    """O segredo do JWT (Story 2.2, P1). Separado de `Settings` para que importar
    a aplicação não exija `DATABASE_URL`. O valor nunca aparece em erro, log ou
    resposta."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE, extra="ignore", hide_input_in_errors=True
    )

    jwt_secret: SecretStr

    @field_validator("jwt_secret")
    @classmethod
    def _long_enough(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < MIN_JWT_SECRET_LENGTH:
            raise ValueError(
                f"JWT_SECRET must have at least {MIN_JWT_SECRET_LENGTH} characters"
            )
        return value


@lru_cache
def get_auth_settings() -> AuthSettings:
    return AuthSettings()  # type: ignore[call-arg]  # jwt_secret vem do ambiente


def _at_least_32_utf8_bytes(name: str, value: SecretStr) -> SecretStr:
    """Tamanho em bytes UTF-8, não em caracteres. A mensagem nunca leva o valor, nem a
    posição ou o caractere de um surrogate que o ambiente tenha entregue."""
    try:
        size = len(value.get_secret_value().encode("utf-8"))
    except UnicodeEncodeError:
        raise ValueError(f"{name} must be valid UTF-8 text") from None
    if size < MIN_INTEGRITY_SECRET_BYTES:
        raise ValueError(
            f"{name} must have at least {MIN_INTEGRITY_SECRET_BYTES} bytes in UTF-8"
        )
    return value


class AuditSettings(BaseSettings):
    """O segredo da âncora HMAC (Story 3.4, P4, P5). O seed só precisa deste, então ele
    fica separado de `IntegritySettings`. O valor nunca aparece em erro, log ou
    resposta."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE, extra="ignore", hide_input_in_errors=True
    )

    audit_hmac_secret: SecretStr
    audit_hmac_keys: SecretStr | None = None
    audit_active_key_id: str = "legacy"

    @field_validator("audit_hmac_secret")
    @classmethod
    def _audit_long_enough(cls, value: SecretStr) -> SecretStr:
        return _at_least_32_utf8_bytes("AUDIT_HMAC_SECRET", value)


class IntegritySettings(AuditSettings):
    """Os dois segredos de integridade, validados em `create_app` (Story 3.4, P5)."""

    pseudonym_secret: SecretStr
    # Optional JSON objects map stable key IDs to retained secrets. The original
    # environment variables always identify the legacy key.
    pseudonym_keys: SecretStr | None = None
    pseudonym_active_key_id: str = "legacy"

    @field_validator("pseudonym_secret")
    @classmethod
    def _pseudonym_long_enough(cls, value: SecretStr) -> SecretStr:
        return _at_least_32_utf8_bytes("PSEUDONYM_SECRET", value)

    @model_validator(mode="after")
    def _distinct(self) -> "IntegritySettings":
        audit = self.audit_hmac_secret.get_secret_value().encode("utf-8")
        pseudonym = self.pseudonym_secret.get_secret_value().encode("utf-8")
        if audit == pseudonym:
            raise ValueError("AUDIT_HMAC_SECRET and PSEUDONYM_SECRET must be different")
        return self


@lru_cache
def get_audit_settings() -> AuditSettings:
    return AuditSettings()  # type: ignore[call-arg]  # audit_hmac_secret vem do ambiente


@lru_cache
def get_integrity_settings() -> IntegritySettings:
    return IntegritySettings()  # type: ignore[call-arg]  # segredos vêm do ambiente


@dataclass(frozen=True)
class IntegrityConfig:
    """Os segredos de integridade em `bytes`, montados uma vez em `create_app()`.
    `repr=False`: um log do objeto nunca mostra o segredo."""

    audit_hmac_secret: bytes = field(repr=False)
    pseudonym_secret: bytes = field(repr=False)
    audit_keys: tuple[tuple[str, bytes], ...] = field(default=(), repr=False)
    pseudonym_keys: tuple[tuple[str, bytes], ...] = field(default=(), repr=False)
    audit_active_key_id: str = "legacy"
    pseudonym_active_key_id: str = "legacy"

    def audit_key(self, key_id: str | None) -> bytes:
        if key_id in (None, "legacy"):
            return self.audit_hmac_secret
        for identifier, key in self.audit_keys:
            if identifier == key_id:
                return key
        raise ValueError("unknown audit key identifier")

    @property
    def audit_signing_key(self) -> bytes:
        return self.audit_key(self.audit_active_key_id)

    @property
    def audit_key_ids(self) -> tuple[str, ...]:
        return ("legacy", *(identifier for identifier, _ in self.audit_keys))

    @property
    def pseudonym_key_ids(self) -> tuple[str, ...]:
        return ("legacy", *(identifier for identifier, _ in self.pseudonym_keys))

    def pseudonym_key(self, key_id: str) -> bytes:
        if key_id == "legacy":
            return self.pseudonym_secret
        for identifier, key in self.pseudonym_keys:
            if identifier == key_id:
                return key
        raise ValueError("unknown pseudonym key identifier")


KEY_ID = re.compile(r"[a-z][a-z0-9_-]{0,31}")
MAX_RETAINED_KEYS = 7


def _key_ring(
    raw: SecretStr | None, active: str, name: str
) -> tuple[tuple[str, bytes], ...]:
    # Never include input or parser errors in exceptions.
    def unique_ids(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError
        return result

    try:
        values = (
            json.loads(raw.get_secret_value(), object_pairs_hook=unique_ids)
            if raw is not None
            else {}
        )
        if not isinstance(values, dict) or len(values) > MAX_RETAINED_KEYS:
            raise ValueError
        keys = []
        for identifier, value in values.items():
            if (
                not isinstance(identifier, str)
                or not KEY_ID.fullmatch(identifier)
                or identifier == "legacy"
                or not isinstance(value, str)
                or len(value.encode("utf-8")) < MIN_INTEGRITY_SECRET_BYTES
            ):
                raise ValueError
            keys.append((identifier, value.encode("utf-8")))
        if not KEY_ID.fullmatch(active) or active not in {"legacy", *values}:
            raise ValueError
        return tuple(sorted(keys))
    except (ValueError, TypeError, UnicodeError):
        raise ValueError(f"invalid {name} key configuration") from None


def audit_signing_key(settings: AuditSettings) -> tuple[str, bytes]:
    """Resolve the seed's signing key without requiring unrelated settings."""
    legacy = settings.audit_hmac_secret.get_secret_value().encode("utf-8")
    keys = _key_ring(settings.audit_hmac_keys, settings.audit_active_key_id, "audit")
    if len({legacy, *(key for _, key in keys)}) != len(keys) + 1:
        raise ValueError("cryptographic secrets must be distinct")
    return settings.audit_active_key_id, dict(keys).get(
        settings.audit_active_key_id, legacy
    )


def integrity_config(
    settings: IntegritySettings, jwt_secret: SecretStr
) -> IntegrityConfig:
    audit = settings.audit_hmac_secret.get_secret_value().encode("utf-8")
    pseudonym = settings.pseudonym_secret.get_secret_value().encode("utf-8")
    jwt = jwt_secret.get_secret_value().encode("utf-8")
    audit_keys = _key_ring(
        settings.audit_hmac_keys, settings.audit_active_key_id, "audit"
    )
    pseudonym_keys = _key_ring(
        settings.pseudonym_keys, settings.pseudonym_active_key_id, "pseudonym"
    )
    if jwt in (audit, pseudonym):
        raise ValueError(
            "AUDIT_HMAC_SECRET and PSEUDONYM_SECRET must differ from JWT_SECRET"
        )
    all_keys = [
        jwt,
        audit,
        pseudonym,
        *(key for _, key in audit_keys),
        *(key for _, key in pseudonym_keys),
    ]
    if len(set(all_keys)) != len(all_keys):
        raise ValueError("cryptographic secrets must be distinct")
    return IntegrityConfig(
        audit,
        pseudonym,
        audit_keys,
        pseudonym_keys,
        settings.audit_active_key_id,
        settings.pseudonym_active_key_id,
    )


@dataclass(frozen=True)
class SessionConfig:
    """Tudo o que a sessão precisa, montado uma vez em `create_app()`."""

    jwt_secret: SecretStr
    cookie_name: str
    cookie_secure: bool


def session_cookie_for_origin(canonical_origin: str) -> tuple[str, bool]:
    """Nome e `Secure` do cookie de sessão, derivados só da `APP_ORIGIN` (P4).

    `https` usa `__Host-` com `Secure`; `http` só vale para localhost, 127.0.0.1 ou
    ::1, sem `Secure`. Outro host em `http` é recusado, sem ecoar a origem.
    """
    origin = parse_origin(canonical_origin)
    if origin is None:
        raise ValueError("APP_ORIGIN must be scheme://host[:port]")
    scheme, host, _ = origin
    if scheme == "https":
        return SECURE_SESSION_COOKIE_NAME, True
    if host in LOCAL_HTTP_HOSTS:
        return SESSION_COOKIE_NAME, False
    raise ValueError(
        "APP_ORIGIN must use https unless the host is localhost, 127.0.0.1 or ::1"
    )
