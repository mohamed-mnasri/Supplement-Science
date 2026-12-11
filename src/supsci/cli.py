"""The `supsci` command: data jobs (ingest, screen, enrich), search, ask, evaluate, serve."""

import json
import os
import shutil
import subprocess
import sys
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
    # The dbt installed next to this Python (the project venv), not whatever is first on PATH.
    local = shutil.which("dbt", path=str(Path(sys.executable).parent))
    cmd = [local or "dbt", *ctx.args, "--project-dir", "dbt", "--profiles-dir", "dbt"]
    raise typer.Exit(code=subprocess.run(cmd, env=env, check=False).returncode)


@app.command("ingest-labels")
def ingest_labels(
    query: str = typer.Option("creatine", help="DSLD search term."),
    limit: int = typer.Option(500, help="Maximum labels (best search matches first)."),
    resume: bool = typer.Option(False, help="Continue the latest unfinished run."),
    with_linked: bool = typer.Option(
        False, help="Also fetch other versions of the same products (NIH same-product links)."
    ),
) -> None:
    """Copy DSLD labels into raw.dsld_label (idempotent: unchanged labels add no rows)."""
    from supsci.jobs.ingest_labels import run_ingest_labels

    engine = create_engine(get_settings().database_url)
    stats = run_ingest_labels(
        engine,
        query,
        limit,
        resume=resume,
        with_linked=with_linked,
        progress=lambda m: typer.echo(m, err=True),
    )
    typer.echo(json.dumps(stats))


@app.command("ingest-articles")
def ingest_articles(
    limit: int = typer.Option(1000, help="Maximum articles to check."),
    resume: bool = typer.Option(False, help="Continue the latest unfinished run."),
    ingredient: str = typer.Option("creatine", help="Ingredient key (see supsci.ingredients)."),
) -> None:
    """Copy CC BY / CC0 research articles (metadata + JATS XML) into raw.pmc_article."""
    from supsci.jobs.ingest_articles import run_ingest_articles

    engine = create_engine(get_settings().database_url)
    stats = run_ingest_articles(
        engine,
        limit=limit,
        resume=resume,
        ingredient=ingredient,
        progress=lambda m: typer.echo(m, err=True),
    )
    typer.echo(json.dumps(stats))


@app.command("screen-articles")
def screen_articles(
    model: str = typer.Option("qwen3.5:4b", help="Ollama model for the relevance check."),
    limit: int = typer.Option(2000, help="Maximum articles to screen in this run."),
    num_gpu: int = typer.Option(18, help="GPU layers (batch profile, ADR-025); -1 = all."),
    ingredient: str = typer.Option("creatine", help="Ingredient key (see supsci.ingredients)."),
) -> None:
    """Screen stored articles: rules first, then the local LLM reads title and abstract."""
    from supsci.jobs.screen_articles import run_screen_articles

    engine = create_engine(get_settings().database_url)
    counts = run_screen_articles(
        engine,
        model=model,
        limit=limit,
        num_gpu=None if num_gpu < 0 else num_gpu,
        ingredient=ingredient,
        progress=lambda m: typer.echo(m, err=True),
    )
    typer.echo(json.dumps(counts))


@app.command()
def enrich(
    max_words: int = typer.Option(300, help="Longest chunk, in words."),
    overlap: int = typer.Option(50, help="Words repeated between neighbouring chunks."),
) -> None:
    """Chunk the relevant articles and embed the chunks with BGE-M3 (resumable)."""
    from supsci.jobs.enrich import run_enrich

    engine = create_engine(get_settings().database_url)
    stats = run_enrich(
        engine, max_words=max_words, overlap=overlap, progress=lambda m: typer.echo(m, err=True)
    )
    typer.echo(json.dumps(stats))


@app.command()
def search(
    query: str = typer.Argument(..., help="A question or topic."),
    k: int = typer.Option(5, help="How many passages to show."),
    mode: str = typer.Option("hybrid", help="hybrid, fulltext or dense."),
    human_only: bool = typer.Option(False, help="Leave out animal and in vitro studies."),
) -> None:
    """Find the research passages closest to a question (hybrid search, ADR-017)."""
    from supsci.retrieval.search import search as run_search

    engine = create_engine(get_settings().database_url)
    with engine.connect() as conn:
        hits = run_search(conn, query, k=k, mode=mode, human_only=human_only)
    for i, h in enumerate(hits, start=1):
        ranks = ", ".join(f"{name} #{rank}" for name, rank in h.ranks.items())
        typer.echo(f"{i}. {h.pmcid} ({h.pub_year}) {h.title}")
        typer.echo(f"   {h.section_path} [{ranks}]")
        typer.echo(f"   {h.text[:300]}...\n")


@app.command()
def ask(
    question: str = typer.Argument(..., help="A factual question about the selected papers."),
    pmcid: list[str] = typer.Option(..., "--paper", "-p", help="PMCID; repeat for several."),  # noqa: B008
    num_gpu: int = typer.Option(-1, help="GPU layers; -1 = all (interactive), 18 = batch."),
    as_json: bool = typer.Option(False, "--json", help="Print the full result as JSON."),
) -> None:
    """Ask the selected papers a question; the answer carries verified quotes."""
    from supsci.rag import ask as run_ask
    from supsci.rag import to_dict

    engine = create_engine(get_settings().database_url)
    with engine.connect() as conn:
        a = run_ask(conn, question, pmcid, num_gpu=None if num_gpu < 0 else num_gpu)
    if as_json:
        typer.echo(json.dumps(to_dict(a), indent=2))
        return
    typer.echo(f"[{a.status}] {a.answer}")
    for c in a.citations:
        typer.echo(f'   {c["pmcid"]} | {c["section"]}: "{c["quote"]}"')


@app.command()
def evaluate(
    suite: str = typer.Option(..., help="rag or retrieval."),
    split: str = typer.Option("dev", help="dev, heldout (frozen) or all."),
    num_gpu: int = typer.Option(18, help="GPU layers; -1 = all."),
    limit: int | None = typer.Option(None, help="Only the first N items (smoke test)."),
) -> None:
    """Run an evaluation suite and store its scores (eval schema + eval/results)."""
    from supsci.jobs.evaluate import run_suite

    engine = create_engine(get_settings().database_url)
    record = run_suite(
        engine,
        suite,
        split=split,
        num_gpu=None if num_gpu < 0 else num_gpu,
        limit=limit,
        progress=lambda m: typer.echo(m, err=True),
    )
    typer.echo(json.dumps(record["scores"], indent=2))


@app.command()
def serve(port: int = typer.Option(8000, help="Port on localhost.")) -> None:
    """Run the web page at http://127.0.0.1:<port>."""
    import uvicorn

    uvicorn.run("supsci.api.app:app", host="127.0.0.1", port=port)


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
