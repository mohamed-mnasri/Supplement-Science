# Web pages and API

`uv run supsci serve` starts the app on http://127.0.0.1:8000. Selections travel in the URL
(`ids=` repeated or comma-separated), so every page can be bookmarked.

## Pages

| Path | Page |
| --- | --- |
| `GET /` | Overview and research coverage per supplement |
| `GET /products?q=&supplement=` | Label search (name or brand, supplement filter); tick products to compare |
| `GET /products/{dsld_id}` | Product page: serving, ingredients, statements, label history |
| `GET /products/compare?ids=1,2` | Side-by-side ingredient table (2–4 products) |
| `GET /research?q=&supplement=&study_type=&year_from=` | Paper list or hybrid search |
| `GET /research/{pmcid}` | Paper page: metadata, abstract, passages, ask box |
| `GET /research/compare?ids=PMC1,PMC2` | Side-by-side paper table |
| `GET /ask?ids=PMC1,PMC2` | Ask questions across the selected papers |
| `POST /ask` (form: `question`, `ids`) | Answer fragment (HTMX) |

## JSON

| Endpoint | Returns |
| --- | --- |
| `GET /api/products?q=&supplement=` | Current label versions with ingredient names |
| `GET /api/products/{dsld_id}` | Label, ingredients, statements, versions, detected changes, source URL |
| `GET /api/papers?q=&supplement=` | Papers (hybrid search when `q` is given) with excerpts |
| `GET /api/papers/{pmcid}` | Paper metadata, abstract and passages |
| `POST /api/ask` `{"question": "...", "pmcids": ["PMC..."]}` | `status` (`answered`, `not_found`, `out_of_scope`), `answer`, verified `citations` (quote, pmcid, section), `rejected` quotes, the `sources` given to the model, `note` |
| `GET /healthz` | `{"status": "ok"}` |

## CLI

`supsci search "<question>"`, `supsci ask "<question>" -p PMC... [-p PMC...]`,
`supsci evaluate --suite rag|retrieval --split dev|heldout`, plus the data jobs listed in
[setup.md](setup.md).
