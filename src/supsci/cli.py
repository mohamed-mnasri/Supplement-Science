"""The `supsci` command. Later milestones add jobs (ingest, enrich, evaluate) here."""

import json
import os
import subprocess
from pathlib import Path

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
def bench(
    models: list[str] = typer.Option(  # noqa: B008
        ["qwen3.5:4b", "phi4-mini", "qwen3.5:2b"], "--model", "-m", help="Ollama model tags."
    ),
    claims: Path = typer.Option(Path("eval/bench/m1_claims.jsonl")),  # noqa: B008
    out: Path = typer.Option(Path("eval/results/m1")),  # noqa: B008
    num_gpu: int | None = typer.Option(None, help="Limit GPU layers (rest on CPU)."),
    explain: bool = typer.Option(True, help="Also generate sample explanations."),
    prompt: str = typer.Option("extract-claim-v4", help="Prompt version."),
    postprocess: bool = typer.Option(True, help="Apply the code clean-up to answers."),
) -> None:
    """M1 model benchmark: extraction quality, speed, GPU temperature, sample explanations."""
    from supsci.llm.bench import run_benchmark

    for s in run_benchmark(models, claims, out, num_gpu, explain, prompt, postprocess):
        typer.echo(json.dumps(s))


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
