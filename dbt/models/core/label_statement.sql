-- Printed statements per label version. Marketing claims are the "General Statements" type.
select
    md5(raw_id::text || '-' || statement_order) as statement_id,
    raw_id as label_version_id,
    dsld_id,
    statement_order,
    statement_type,
    statement_text,
    statement_type = 'General Statements: All Other Content' as is_general_statement
from {{ ref('stg_dsld__statements') }}
