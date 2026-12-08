-- Creatine per serving should be between 100 mg and 25 g. Studies use about 3-5 g a day (up to
-- 20-25 g in a loading phase), so amounts outside this range are likely typos or unit mix-ups,
-- or tiny "sprinkled" amounts. It warns rather than fails: real labels do this, and a person
-- should look before anything is changed. On 2026-12-08 it flags 7 lines (5.6 mg to 51 mg).
{{ config(severity='warn') }}

select ingredient_row_id, dsld_id, ingredient_name, amount_raw, unit_raw, amount_mg
from {{ ref('label_ingredient') }}
where ingredient = 'creatine'
  and amount_mg is not null
  and (amount_mg < 100 or amount_mg > 25000)
