"""The `supsci` command. Later milestones add jobs (ingest, enrich, evaluate) here."""

import os
import subprocess

import typer
from sqlalchemy import create_engine, text

from supsci import __version__
from supsci.config import get_settings

app = typer.Typer(help="Supplement Science command-line tool.", no_args_is_help=True)


@app.command()
def version() -> None:
    """Print the package version."""
    typer.echo(__version__)


@app.command(
    context_settings={"allow_extra_args": True, "ignore_unknown_options": True},
)
def dbt(ctx: typer.Context) -> None:
    """Run dbt with the database settings from .env, e.g. `supsci dbt debug`."""
    s = get_settings()
    env = os.environ | {
        "POSTGRES_HOST": s.postgres_host,
        "POSTGRES_PORT": str(s.postgres_port),
        "POSTGRES_DB": s.postgres_db,
        "POSTGRES_USER": s.postgres_user,
        "POSTGRES_PASSWORD": s.postgres_password,
    }
    cmd = ["dbt", *ctx.args, "--project-dir", "dbt", "--profiles-dir", "dbt"]
    raise typer.Exit(code=subprocess.run(cmd, env=env, check=False).returncode)


@app.command()
def doctor() -> None:
    """Check that the database is reachable and pgvector is installed."""
    engine = create_engine(get_settings().database_url)
    with engine.connect() as conn:
        pg = conn.execute(text("SHOW server_version")).scalar_one()
        vec = conn.execute(
            text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
        ).scalar_one_or_none()
    typer.echo(f"PostgreSQL {pg}")
    typer.echo(
        f"pgvector {vec}" if vec else "pgvector NOT installed: run `uv run alembic upgrade head`"
    )
    if not vec:
        raise typer.Exit(code=1)
