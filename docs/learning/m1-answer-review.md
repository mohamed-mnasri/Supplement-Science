# M1 answer key review sheet

**Done 2026-12-08.** Mohamed: all fine except m1-03 ("daily" missing, which led to the `frequency` field in claim-v2). This sheet shows the answers as they were before that change.

The model's score is only as good as these answers. 26 of the 30 are still my drafts.
For each one, read the claim, then check the answer against the rules below. Reply with the
item number and what is wrong (for example "m1-08: population should be ..."), or "ok".

## The rules (what a correct answer looks like)

**Only what the text says.** Never add a typical dose, a likely population or a guessed effect.
If the text doesn't say it, the field is empty (shown as "-").

| Field | Rule | Example |
| --- | --- | --- |
| ingredients | Base substances named in the text, lowercase | "creatine HCl" -> creatine |
| form | The specific chemical or brand form, if named | creatine HCl, creatine monohydrate |
| dose | This product's amount, numbers and units as written. A dose that is only a comparison is not the dose | "5,250mg" -> 5250 mg; "the power of 5 g in 2 tablets" -> 2 tablet |
| duration | How long it was taken, in weeks | "8-week study" -> 8 |
| population | Who, copied in full | "athletes performing an intense resistance exercise training regimen" |
| comparator | What it is compared with, in full | placebo, ordinary creatine monohydrate |
| effect size | The size as written | 30%, 2.3 kg |
| study cited | Yes if the text mentions a study, clinical proof or research | "clinically proven" -> yes |

**Effects:** one line per effect the claim makes. Each effect has three parts:

- **Outcome**, one of: strength, power, endurance (stamina, more reps), speed (sprints), muscle_mass
  (size, lean muscle, gains), recovery, performance (general athletic/workout performance),
  energy, absorption (uptake, delivery, muscle creatine levels), side_effects, other.
- **Measure**: the specific test or thing measured, only if the text names one (bench press,
  vertical jump, bloating). Otherwise "-".
- **Direction**: increase (increase, boost, enhance, improve, accelerate, "helps improve");
  support (only vague words: supports, maintains, fuels, "helps fuel"); no_difference (no effect,
  equal effect, or "does not cause" / "no side effects"); "-" when the text just lists outcomes
  with no verb ("Strength Endurance Recovery").

## Two rules you need to decide

**1. What counts as a measure?** My draft answers are not consistent here, and they also disagree
with the prompt the model gets (the prompt says "athletic performance" is not a measure; my answer
for m1-24 says it is).

- a) A measure must be more specific than the outcome. "athletic performance" under performance,
  or "workouts", is not a measure (-). **My recommendation**, because otherwise the measure just
  repeats the outcome.
- b) The measure is the shortest phrase naming the thing: "reps", "bench press", not "reps during
  lifting" or "bench press strength". **My recommendation**, because short phrases are easier to
  match reliably.

Items affected: m1-04, m1-05, m1-11, m1-18, m1-20, m1-24, m1-25, m1-30.

**2. Should "5 g" and "5000 mg" count as the same dose when scoring?** The answer keeps the unit
as written (m1-07 is 5250 mg). If the model writes 5.25 g, it is currently marked wrong.
**My recommendation: yes, count them as the same** (scoring converts both to mg), since the
amount is the fact that matters. The answer key still keeps the unit as written.

## Answers to check

26 to check. Already reviewed by you: m1-06, m1-10, m1-15, m1-27.

### m1-01

> INCREASE MUSCLE STRENGTH

| Field | Answer |
| --- | --- |
| ingredients | - |
| form | - |
| dose | - |
| duration (weeks) | - |
| population | - |
| comparator | - |
| effect size | - |
| study cited | no |

Effects (outcome / measure / direction):

- strength / - / increase

Your verdict: 

### m1-02

> ACCELERATES POWER AND RECOVERY FROM EXERCISE

| Field | Answer |
| --- | --- |
| ingredients | - |
| form | - |
| dose | - |
| duration (weeks) | - |
| population | - |
| comparator | - |
| effect size | - |
| study cited | no |

Effects (outcome / measure / direction):

- power / - / increase
- recovery / - / increase

Your verdict: 

### m1-03

> Adding the recommended amount of creatine to your daily regiment will help support your muscle strength, power and recovery from high-intensity exercise.

| Field | Answer |
| --- | --- |
| ingredients | creatine |
| form | - |
| dose | - |
| duration (weeks) | - |
| population | - |
| comparator | - |
| effect size | - |
| study cited | no |

Effects (outcome / measure / direction):

- strength / - / support
- power / - / support
- recovery / - / support

Your verdict: 

### m1-04

> Creatine also enhances the ability to produce higher muscular force, especially during short bouts of maximal exercise. This can result in increased reps during lifting!

| Field | Answer |
| --- | --- |
| ingredients | creatine |
| form | - |
| dose | - |
| duration (weeks) | - |
| population | - |
| comparator | - |
| effect size | - |
| study cited | no |

Effects (outcome / measure / direction):

- strength / muscular force / increase
- endurance / reps during lifting / increase

Your verdict: 

### m1-05

> A study from the Journal of American Dietetic Association shows that creatine supplementation enhances muscular performance during high-intensity resistance exercise.

| Field | Answer |
| --- | --- |
| ingredients | creatine |
| form | - |
| dose | - |
| duration (weeks) | - |
| population | - |
| comparator | - |
| effect size | - |
| study cited | yes |

Effects (outcome / measure / direction):

- performance / muscular performance during resistance exercise / increase

Your verdict: 

### m1-07

> 5,250mg of Creatine Clinically Proven to Increase Strength & Recovery

| Field | Answer |
| --- | --- |
| ingredients | creatine |
| form | - |
| dose | 5250 mg |
| duration (weeks) | - |
| population | - |
| comparator | - |
| effect size | - |
| study cited | yes |

Effects (outcome / measure / direction):

- strength / - / increase
- recovery / - / increase

Your verdict: 

### m1-08

> Creatine Monohydrate is the #1 supplement of choice by bodybuilders, powerlifters and endurance athletes for enhancing strength, power and size.

| Field | Answer |
| --- | --- |
| ingredients | creatine |
| form | creatine monohydrate |
| dose | - |
| duration (weeks) | - |
| population | bodybuilders, powerlifters and endurance athletes |
| comparator | - |
| effect size | - |
| study cited | no |

Effects (outcome / measure / direction):

- strength / - / increase
- power / - / increase
- muscle_mass / - / increase

Your verdict: 

### m1-09

> In a clinical study of 17 healthy, young adults, muscle biopsy results revealed that GNC AMP Creatine HCl 189 resulted in 189% greater muscle creatine uptake relative to benchmark amounts of ordinary creatine monohydrate powder.

| Field | Answer |
| --- | --- |
| ingredients | creatine |
| form | creatine HCl |
| dose | - |
| duration (weeks) | - |
| population | healthy young adults |
| comparator | creatine monohydrate |
| effect size | 189% |
| study cited | yes |

Effects (outcome / measure / direction):

- absorption / muscle creatine uptake / increase

Your verdict: 

### m1-11

> 30% INCREASE IN MUSCLE STRENGTH COMPARED TO PLACEBO

| Field | Answer |
| --- | --- |
| ingredients | - |
| form | - |
| dose | - |
| duration (weeks) | - |
| population | - |
| comparator | placebo |
| effect size | 30% |
| study cited | no |

Effects (outcome / measure / direction):

- strength / - / increase

Your verdict: 

### m1-12

> An 8-week study of athletes performing an intense resistance exercise training regimen demonstrated that those using this proprietary module of whey protein and leucine had greater increases in muscle and strength and size than those on a placebo.

| Field | Answer |
| --- | --- |
| ingredients | whey protein, leucine |
| form | - |
| dose | - |
| duration (weeks) | 8 |
| population | athletes doing intense resistance training |
| comparator | placebo |
| effect size | - |
| study cited | yes |

Effects (outcome / measure / direction):

- muscle_mass / - / increase
- strength / - / increase

Your verdict: 

### m1-13

> In an eight-week randomized double-blind, placebo-controlled study of 30 healthy male volunteers comparing 1 set resistance training + active or carbohydrate placebo to 2 sets resistance training alone with no supplement, the active group showed equal gains in maximal muscle strength and muscle endurance compared to the control group.

| Field | Answer |
| --- | --- |
| ingredients | - |
| form | - |
| dose | - |
| duration (weeks) | 8 |
| population | healthy male volunteers |
| comparator | 2 sets of resistance training without supplement |
| effect size | - |
| study cited | yes |

Effects (outcome / measure / direction):

- strength / maximal muscle strength / no_difference
- endurance / muscle endurance / no_difference

Your verdict: 

### m1-14

> Digestive Enzyme Blend for 12% Greater Protein Breakdown

| Field | Answer |
| --- | --- |
| ingredients | digestive enzyme blend |
| form | - |
| dose | - |
| duration (weeks) | - |
| population | - |
| comparator | - |
| effect size | 12% |
| study cited | no |

Effects (outcome / measure / direction):

- other / protein breakdown / increase

Your verdict: 

### m1-16

> In the body, creatine is converted to creatine phosphate which helps to fuel skeletal muscles and provides support for immediate energy production during high-intensity workouts

| Field | Answer |
| --- | --- |
| ingredients | creatine |
| form | - |
| dose | - |
| duration (weeks) | - |
| population | - |
| comparator | - |
| effect size | - |
| study cited | no |

Effects (outcome / measure / direction):

- energy / immediate energy production / support

Your verdict: 

### m1-17

> 5250mg of Powerful Creatine + Amino Acids to Help Build Muscle

| Field | Answer |
| --- | --- |
| ingredients | creatine, amino acids |
| form | - |
| dose | 5250 mg |
| duration (weeks) | - |
| population | - |
| comparator | - |
| effect size | - |
| study cited | no |

Effects (outcome / measure / direction):

- muscle_mass / - / increase

Your verdict: 

### m1-18

> Supplementing with creatine will also help replenish muscle creatine.

| Field | Answer |
| --- | --- |
| ingredients | creatine |
| form | - |
| dose | - |
| duration (weeks) | - |
| population | - |
| comparator | - |
| effect size | - |
| study cited | no |

Effects (outcome / measure / direction):

- absorption / muscle creatine / increase

Your verdict: 

### m1-19

> ENHANCE Power & Nutrient Delivery to Fuel Lean Muscle & Endurance

| Field | Answer |
| --- | --- |
| ingredients | - |
| form | - |
| dose | - |
| duration (weeks) | - |
| population | - |
| comparator | - |
| effect size | - |
| study cited | no |

Effects (outcome / measure / direction):

- power / - / increase
- absorption / nutrient delivery / increase
- muscle_mass / lean muscle / increase
- endurance / - / increase

Your verdict: 

### m1-20

> The components in this program help increase your endurance and provide the necessary firepower you need to boost your workouts.

| Field | Answer |
| --- | --- |
| ingredients | - |
| form | - |
| dose | - |
| duration (weeks) | - |
| population | - |
| comparator | - |
| effect size | - |
| study cited | no |

Effects (outcome / measure / direction):

- endurance / - / increase
- performance / workouts / increase

Your verdict: 

### m1-21

> Clinically studied ingredients backed by real science. More strength. More power. Bigger gains.

| Field | Answer |
| --- | --- |
| ingredients | - |
| form | - |
| dose | - |
| duration (weeks) | - |
| population | - |
| comparator | - |
| effect size | - |
| study cited | yes |

Effects (outcome / measure / direction):

- strength / - / increase
- power / - / increase
- muscle_mass / - / increase

Your verdict: 

### m1-22

> Increase strength and power

| Field | Answer |
| --- | --- |
| ingredients | - |
| form | - |
| dose | - |
| duration (weeks) | - |
| population | - |
| comparator | - |
| effect size | - |
| study cited | no |

Effects (outcome / measure / direction):

- strength / - / increase
- power / - / increase

Your verdict: 

### m1-23

> Creatine Monohydrate is the most heavily researched and trusted form of creatine, backed by hundreds of studies.

| Field | Answer |
| --- | --- |
| ingredients | creatine |
| form | creatine monohydrate |
| dose | - |
| duration (weeks) | - |
| population | - |
| comparator | - |
| effect size | - |
| study cited | yes |

Effects (outcome / measure / direction):

- none

Your verdict: 

### m1-24

> HELPS IMPROVE ATHLETIC PERFORMANCE

| Field | Answer |
| --- | --- |
| ingredients | - |
| form | - |
| dose | - |
| duration (weeks) | - |
| population | - |
| comparator | - |
| effect size | - |
| study cited | no |

Effects (outcome / measure / direction):

- performance / athletic performance / increase

Your verdict: 

### m1-25

> Take 5 g of creatine monohydrate daily for 8 weeks to boost bench press strength.

| Field | Answer |
| --- | --- |
| ingredients | creatine |
| form | creatine monohydrate |
| dose | 5 g |
| duration (weeks) | 8 |
| population | - |
| comparator | - |
| effect size | - |
| study cited | no |

Effects (outcome / measure / direction):

- strength / bench press strength / increase

Your verdict: 

### m1-26

> 3 g per day of creatine HCl improves sprint performance in female soccer players within 4 weeks.

| Field | Answer |
| --- | --- |
| ingredients | creatine |
| form | creatine HCl |
| dose | 3 g |
| duration (weeks) | 4 |
| population | female soccer players |
| comparator | - |
| effect size | - |
| study cited | no |

Effects (outcome / measure / direction):

- speed / sprint performance / increase

Your verdict: 

### m1-28

> Clinically shown to increase lean muscle mass by 2.3 kg in 12 weeks compared to placebo in older adults.

| Field | Answer |
| --- | --- |
| ingredients | - |
| form | - |
| dose | - |
| duration (weeks) | 12 |
| population | older adults |
| comparator | placebo |
| effect size | 2.3 kg |
| study cited | yes |

Effects (outcome / measure / direction):

- muscle_mass / lean muscle mass / increase

Your verdict: 

### m1-29

> Creatine does not cause hair loss.

| Field | Answer |
| --- | --- |
| ingredients | creatine |
| form | - |
| dose | - |
| duration (weeks) | - |
| population | - |
| comparator | - |
| effect size | - |
| study cited | no |

Effects (outcome / measure / direction):

- side_effects / hair loss / no_difference

Your verdict: 

### m1-30

> 750 mg creatine nitrate per serving for faster recovery between sets.

| Field | Answer |
| --- | --- |
| ingredients | creatine |
| form | creatine nitrate |
| dose | 750 mg |
| duration (weeks) | - |
| population | - |
| comparator | - |
| effect size | - |
| study cited | no |

Effects (outcome / measure / direction):

- recovery / recovery between sets / increase

Your verdict: 
