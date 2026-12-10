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
    query: str = typer.Argument(..., help="A claim or question, in any language."),
    k: int = typer.Option(5, help="How many passages to show."),
    mode: str = typer.Option("hybrid", help="hybrid, fulltext or dense."),
    human_only: bool = typer.Option(False, help="Leave out animal and in vitro studies."),
) -> None:
    """Find the research passages closest to a claim (hybrid search, ADR-017)."""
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
def assess(
    claim: str = typer.Argument(..., help="The claim text, e.g. from a label."),
    dsld_id: int | None = typer.Option(None, help="Check against this DSLD label."),
    num_gpu: int = typer.Option(-1, help="GPU layers; -1 = all (interactive), 18 = batch."),
    as_json: bool = typer.Option(False, "--json", help="Print the full result as JSON."),
) -> None:
    """Assess one claim end to end: verdict, rule trace, cited passages."""
    from supsci.assess.pipeline import assess as run_assess

    engine = create_engine(get_settings().database_url)
    with engine.connect() as conn:
        a = run_assess(conn, claim, dsld_id=dsld_id, num_gpu=None if num_gpu < 0 else num_gpu)
    if as_json:
        typer.echo(json.dumps(a.to_dict(), indent=2, default=str))
        return
    typer.echo(f"Verdict: {a.verdict}  (rule {a.rule}: {a.reason})")
    typer.echo(
        f"Human studies: {a.supporting} support, {a.contradicting} contradict; "
        f"indirect: {a.indirect}"
    )
    for issue in a.issues:
        typer.echo(f"Applicability: {issue}")
    if a.label:
        typer.echo(
            f"Label: {a.label['brand_name']} {a.label['full_name']} "
            f"(DSLD {a.label['dsld_id']}, captured {a.label['entry_date']})"
        )
    typer.echo(f"\n{a.explanation}\n")
    for p in a.passages:
        if p["stance"] in ("supports", "contradicts"):
            typer.echo(f"[{p['stance']}] {p['pmcid']} ({p['year']}) {p['section']}")
            typer.echo(f'   "{p["quote"]}"')


@app.command()
def evaluate(
    suite: str = typer.Option(..., help="extraction, retrieval or verdict."),
    split: str = typer.Option("dev", help="dev, frozen or all."),
    num_gpu: int = typer.Option(18, help="GPU layers; -1 = all."),
    limit: int | None = typer.Option(None, help="Only the first N items (smoke test)."),
    explain: bool = typer.Option(True, help="Write explanations (off = faster tuning runs)."),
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
        explain=explain,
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
