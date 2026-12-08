-- One immutable row per stored DSLD label version, with its first serving size normalised.
with first_serving as (
    select *
    from {{ ref('stg_dsld__serving_sizes') }}
    where serving_order = 1
)

select
    v.raw_id as label_version_id,
    v.dsld_id,
    g.product_id,
    seq.inferred_sequence,
    seq.sequence_basis,
    v.content_hash,
    v.is_current,
    v.full_name,
    v.brand_name,
    v.product_version_code,
    v.entry_date,
    v.off_market,
    v.physical_state,
    v.servings_per_container,
    s.min_quantity as serving_quantity,
    s.unit_raw as serving_unit_raw,
    su.serving_unit,
    s.min_quantity * su.to_mg as serving_mg,
    s.notes as serving_notes,
    s.max_daily_servings,
    v.first_seen_at,
    v.last_seen_at
from {{ ref('stg_dsld__label_versions') }} as v
left join first_serving as s on s.raw_id = v.raw_id
left join {{ ref('serving_units') }} as su on su.unit_raw = s.unit_raw
left join {{ ref('int_product_groups') }} as g on g.dsld_id = v.dsld_id
left join {{ ref('int_label_sequence') }} as seq on seq.dsld_id = v.dsld_id
