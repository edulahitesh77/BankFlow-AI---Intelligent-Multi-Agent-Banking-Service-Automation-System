"""
BankFlow AI - Application Configuration
Loads configuration from environment variables and .env file.
Credentials and secrets are kept secure and never exposed.
"""

from functools import lru_cache
import os
from typing import List, Union
from urllib.parse import quote
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url


class Settings(BaseSettings):
    """Application settings with environment variable support."""

    # Application metadata
    APP_NAME: str = "BankFlow AI"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    ENVIRONMENT: str = "development"
    BANKFLOW_SHARED_ROLE: str = ""

    # Database parameters
    DB_HOST: str = "localhost"
    DB_PORT: int = 5432
    DB_USER: str = "postgres"
    DB_PASSWORD: str = ""
    DB_NAME: str = "bankflow_ai"
    TEST_DB_NAME: str = "bankflow_ai_test"

    # Multi-Branch Database parameters (Phase 10)
    BLR_DB_NAME: str = "bankflow_ai_blr"
    CHE_DB_NAME: str = "bankflow_ai_che"
    HYD_DB_NAME: str = "bankflow_ai_hyd"
    BLR_TEST_DB_NAME: str = "bankflow_ai_test_blr"
    CHE_TEST_DB_NAME: str = "bankflow_ai_test_che"
    HYD_TEST_DB_NAME: str = "bankflow_ai_test_hyd"

    # Direct database URL overrides (optional)
    DATABASE_URL: Union[str, None] = None
    TEST_DATABASE_URL: Union[str, None] = None
    BLR_DATABASE_URL: Union[str, None] = None
    CHE_DATABASE_URL: Union[str, None] = None
    HYD_DATABASE_URL: Union[str, None] = None

    # Multi-Branch Federation Security (Phase 10)
    FEDERATION_ENABLED: bool = True
    FEDERATION_GATEWAY_SECRET: str = ""
    BLR_BRANCH_SECRET: str = ""
    CHE_BRANCH_SECRET: str = ""
    HYD_BRANCH_SECRET: str = ""

    # Sensitive Data Encryption Configuration (AES-256-GCM)
    # Must be 32 bytes (64 hex characters) or a secure passphrase
    DATA_ENCRYPTION_KEY: str = ""

    # API Security & Request Body Limits
    MAX_REQUEST_BODY_SIZE_BYTES: int = 2 * 1024 * 1024  # 2 MB limit
    ENABLE_SECURITY_HEADERS: bool = True

    # JWT Authentication Configuration
    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REMEMBER_ME_ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24 hours

    # Rate Limiting Configuration
    RATE_LIMIT_LOGIN_MAX_ATTEMPTS: int = 5
    RATE_LIMIT_LOGIN_WINDOW_SECONDS: int = 300  # 5 minutes lockout

    # Seed Employee Credentials (for development provisioning)
    SEED_EMPLOYEE_USERNAME: str = "bank_admin"
    SEED_EMPLOYEE_EMAIL: str = "employee@bankflow.synthetic"
    SEED_EMPLOYEE_PASSWORD: str = ""
    SEED_EMPLOYEE_CODE: str = "EMP-SYN-0001"
    SEED_EMPLOYEE_NAME: str = "Alexander Vance"
    SEED_EMPLOYEE_DEPARTMENT: str = "Central Operations"
    SEED_EMPLOYEE_DESIGNATION: str = "Senior Bank Officer"
    SEED_EMPLOYEE_BRANCH: str = "BR-MAIN-001"
    BRANCH_DEMO_CUSTOMER_PASSWORD: str = ""
    BRANCH_DEMO_EMPLOYEE_PASSWORD: str = ""

    # CORS settings
    CORS_ORIGINS: Union[List[str], str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ]

    # RabbitMQ Message Broker Configuration
    RABBITMQ_HOST: str = "127.0.0.1"
    RABBITMQ_PORT: int = 5671
    RABBITMQ_USER: str = ""
    RABBITMQ_PASSWORD: str = ""
    RABBITMQ_VHOST: str = "/"
    RABBITMQ_URL: Union[str, None] = None
    RABBITMQ_EXCHANGE: str = "bankflow.events"
    RABBITMQ_DLX_EXCHANGE: str = "bankflow.dlx"
    RABBITMQ_PREFETCH_COUNT: int = 10
    RABBITMQ_MAX_RETRIES: int = 3
    RABBITMQ_RETRY_DELAY_SECONDS: float = 1.0

    # Phase 8: Agent Health, Heartbeat & Timeout Configuration
    AGENT_HEARTBEAT_INTERVAL_SECONDS: float = 5.0
    AGENT_HEARTBEAT_TIMEOUT_SECONDS: float = 15.0
    AGENT_PROCESSING_TIMEOUT_SECONDS: float = 30.0

    # Phase 8: Failure Recovery & Exponential Backoff Retry Policy
    RECOVERY_MAX_RETRIES: int = 3
    RECOVERY_INITIAL_RETRY_DELAY_SECONDS: float = 2.0
    RECOVERY_BACKOFF_FACTOR: float = 2.0  # 2s, 4s, 8s...
    RECOVERY_MAX_RETRY_DELAY_SECONDS: float = 30.0

    # Phase 8: Circuit Breaker Configuration (RabbitMQ and external dependencies)
    CIRCUIT_BREAKER_FAILURE_THRESHOLD: int = 3
    CIRCUIT_BREAKER_RECOVERY_TIMEOUT_SECONDS: float = 10.0
    CIRCUIT_BREAKER_HALF_OPEN_MAX_REQUESTS: int = 2

    # Phase 8: Failure Simulation & Testing Harness
    ENABLE_FAILURE_SIMULATION: bool = True

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v

    @property
    def database_url(self) -> str:
        """Construct or return the primary PostgreSQL database connection URL."""
        if self.DATABASE_URL:
            return self.DATABASE_URL
        return self._postgres_url(self.DB_NAME)

    def _postgres_url(self, database: str) -> str:
        return URL.create(
            "postgresql+psycopg2", username=self.DB_USER, password=self.DB_PASSWORD,
            host=self.DB_HOST, port=self.DB_PORT, database=database,
        ).render_as_string(hide_password=False)

    def _test_url(self, name: str, override: str = None) -> str:
        url = override or self._postgres_url(name)
        parsed = make_url(url)
        live = {self.BLR_DB_NAME, self.CHE_DB_NAME, self.HYD_DB_NAME}
        for value in (self.BLR_DATABASE_URL, self.CHE_DATABASE_URL, self.HYD_DATABASE_URL):
            if value:
                live.add(make_url(value).database)
        if os.environ.get("POOL") != "TEST":
            live.update((self.DB_NAME, make_url(self.database_url).database))
        if (parsed.database != name or "test" not in name.split("_") or name in live
                or {"dbname", "database", "service"}.intersection(parsed.query)):
            raise ValueError("A dedicated PostgreSQL test database is required")
        return url

    @property
    def test_database_url(self) -> str:
        """Construct or return the test PostgreSQL database connection URL."""
        return self._test_url(self.TEST_DB_NAME, self.TEST_DATABASE_URL)

    def get_branch_database_url(self, branch_id: str, is_test: bool = False) -> str:
        """Return dedicated connection URL for a specific branch."""
        b_id = branch_id.upper()
        if b_id == "MAIN":
            return self.test_database_url if is_test else self.database_url
        if b_id not in ("BLR001", "CHE001", "HYD001"):
            raise ValueError("Unknown database pool")
        prefix = b_id[:3]
        if is_test:
            return self._test_url(getattr(self, prefix + "_TEST_DB_NAME"))
        return (getattr(self, prefix + "_DATABASE_URL")
                or self._postgres_url(getattr(self, prefix + "_DB_NAME")))

    def check_shared_target(self) -> None:
        """The LAN overlay reuses the self-hosted MAIN installation exclusively."""
        role = self.BANKFLOW_SHARED_ROLE
        if not role:
            return
        db_roles = {"observer": "bf_main", "consumer": "bf_main",
                    "dispatcher": "bf_main_dispatch", "owner": "bankflow"}
        if (self.DATABASE_URL or not self.DB_PASSWORD or self.DB_USER != db_roles.get(role)
                or (self.DB_HOST, self.DB_PORT, self.DB_NAME) != ("postgres", 5432, "bankflow_ai")):
            raise ValueError("Shared MAIN database or role mismatch")
        if role != "owner" and (
            os.environ.get("POOL") != "MAIN" or self.RABBITMQ_URL or not self.RABBITMQ_PASSWORD
            or (self.RABBITMQ_HOST, self.RABBITMQ_PORT, self.RABBITMQ_VHOST, self.RABBITMQ_USER)
            != ("rabbitmq", 5671, "main", "main_" + role)
        ):
            raise ValueError("Shared MAIN pool or broker mismatch")

    @property
    def safe_database_info(self) -> dict:
        """Return safe database connection details with credentials stripped."""
        return {
            "host": self.DB_HOST,
            "port": self.DB_PORT,
            "database": self.DB_NAME,
            "user": self.DB_USER,
        }

    @property
    def rabbitmq_url(self) -> str:
        """Construct or return the AMQP connection URL."""
        if self.RABBITMQ_URL:
            return self.RABBITMQ_URL
        vhost = self.RABBITMQ_VHOST.lstrip("/")
        vhost_part = f"/{vhost}" if vhost else "/"
        user = quote(self.RABBITMQ_USER, safe="")
        password = quote(self.RABBITMQ_PASSWORD, safe="")
        return f"amqps://{user}:{password}@{self.RABBITMQ_HOST}:{self.RABBITMQ_PORT}{vhost_part}"

    @property
    def safe_rabbitmq_info(self) -> dict:
        """Return safe RabbitMQ connection details without credentials."""
        return {
            "host": self.RABBITMQ_HOST,
            "port": self.RABBITMQ_PORT,
            "vhost": self.RABBITMQ_VHOST,
            "exchange": self.RABBITMQ_EXCHANGE,
            "dlx": self.RABBITMQ_DLX_EXCHANGE,
        }


@lru_cache()
def get_settings() -> Settings:
    """Retrieve cached application settings instance."""
    cfg = Settings()
    cfg.check_shared_target()
    return cfg


settings = get_settings()


def validate_security_config(cfg: Settings = settings) -> List[str]:
    """
    Validates security settings at application startup.
    Ensures that production mode does not silently use development secrets.
    """
    warnings: List[str] = []
    secrets = [
        cfg.JWT_SECRET_KEY,
        cfg.DATA_ENCRYPTION_KEY,
        cfg.FEDERATION_GATEWAY_SECRET,
        cfg.BLR_BRANCH_SECRET,
        cfg.CHE_BRANCH_SECRET,
        cfg.HYD_BRANCH_SECRET,
    ]
    import re

    if any(
        not re.fullmatch(r"[0-9a-f]{64}", value) or len(set(value)) < 8
        for value in secrets
    ) or len(set(secrets)) != len(secrets):
        raise ValueError("Configure independent random application keys before startup")
    if len(bytes.fromhex(cfg.DATA_ENCRYPTION_KEY)) != 32:
        raise ValueError("Database field key must be 256 bits")
    return []
