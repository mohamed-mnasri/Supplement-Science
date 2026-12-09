-- One row per ingredient line, with the amount converted to mg where that is possible.
-- amount_mg stays null for IU, calories, "not provided" (NP) blends and unknown units.
with rows as (
    select * from {{ ref('stg_dsld__ingredient_rows') }}
),

forms as (
    select
        r.ingredient_row_id,
        f.form,
        row_number() over (partition by r.ingredient_row_id order by f.sort_order) as rn
    from rows as r
    inner join {{ ref('creatine_forms') }} as f
        on lower(r.ingredient_name || ' ' || coalesce(r.forms, '')) like '%' || f.pattern || '%'
)

select
    r.ingredient_row_id,
    r.raw_id as label_version_id,
    r.dsld_id,
    r.row_order,
    r.nested_order,
    r.ingredient_name,
    r.ingredient_group,
    syn.ingredient,
    case when syn.ingredient = 'creatine' then fm.form end as form,
    r.forms as forms_raw,
    r.amount_raw,
    r.unit_raw,
    coalesce(u.unit_kind, case when r.unit_raw is null then 'missing' else 'unknown' end)
        as unit_kind,
    -- Over 200 g in one serving is a data-entry error (e.g. DSLD 217150 lists 223,007 mg):
    -- kept as amount_raw, left out of amount_mg.
    case
        when r.operator = '=' and r.amount_raw * u.to_mg <= 200000 then r.amount_raw * u.to_mg
    end as amount_mg,
    r.operator,
    (r.nested_order is not null or r.category = 'blend') as in_blend,
    r.parent_name as blend_name,
    coalesce(u.unit_kind, '') <> 'not_provided' and r.amount_raw is not null
        as amount_disclosed
from rows as r
left join {{ ref('units') }} as u on u.unit_raw = r.unit_raw
left join {{ ref('ingredient_synonyms') }} as syn on syn.ingredient_group = r.ingredient_group
left join forms as fm on fm.ingredient_row_id = r.ingredient_row_id and fm.rn = 1
