from context_vault.config.settings import Settings


def test_settings_computed_urls() -> None:
    s = Settings(
        postgres_user="u",
        postgres_password="p",
        postgres_host="localhost",
        postgres_port=35432,
        postgres_db="db",
        qdrant_host="localhost",
        qdrant_port=36333,
        strata_base_url="http://docker.internal",
    )
    assert s.database_url == "postgresql+psycopg://u:p@localhost:35432/db"
    assert s.qdrant_url == "http://localhost:36333"
    assert s.resolved_strata_base_url == "http://localhost"
