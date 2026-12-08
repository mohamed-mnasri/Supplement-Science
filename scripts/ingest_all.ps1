# Ingest, screen and embed every shortlisted ingredient in one unattended run (M5).
# Usage (Windows PowerShell, from the repository root, Docker and Ollama running):
#   powershell -ExecutionPolicy Bypass -File scripts\ingest_all.ps1
# Every step is idempotent and resumable, so the script can simply be run again after a crash.
param(
    [string[]]$Ingredients = @("caffeine", "beta-alanine", "citrulline", "bcaa", "eaa", "protein", "pre-workout"),
    [int]$LabelLimit = 300,
    [int]$ArticleLimit = 400
)
$ErrorActionPreference = "Continue"
$dsld = @{
    "caffeine" = "caffeine"; "beta-alanine" = "beta-alanine"; "citrulline" = "citrulline";
    "bcaa" = "branched chain amino acids"; "eaa" = "essential amino acids";
    "protein" = "whey protein"; "pre-workout" = "pre-workout"
}
function Write-Step($text) { Write-Output "$(Get-Date -Format 'HH:mm:ss') $text" }

foreach ($i in $Ingredients) {
    Write-Step "labels: $i"
    uv run supsci ingest-labels --query $dsld[$i] --limit $LabelLimit
    Write-Step "articles: $i"
    uv run supsci ingest-articles --ingredient $i --limit $ArticleLimit
}
Write-Step "dbt build (articles and labels into core)"
uv run supsci dbt build
foreach ($i in $Ingredients) {
    Write-Step "screening: $i"
    uv run supsci screen-articles --ingredient $i --num-gpu 18
}
Write-Step "chunk and embed"
uv run supsci enrich
Write-Step "dbt build (final)"
uv run supsci dbt build
Write-Step "done"
