"""Create missing BankFlow databases and apply Alembic migrations without dropping data."""

from pathlib import Path
import logging

from alembic import command
from alembic.config import Config
import psycopg2
from psycopg2 import sql

from app.config import settings, validate_security_config

logger = logging.getLogger(__name__)
BACKEND_ROOT = Path(__file__).resolve().parents[1]


def migrate_all() -> None:
    validate_security_config()
    databases = [(settings.DB_NAME, settings.database_url), (settings.TEST_DB_NAME, settings.test_database_url)]
    for branch_id, database_name in (
        ("BLR001", settings.BLR_DB_NAME),
        ("CHE001", settings.CHE_DB_NAME),
        ("HYD001", settings.HYD_DB_NAME),
    ):
        databases.append((database_name, settings.get_branch_database_url(branch_id)))
        test_name = {
            "BLR001": settings.BLR_TEST_DB_NAME,
            "CHE001": settings.CHE_TEST_DB_NAME,
            "HYD001": settings.HYD_TEST_DB_NAME,
        }[branch_id]
        databases.append((test_name, settings.get_branch_database_url(branch_id, is_test=True)))

    # This bootstrap creates roles/databases and revokes grants. Never apply it
    # to a provider database, URL override or unrelated database in the cluster.
    expected = [
        "bankflow_ai", "bankflow_ai_test",
        "bankflow_ai_blr", "bankflow_ai_test_blr",
        "bankflow_ai_che", "bankflow_ai_test_che",
        "bankflow_ai_hyd", "bankflow_ai_test_hyd",
    ]
    if ((settings.DB_HOST, settings.DB_PORT, settings.DB_USER) != ("postgres", 5432, "bankflow")
            or [name for name, _ in databases] != expected
            or any((settings.DATABASE_URL, settings.TEST_DATABASE_URL, settings.BLR_DATABASE_URL,
                    settings.CHE_DATABASE_URL, settings.HYD_DATABASE_URL))):
        raise ValueError("Bootstrap requires the dedicated self-hosted BankFlow Compose cluster")

    connection = psycopg2.connect(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        dbname="postgres",
    )
    connection.autocommit = True
    try:
        with connection.cursor() as cursor:
            for name, _ in databases:
                cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,))
                if cursor.fetchone() is None:
                    cursor.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
                    logger.info("Created database %s", name)
    finally:
        connection.close()

    for name, url in databases:
        config = Config(str(BACKEND_ROOT / "alembic.ini"))
        config.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
        config.attributes["database_url"] = url
        command.upgrade(config, "head")
        logger.info("Migrated %s to head", name)


    from app.live.provision import provision
    provision([name for name, _ in databases])

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    migrate_all()
