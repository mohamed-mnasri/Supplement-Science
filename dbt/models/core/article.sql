-- One row per article (its current stored version). Licence is CC BY or CC0 by construction
-- (ADR-003); the citation string carries the attribution CC BY requires.
select
    raw_id as article_version_id,
    pmcid,
    pmc_version,
    pmid,
    doi,
    title,
    abstract,
    article_type,
    pub_year,
    journal,
    keywords,
    license_code,
    is_retracted,
    citation,
    content_hash
from {{ ref('stg_pmc__articles') }}
where is_current
