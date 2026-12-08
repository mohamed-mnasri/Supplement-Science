-- One row per product (a group of NIH-linked label versions).
with members as (
    select
        g.product_id,
        g.labels_in_product,
        v.dsld_id,
        v.brand_name,
        v.full_name,
        v.entry_date
    from {{ ref('int_product_groups') }} as g
    inner join {{ ref('stg_dsld__label_versions') }} as v
        on v.dsld_id = g.dsld_id and v.is_current
)

select
    product_id,
    mode() within group (order by brand_name) as brand,
    (array_agg(full_name order by m.entry_date desc nulls last, m.dsld_id desc))[1] as canonical_name,
    count(*) as label_count,
    min(entry_date) as first_entry_date,
    max(entry_date) as last_entry_date,
    case when count(*) > 1 then 'nih_same_product_links' else 'single_label' end as link_basis,
    bool_or(c.dsld_id is not null) as contains_creatine
from members as m
left join (
    select distinct dsld_id from {{ ref('label_ingredient') }} where ingredient = 'creatine'
) as c on c.dsld_id = m.dsld_id
group by product_id
