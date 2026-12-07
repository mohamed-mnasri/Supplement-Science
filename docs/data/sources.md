# Source and licence register

Living register. Update in the same change as any new source or terms change.

| Source | Use | Access | Account / card | Licence and terms | Verified | Personal data handling |
| --- | --- | --- | --- | --- | --- | --- |
| [DSLD API](https://dsldapi.od.nih.gov/) v9.6.0 | Labels, ingredients, statements, label relationships | REST, `api.ods.od.nih.gov/dsld/v9` | None / none | CC0 1.0 (API docs); rate limits undocumented | 2026-12-07, 370 records | Drop `contacts` field |
| PubMed / PMC E-utilities | Article discovery and metadata | REST | None (free API key optional, raises 3 to 10 requests/s) / none | NCBI usage policies; abstracts may be copyrighted, so metadata only unless CC BY / CC0 | 2026-12-07 | Authors kept only inside citation strings |
| [PMC Cloud Service](https://ncbiinsights.ncbi.nlm.nih.gov/2026/02/12/pmc-article-dataset-distribution-services/) (`pmc-oa-opendata` on AWS) | Full text (XML, text) and per-article licence and retraction flags | HTTPS or S3, individual files | None / none | Per-article `license_code`; ingest CC BY and CC0 only (ADR-003); keep attribution via citation | 2026-12-07, 40 records | No participant-level data stored |
| [ODS fact sheets](https://ods.od.nih.gov/factsheets/ExerciseAndAthleticPerformance-HealthProfessional/) | Curated reference for sanity checks | Web pages; scripted access blocked by Cloudflare | None / none | To confirm (US federal work is usually public domain) | Partly | None |
| [Crossref retractions](https://crossref.org/documentation/retrieve-metadata/retraction-watch/) | Retraction and correction flags | REST API; Retraction Watch CSV on GitLab | None / none | To confirm for the Retraction Watch dataset | 2026-12-07, API count only | None |
