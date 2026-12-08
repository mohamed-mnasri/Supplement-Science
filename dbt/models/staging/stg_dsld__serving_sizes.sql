-- One row per serving size listed on a label version.
select
    l.raw_id,
    l.dsld_id,
    coalesce((s.value ->> 'order')::int, s.ord::int) as serving_order,
    nullif(s.value ->> 'minQuantity', '')::numeric as min_quantity,
    nullif(s.value ->> 'maxQuantity', '')::numeric as max_quantity,
    nullif(s.value ->> 'unit', '') as unit_raw,
    nullif(s.value ->> 'notes', '') as notes,
    nullif(s.value ->> 'minDailyServings', '')::numeric as min_daily_servings,
    nullif(s.value ->> 'maxDailyServings', '')::numeric as max_daily_servings
from {{ source('raw', 'dsld_label') }} as l
cross join lateral jsonb_array_elements(l.payload -> 'servingSizes') with ordinality as s (value, ord)
