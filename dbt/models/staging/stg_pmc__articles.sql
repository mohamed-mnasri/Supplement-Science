-- One row per stored article version, with fields read out of the JATS XML.
with parsed as (
    select
        a.raw_id,
        a.pmcid,
        a.pmc_version,
        a.content_hash,
        a.metadata,
        a.first_seen_at,
        a.last_seen_at,
        a.jats_xml::xml as doc
    from {{ source('raw', 'pmc_article') }} as a
)

select
    raw_id,
    pmcid,
    pmc_version,
    content_hash,
    nullif(metadata ->> 'pmid', '')::bigint as pmid,
    nullif(metadata ->> 'doi', '') as doi,
    metadata ->> 'license_code' as license_code,
    coalesce((metadata ->> 'is_retracted')::boolean, false) as is_retracted,
    metadata ->> 'citation' as citation,
    trim(regexp_replace(
        (xpath('string(/article/front/article-meta/title-group/article-title)', doc))[1]::text,
        '\s+', ' ', 'g'
    )) as title,
    nullif(trim(regexp_replace(array_to_string(
        xpath('/article/front/article-meta/abstract[not(@abstract-type)][1]//text()', doc)::text[],
        ' '
    ), '\s+', ' ', 'g')), '') as abstract,
    (xpath('/article/@article-type', doc))[1]::text as article_type,
    nullif(
        (xpath('string(/article/front/article-meta/pub-date[1]/year)', doc))[1]::text, ''
    )::int as pub_year,
    (xpath('string(/article/front/journal-meta//journal-title)', doc))[1]::text as journal,
    array_to_string(
        xpath('/article/front/article-meta/kwd-group//kwd//text()', doc)::text[], '; '
    ) as keywords,
    row_number() over (partition by pmcid order by last_seen_at desc, raw_id desc) = 1
        as is_current,
    first_seen_at,
    last_seen_at
from parsed
