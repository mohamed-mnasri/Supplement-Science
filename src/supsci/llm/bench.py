"""M1 model benchmark: claim extraction quality, speed and GPU temperature per model.

Development benchmark only (docs/evaluation.md): its items never enter the frozen set.
"""

import json
import statistics
import subprocess
import threading
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from supsci.llm.ollama import chat
from supsci.llm.postprocess import clean_claim
from supsci.llm.schema import SCHEMA_VERSION, StructuredClaim

DEFAULT_PROMPT = "extract-claim-v4"

# v0 did not list the allowed outcome values in the prompt, only in the JSON schema, and the
# models mapped "strength" to "other" or "absorption" (results in eval/results/m1/prompt-v0).
# v1 listed them (eval/results/m1/prompt-v1). v2 follows schema claim-v1: effects with their
# own measure and direction, and serving units, after Mohamed's answer-key review.
SYSTEM_PROMPT = """You turn one supplement marketing claim into structured fields.

Fields:
- ingredients: substances named in the text, lowercase, e.g. ["creatine"]. Base name only
  ("creatine", not "creatine monohydrate"). null if the text names no substance.
- form: the specific chemical or branded form if named, e.g. "creatine monohydrate",
  "creatine HCl". null otherwise.
- dose_amount and dose_unit: the amount of THIS product as a number, with its unit: mg, g, mcg,
  or a serving unit (tablet, capsule, scoop, serving), e.g. "2 tablets" -> 2, "tablet".
  null if not stated.
- duration_weeks: how long, in weeks. null if not stated.
- population: who, e.g. "older adults". null if not stated.
- effects: one entry per effect the claim makes. Each entry has:
  - outcome, chosen ONLY from:
      strength (muscle strength, force, bench press, lifting)
      power (explosive power, jumps)
      endurance (stamina, endurance, more reps)
      speed (sprints, running speed)
      muscle_mass (muscle size, lean muscle, gains, building muscle)
      recovery (recovery between sets or after exercise)
      performance (athletic, exercise or workout performance in general)
      energy (energy, ATP)
      absorption (uptake, delivery, muscle creatine levels)
      side_effects (bloating, hair loss, side effects)
      other (any other effect)
  - measure: the specific measure if the text names one, e.g. "bench press", "vertical jump",
    "bloating"; null if only the general outcome is named.
  - direction: "increase" or "decrease" for a claimed change; "support" for vague wording such
    as "supports" or "helps fuel"; "no_difference" for no effect, equal effect, or a claim that
    something does NOT happen (e.g. "no side effects", "no bloating"); null if not stated.
  Use an empty list if no effect is claimed.
- comparator: what it is compared with, e.g. "placebo". null if no comparison.
- effect_size: the size of the effect as written, e.g. "30%". null if not stated.
- study_cited: true if the text mentions a study, clinical proof or research.

Rules: use only what the claim text itself says. Never add facts, typical doses or likely
populations. When unsure, use null. Answer with JSON only."""

# v3: v2 plus clarified rules and worked examples, written after error analysis of the v2 run.
# The examples are new texts, never items from the benchmark set (that would leak the answers).
EXAMPLES_V3 = """
Clarifications:
- Keep numbers and units exactly as written: "5,250mg" -> 5250, "mg" (do not convert to g).
- A dose that belongs to a comparison is not this product's dose ("the power of 5 g of X in
  2 tablets" -> dose 2 tablet, comparator "5 g of X").
- Put the base substance in ingredients and the specific form in form: "creatine HCl" ->
  ingredients ["creatine"], form "creatine HCl".
- Copy the population and comparator in full, e.g. "athletes doing intense resistance
  training", not just "athletes".
- direction: "increase" for verbs of change such as increase, boost, enhance, improve,
  accelerate, "helps improve"; "support" only for supports, maintains, fuels, "helps fuel";
  null when the text only lists outcomes with no verb.
- Give a measure only when it is more specific than the outcome name ("leg press" for strength:
  yes; "athletic performance" for performance: no, use null).

Example 1
Claim: Two scoops of our Kre-Alkalyn creatine boost leg press strength and cause no stomach
cramps.
Answer: {"ingredients": ["creatine"], "form": "Kre-Alkalyn creatine", "dose_amount": 2,
"dose_unit": "scoop", "duration_weeks": null, "population": null, "effects": [{"outcome":
"strength", "measure": "leg press", "direction": "increase"}, {"outcome": "side_effects",
"measure": "stomach cramps", "direction": "no_difference"}], "comparator": null,
"effect_size": null, "study_cited": false}

Example 2
Claim: Provides 2,500mg of L-citrulline per serving, the same as 4 servings of watermelon juice,
to help improve blood flow.
Answer: {"ingredients": ["citrulline"], "form": "L-citrulline", "dose_amount": 2500,
"dose_unit": "mg", "duration_weeks": null, "population": null, "effects": [{"outcome": "other",
"measure": "blood flow", "direction": "increase"}], "comparator": "4 servings of watermelon
juice", "effect_size": null, "study_cited": false}

Example 3
Claim: Clinically shown to support endurance in recreational cyclists over 6 weeks versus a
carbohydrate drink.
Answer: {"ingredients": null, "form": null, "dose_amount": null, "dose_unit": null,
"duration_weeks": 6, "population": "recreational cyclists", "effects": [{"outcome":
"endurance", "measure": null, "direction": "support"}], "comparator": "carbohydrate drink",
"effect_size": null, "study_cited": true}

Example 4
Claim: POWER. FOCUS. RECOVERY.
Answer: {"ingredients": null, "form": null, "dose_amount": null, "dose_unit": null,
"duration_weeks": null, "population": null, "effects": [{"outcome": "power", "measure": null,
"direction": null}, {"outcome": "other", "measure": "focus", "direction": null},
{"outcome": "recovery", "measure": null, "direction": null}], "comparator": null,
"effect_size": null, "study_cited": false}"""

# v4 (schema claim-v2): adds `frequency` and the measure rule Mohamed's review settled on.
SYSTEM_PROMPT_V4 = SYSTEM_PROMPT.replace(
    "- duration_weeks:",
    '- frequency: how often it is taken, as a short phrase: "daily" (also for "per day",\n'
    '  "every day", "daily regimen"), "twice daily", "per serving". null if not stated.\n'
    "- duration_weeks:",
)
EXAMPLES_V4 = (
    EXAMPLES_V3.replace('"dose_unit": "scoop", ', '"dose_unit": "scoop", "frequency": null, ')
    .replace('"dose_unit": "mg", ', '"dose_unit": "mg", "frequency": "per serving", ')
    .replace('"dose_unit": null,\n', '"dose_unit": null, "frequency": null,\n')
    .replace(
        "use null).\n",
        'use null). Use the shortest phrase that names it: "reps", not "reps during lifting";\n'
        '  "bench press", not "bench press strength".\n',
    )
)

PROMPTS = {
    "extract-claim-v2": SYSTEM_PROMPT,
    "extract-claim-v3": SYSTEM_PROMPT.replace("Answer with JSON only.", "Answer with JSON only.\n")
    + EXAMPLES_V3,
    "extract-claim-v4": SYSTEM_PROMPT_V4.replace(
        "Answer with JSON only.", "Answer with JSON only.\n"
    )
    + EXAMPLES_V4,
}

TEXT_FIELDS = ("form", "frequency", "population", "comparator", "effect_size")
EXACT_FIELDS = ("study_cited",)
NUMBER_FIELDS = ("duration_weeks",)
MASS_TO_MG = {"mg": 1.0, "g": 1000.0, "mcg": 0.001}


@dataclass
class Counts:
    tp: int = 0
    fp: int = 0
    fn: int = 0

    def add(self, other: "Counts") -> None:
        self.tp += other.tp
        self.fp += other.fp
        self.fn += other.fn

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else 1.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else 1.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0


def _tokens(s: str) -> set[str]:
    return {t for t in "".join(c.lower() if c.isalnum() else " " for c in s).split() if t}


def text_match(pred: str, gold: str) -> bool:
    """Free text matches when at least half of the words overlap (Jaccard >= 0.5)."""
    a, b = _tokens(pred), _tokens(gold)
    return bool(a | b) and len(a & b) / len(a | b) >= 0.5


def _compare(pred: Any, gold: Any, same: bool) -> Counts:
    if gold is None and pred is None:
        return Counts()
    if gold is None:
        return Counts(fp=1)
    if pred is None:
        return Counts(fn=1)
    return Counts(tp=1) if same else Counts(fp=1, fn=1)


def _set_counts(pred: set[str], gold: set[str]) -> Counts:
    return Counts(tp=len(pred & gold), fp=len(pred - gold), fn=len(gold - pred))


def _measure_counts(pred: list[dict[str, Any]], gold: list[dict[str, Any]]) -> Counts:
    """A gold measure is found when a predicted effect with the same outcome has a matching
    measure. Predicted measures that match no gold measure count as invented."""
    pm = [(p["outcome"], p["measure"]) for p in pred if p.get("measure")]
    gm = [(g["outcome"], g["measure"]) for g in gold if g.get("measure")]
    c = Counts()
    unused = list(pm)
    for outcome, measure in gm:
        hit = next((x for x in unused if x[0] == outcome and text_match(x[1], measure)), None)
        if hit:
            unused.remove(hit)
            c.tp += 1
        else:
            c.fn += 1
    c.fp += len(unused)
    return c


def _dose_counts(pred: dict[str, Any], gold: dict[str, Any]) -> tuple[Counts, Counts]:
    """Score dose amount and unit. Mass units are converted to mg first, so 5 g == 5000 mg."""
    pa, pu, ga, gu = (
        pred.get("dose_amount"),
        pred.get("dose_unit"),
        gold.get("dose_amount"),
        gold.get("dose_unit"),
    )
    if pu in MASS_TO_MG and gu in MASS_TO_MG and pa is not None and ga is not None:
        same = abs(pa * MASS_TO_MG[pu] - ga * MASS_TO_MG[gu]) < 1e-6
        return _compare(pa, ga, same), _compare(pu, gu, same or pu == gu)
    amount_same = pa is not None and ga is not None and abs(pa - ga) < 1e-6
    return _compare(pa, ga, amount_same), _compare(pu, gu, pu == gu)


def score_fields(pred: dict[str, Any], gold: dict[str, Any]) -> dict[str, Counts]:
    """Compare one model answer with the gold answer, field by field.

    A value where gold is null counts as invented (false positive); null where gold has a
    value counts as missed (false negative). Effects are scored three ways: outcome categories,
    outcome + direction pairs, and specific measures. Mass doses are compared in mg, so "5 g" and
    "5000 mg" count as the same dose (decided 2026-12-08); serving units must match exactly.
    """
    out: dict[str, Counts] = {}
    for f in TEXT_FIELDS:
        p, g = pred.get(f), gold.get(f)
        out[f] = _compare(p, g, p is not None and g is not None and text_match(p, g))
    for f in EXACT_FIELDS:
        p, g = pred.get(f), gold.get(f)
        out[f] = _compare(p, g, p == g)
    for f in NUMBER_FIELDS:
        p, g = pred.get(f), gold.get(f)
        out[f] = _compare(p, g, p is not None and g is not None and abs(p - g) < 1e-6)
    out["dose_amount"], out["dose_unit"] = _dose_counts(pred, gold)
    out["ingredients"] = _set_counts(
        {" ".join(sorted(_tokens(x))) for x in (pred.get("ingredients") or [])},
        {" ".join(sorted(_tokens(x))) for x in (gold.get("ingredients") or [])},
    )
    pe, ge = pred.get("effects") or [], gold.get("effects") or []
    out["outcomes"] = _set_counts({e["outcome"] for e in pe}, {e["outcome"] for e in ge})
    out["effect_directions"] = _set_counts(
        {f"{e['outcome']}|{e.get('direction')}" for e in pe},
        {f"{e['outcome']}|{e.get('direction')}" for e in ge},
    )
    out["measures"] = _measure_counts(pe, ge)
    return out


class GpuMonitor:
    """Samples GPU temperature every 2 s with nvidia-smi while a benchmark runs."""

    def __init__(self) -> None:
        self.temps: list[int] = []
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                out = subprocess.run(
                    ["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader"],
                    capture_output=True,
                    text=True,
                    timeout=10,
                    check=False,
                ).stdout.strip()
                self.temps.append(int(out.splitlines()[0]))
            except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
                pass
            self._stop.wait(2)

    def __enter__(self) -> "GpuMonitor":
        self._thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        self._stop.set()
        self._thread.join(timeout=5)


@dataclass
class ModelReport:
    model: str
    items: int = 0
    valid_json: int = 0
    latencies: list[float] = field(default_factory=list)
    tokens_per_second: list[float] = field(default_factory=list)
    per_field: dict[str, Counts] = field(default_factory=dict)
    peak_gpu_c: int | None = None
    answers: list[dict[str, Any]] = field(default_factory=list)

    def summary(self) -> dict[str, Any]:
        overall = Counts()
        for c in self.per_field.values():
            overall.add(c)
        lat = sorted(self.latencies)
        p95 = lat[max(0, round(0.95 * len(lat)) - 1)] if lat else None
        return {
            "model": self.model,
            "items": self.items,
            "valid_json": self.valid_json,
            "field_precision": round(overall.precision, 3),
            "field_recall": round(overall.recall, 3),
            "field_f1": round(overall.f1, 3),
            "per_field_f1": {k: round(v.f1, 3) for k, v in self.per_field.items()},
            "median_latency_s": round(statistics.median(lat), 2) if lat else None,
            "p95_latency_s": round(p95, 2) if p95 else None,
            "median_tokens_per_s": round(statistics.median(self.tokens_per_second), 1)
            if self.tokens_per_second
            else None,
            "peak_gpu_c": self.peak_gpu_c,
        }


def run_extraction(
    model: str,
    items: list[dict[str, Any]],
    num_gpu: int | None = None,
    prompt: str = DEFAULT_PROMPT,
    postprocess: bool = True,
) -> ModelReport:
    schema = StructuredClaim.model_json_schema()
    report = ModelReport(model=model, per_field={})
    chat(
        model, "Reply OK.", "OK?", num_gpu=num_gpu
    )  # load the model so the first item's time is fair
    with GpuMonitor() as gpu:
        for item in items:
            start = time.perf_counter()
            res = chat(
                model, PROMPTS[prompt], f"Claim: {item['text']}", schema=schema, num_gpu=num_gpu
            )
            report.latencies.append(time.perf_counter() - start)
            report.tokens_per_second.append(res.tokens_per_second)
            report.items += 1
            try:
                pred = StructuredClaim.model_validate_json(res.content).model_dump()
                if postprocess:
                    pred = clean_claim(pred)
                report.valid_json += 1
            except ValidationError:
                pred = {}
            for name, c in score_fields(pred, item["gold"]).items():
                report.per_field.setdefault(name, Counts()).add(c)
            report.answers.append({"id": item["id"], "raw": res.content, "parsed": pred})
    report.peak_gpu_c = max(gpu.temps) if gpu.temps else None
    return report


EXPLAIN_LANGS = {"en": "English", "ar": "Arabic", "fr": "French", "ja": "Japanese"}


def run_explanations(model: str, items: list[dict[str, Any]]) -> list[dict[str, str]]:
    system = (
        "Explain a supplement marketing claim to a non-expert in two short sentences: what it "
        "asserts, and which details (dose, duration, population, comparison) it leaves out. "
        "Do not say whether it is true. Write only in the requested language."
    )
    out = []
    for item in items:
        for code, lang in EXPLAIN_LANGS.items():
            res = chat(model, system, f"Language: {lang}\nClaim: {item['text']}", temperature=0.2)
            out.append({"id": item["id"], "lang": code, "text": res.content.strip()})
    return out


def run_benchmark(
    models: list[str],
    claims_path: Path,
    out_dir: Path,
    num_gpu: int | None = None,
    explain: bool = True,
    prompt: str = DEFAULT_PROMPT,
    postprocess: bool = True,
) -> list[dict[str, Any]]:
    items = [json.loads(line) for line in claims_path.read_text(encoding="utf-8").splitlines()]
    explain_items = [i for i in items if i["id"] in ("m1-08", "m1-09", "m1-28")]
    out_dir.mkdir(parents=True, exist_ok=True)
    summaries = []
    for model in models:
        report = run_extraction(model, items, num_gpu, prompt, postprocess)
        explanations = run_explanations(model, explain_items) if explain else []
        summary = report.summary() | {
            "schema_version": SCHEMA_VERSION,
            "prompt_version": prompt,
            "postprocess": postprocess,
            "dataset": claims_path.name,
            "num_gpu": num_gpu,
            "dataset_review_status": dict(Counter(i["review_status"] for i in items)),
        }
        safe = model.replace(":", "_").replace("/", "_") + (f"_gpu{num_gpu}" if num_gpu else "")
        (out_dir / f"{safe}.json").write_text(
            json.dumps(
                {"summary": summary, "answers": report.answers, "explanations": explanations},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        summaries.append(summary)
    return summaries
