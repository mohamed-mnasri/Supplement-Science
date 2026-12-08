-- One row per ingredient line on a label version: top-level rows and rows nested inside
-- blends. The amount is the one for the first serving size listed (servingSizeOrder 1).
with top_rows as (
    select
        l.raw_id,
        l.dsld_id,
        r.ord::int as row_order,
        null::int as nested_order,
        null::text as parent_name,
        r.value as row_json
    from {{ source('raw', 'dsld_label') }} as l
    cross join lateral jsonb_array_elements(l.payload -> 'ingredientRows') with ordinality as r (value, ord)
),

nested_rows as (
    select
        t.raw_id,
        t.dsld_id,
        t.row_order,
        n.ord::int as nested_order,
        t.row_json ->> 'name' as parent_name,
        n.value as row_json
    from top_rows as t
    cross join lateral jsonb_array_elements(t.row_json -> 'nestedRows') with ordinality as n (value, ord)
),

all_rows as (
    select * from top_rows
    union all
    select * from nested_rows
)

select
    md5(a.raw_id::text || '-' || a.row_order || '-' || coalesce(a.nested_order, 0)) as ingredient_row_id,
    a.raw_id,
    a.dsld_id,
    a.row_order,
    a.nested_order,
    a.parent_name,
    trim(a.row_json ->> 'name') as ingredient_name,
    a.row_json ->> 'ingredientGroup' as ingredient_group,
    a.row_json ->> 'category' as category,
    nullif(a.row_json ->> 'notes', '') as notes,
    (
        select string_agg(f ->> 'name', '; ' order by (f ->> 'order')::int)
        from jsonb_array_elements(a.row_json -> 'forms') as f
    ) as forms,
    q.amount_raw,
    q.unit_raw,
    q.operator
from all_rows as a
left join lateral (
    select
        (x ->> 'quantity')::numeric as amount_raw,
        x ->> 'unit' as unit_raw,
        x ->> 'operator' as operator
    from jsonb_array_elements(a.row_json -> 'quantity') as x
    order by coalesce((x ->> 'servingSizeOrder')::int, 1)
    limit 1
) as q on true
