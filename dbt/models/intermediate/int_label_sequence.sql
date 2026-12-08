-- Order the labels inside each product (architecture 4.3). If every label in the product has a
-- version code like "V2", "REV04" or "Rev. #02", order by that number; otherwise by the date NIH
-- captured the label, then dsld_id. The order is inferred and must be shown as inferred.
with labels as (
    select
        g.product_id,
        v.dsld_id,
        v.entry_date,
        substring(v.product_version_code from '^(?:[Vv]|[Rr][Ee][Vv]\.?\s*#?)\s*(\d{1,3})$')::int
            as version_number
    from {{ ref('int_product_groups') }} as g
    inner join {{ ref('stg_dsld__label_versions') }} as v
        on v.dsld_id = g.dsld_id and v.is_current
),

basis as (
    select
        product_id,
        bool_and(version_number is not null) and count(distinct version_number) = count(*)
            as use_version_code
    from labels
    group by product_id
)

select
    l.product_id,
    l.dsld_id,
    case when b.use_version_code then 'version_code' else 'entry_date' end as sequence_basis,
    row_number() over (
        partition by l.product_id
        order by
            case when b.use_version_code then l.version_number end,
            l.entry_date nulls last,
            l.dsld_id
    ) as inferred_sequence
from labels as l
inner join basis as b on b.product_id = l.product_id
