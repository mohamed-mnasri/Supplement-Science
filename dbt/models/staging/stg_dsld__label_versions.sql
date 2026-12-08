-- One row per stored label version, with typed columns. `contacts` is deliberately not selected.
select
    l.raw_id,
    l.dsld_id,
    l.content_hash,
    l.first_seen_at,
    l.last_seen_at,
    nullif(trim(l.payload ->> 'fullName'), '') as full_name,
    nullif(trim(l.payload ->> 'brandName'), '') as brand_name,
    nullif(trim(l.payload ->> 'productVersionCode'), '') as product_version_code,
    nullif(l.payload ->> 'entryDate', '')::date as entry_date,
    coalesce((l.payload ->> 'offMarket')::int, 0) = 1 as off_market,
    nullif(l.payload ->> 'servingsPerContainer', '')::numeric as servings_per_container,
    l.payload -> 'physicalState' ->> 'langualCodeDescription' as physical_state,
    row_number() over (partition by l.dsld_id order by l.last_seen_at desc, l.raw_id desc) = 1
        as is_current
from {{ source('raw', 'dsld_label') }} as l
