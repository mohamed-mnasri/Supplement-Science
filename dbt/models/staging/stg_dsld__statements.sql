-- One row per printed statement on a label version (marketing text, directions, warnings).
select
    l.raw_id,
    l.dsld_id,
    s.ord::int as statement_order,
    s.value ->> 'type' as statement_type,
    trim(s.value ->> 'notes') as statement_text
from {{ source('raw', 'dsld_label') }} as l
cross join lateral jsonb_array_elements(l.payload -> 'statements') with ordinality as s (value, ord)
where nullif(trim(s.value ->> 'notes'), '') is not null
