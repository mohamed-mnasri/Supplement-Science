-- Group labels into products: each connected component of NIH "same product" links is one
-- product (architecture 4.3). Only labels we have stored take part. The product_id is the
-- smallest dsld_id in the group. Flavour links are not used: flavours are related products.
with recursive labels as (
    select dsld_id from {{ ref('stg_dsld__label_versions') }} where is_current
),

edges as (
    select from_dsld_id as a, to_dsld_id as b
    from {{ ref('stg_dsld__label_links') }}
    where is_same_product
      and from_dsld_id in (select dsld_id from labels)
      and to_dsld_id in (select dsld_id from labels)
    union
    select to_dsld_id, from_dsld_id
    from {{ ref('stg_dsld__label_links') }}
    where is_same_product
      and from_dsld_id in (select dsld_id from labels)
      and to_dsld_id in (select dsld_id from labels)
),

reach (start_id, dsld_id) as (
    select dsld_id, dsld_id from labels
    union
    select r.start_id, e.b
    from reach as r
    inner join edges as e on e.a = r.dsld_id
)

select
    start_id as dsld_id,
    min(dsld_id) as product_id,
    count(*) as labels_in_product
from reach
group by start_id
