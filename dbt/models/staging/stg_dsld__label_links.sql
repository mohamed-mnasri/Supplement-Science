-- NIH links between labels, from the current version of each label.
select distinct
    v.dsld_id as from_dsld_id,
    (r.value ->> 'labelId')::int as to_dsld_id,
    r.value ->> 'type' as link_type,
    r.value ->> 'type' in (
        'Package size difference, same product', 'Image difference, same product'
    ) as is_same_product
from {{ ref('stg_dsld__label_versions') }} as v
inner join {{ source('raw', 'dsld_label') }} as l on l.raw_id = v.raw_id
cross join lateral jsonb_array_elements(l.payload -> 'labelRelationships') as r (value)
where v.is_current
