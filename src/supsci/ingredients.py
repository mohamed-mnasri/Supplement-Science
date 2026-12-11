"""The shortlisted ingredients (ADR-005) and how each one is searched and screened.

For each ingredient: the DSLD label search term, the PubMed Central search terms, what counts as
relevant for the screening model, and an optional "marker" pattern for articles where the word
only appears as a lab measurement (creatine kinase, plasma citrulline) rather than a supplement.

Research searches ask only for trials and reviews (randomised, placebo, meta-analysis,
systematic review) and CC BY / CC0 licences, which keeps the strongest evidence and about half
the volume of a plain keyword search.
"""

from dataclasses import dataclass

EXERCISE = (
    '(exercise[tiab] OR athletes[tiab] OR "resistance training"[tiab] OR performance[tiab] '
    "OR muscle[tiab] OR strength[tiab] OR endurance[tiab])"
)
DESIGN = (
    '(randomized[tiab] OR randomised[tiab] OR placebo[tiab] OR "meta-analysis"[tiab] '
    'OR "systematic review"[tiab])'
)
LICENCE = '"cc by license"[filter]'


@dataclass(frozen=True)
class Ingredient:
    key: str
    name: str
    dsld_query: str
    pmc_terms: str
    relevant: str
    not_relevant: str
    marker: str | None = None  # regex: the word as a lab marker
    supplement: str | None = None  # regex: clear sign it is taken as a supplement

    def pmc_query(self, trials_and_reviews: bool = True) -> str:
        parts = [f"({self.pmc_terms})", "supplement*[tiab]", EXERCISE]
        if trials_and_reviews:
            parts.append(DESIGN)
        return " AND ".join([*parts, LICENCE])


INGREDIENTS = {
    i.key: i
    for i in [
        Ingredient(
            "creatine",
            "creatine",
            "creatine",
            "creatine[tiab]",
            "the effects of taking creatine itself (any form, any population, humans or animals)",
            "another substance that changes the body's own creatine levels (for example arginine "
            "or guanidinoacetic acid); creatine only as a blood or urine marker (creatine "
            "kinase, creatinine); articles about something else that mention creatine in passing",
            marker=r"creatine\s+(kinase|phosphokinase)|serum creatinine|\bCK\b",
            # Any creatine intervention: a named form, "dietary creatine", "form of creatine" or a
            # dosing word. A trial that also measures creatine kinase must not be excluded.
            supplement=r"creatine\s+(monohydrate|ethyl ester|hydrochloride|hcl|nitrate|citrate|"
            r"malate|pyruvate|chelate|phosphate|alpha-ketoglutarate|supplement|loading|intake|"
            r"ingestion|administration|group|plus|and placebo)|(dietary|oral|buffered) creatine|"
            r"forms? of creatine|kre-alkalyn|\bCrM\b",
        ),
        Ingredient(
            "caffeine",
            "caffeine",
            "caffeine",
            "caffeine[tiab]",
            "the effects of taking caffeine (pills, gum, drinks with a known dose) on exercise, "
            "performance, cognition, recovery or side effects",
            "habitual coffee or tea drinking and disease risk; caffeine only as a drug-metabolism "
            "probe; articles about something else that mention caffeine in passing",
        ),
        Ingredient(
            "beta-alanine",
            "beta-alanine",
            "beta-alanine",
            'beta-alanine[tiab] OR "beta alanine"[tiab] OR carnosine[tiab]',
            "the effects of taking beta-alanine (or carnosine loading) on muscle carnosine, "
            "performance or side effects such as tingling",
            "carnosine as a food component or disease marker without supplementation",
        ),
        Ingredient(
            "citrulline",
            "citrulline",
            "citrulline",
            'citrulline[tiab] OR "citrulline malate"[tiab]',
            "the effects of taking L-citrulline or citrulline malate (or watermelon juice for its "
            "citrulline) on performance, blood flow, nitric oxide or soreness",
            "plasma citrulline as a marker of gut function; citrulline in disease metabolism "
            "without supplementation",
            marker=r"plasma citrulline|citrulline (level|concentration)s? as|enterocyte",
            supplement=r"citrulline (malate )?(supplement|ingestion|intake)|l-citrulline",
        ),
        Ingredient(
            "bcaa",
            "branched-chain amino acids",
            "branched chain amino acids",
            '"branched-chain amino acid"[tiab] OR "branched-chain amino acids"[tiab] '
            "OR BCAA[tiab] OR BCAAs[tiab] OR leucine[tiab]",
            "the effects of taking BCAAs or leucine on muscle protein synthesis, soreness, "
            "fatigue, performance or body composition",
            "blood BCAA levels as a disease or diabetes marker without supplementation",
            marker=r"(circulating|plasma|serum) (bcaa|branched-chain)",
            supplement=r"(bcaa|branched-chain amino acids?|leucine) (supplement|ingestion|intake)",
        ),
        Ingredient(
            "eaa",
            "essential amino acids",
            "essential amino acids",
            '"essential amino acid"[tiab] OR "essential amino acids"[tiab] OR EAA[tiab]',
            "the effects of taking essential amino acid supplements on muscle protein synthesis, "
            "muscle mass, strength, recovery or function",
            "dietary amino acid requirements or blood amino acid profiles without supplementation",
        ),
        Ingredient(
            "protein",
            "whey and plant protein",
            "whey protein",
            'whey[tiab] OR "plant protein"[tiab] OR "pea protein"[tiab] OR "soy protein"[tiab] '
            'OR "protein supplementation"[tiab]',
            "the effects of taking protein supplements (whey, casein, soy, pea or other plant "
            "protein) on muscle mass, strength, recovery or performance",
            "protein in the general diet without a supplement; protein as a lab or disease marker",
        ),
        Ingredient(
            "pre-workout",
            "pre-workout blends",
            "pre-workout",
            'pre-workout[tiab] OR preworkout[tiab] OR "multi-ingredient"[tiab]',
            "the effects of taking a multi-ingredient pre-workout supplement on performance, "
            "energy, focus or safety",
            "single-ingredient studies; meal timing before exercise without a supplement",
        ),
    ]
}


def get(key: str) -> Ingredient:
    try:
        return INGREDIENTS[key]
    except KeyError:
        raise ValueError(f"unknown ingredient {key!r}; known: {', '.join(INGREDIENTS)}") from None
