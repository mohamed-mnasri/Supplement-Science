from supsci.config import Settings


def test_database_url_uses_project_port_and_psycopg_driver() -> None:
    s = Settings(_env_file=None, postgres_password="pw")  # pyright: ignore[reportCallIssue]
    assert s.database_url == "postgresql+psycopg://supsci:pw@localhost:55432/supsci"


def test_environment_overrides_defaults(monkeypatch) -> None:
    monkeypatch.setenv("POSTGRES_PORT", "6000")
    s = Settings(_env_file=None)  # pyright: ignore[reportCallIssue]
    assert s.postgres_port == 6000
