# PublicRecords MCP

One MCP server, 44 public-record tools (layoff WARN notices, contractor licences, business entities in 6+ countries, EINs, 990s, SAM.gov and EU TED tenders, SEC filings/13F/Form D, FDA/CPSC/NHTSA recalls, EPA violations, health inspections, nursing-home ratings, Open Payments, NPI, clinical trials, NIH/NSF grants, FMCSA carriers, UK sold prices, city council agendas, liquor licences, trademarks, H-1B, sanctions, CFPB complaints, ZIP demographics and more). Plus `list_data_sources` / `describe_data_source` / `run_data_source` for our other ~137 public actors, and `list_public_record_tools`.

Every tool has a typed input schema and its price in the description. You bring your own Apify token: you pay Apify pay-per-event prices directly (typically $0.0005 to $0.007 per row), we add no markup and store nothing.

## Limits (built in)
- <= 200 rows per call; per-call spend cap default $0.50 (max $5), enforced by Apify (`maxTotalChargeUsd`).
- Per-session cap `PUBLICRECORDS_SESSION_CAP_USD` (default $5), counted as the sum of call caps.
- Only `transparent_meteorite` actors are reachable.

## Install (Claude Code / Desktop / any MCP client)
    claude mcp add publicrecords -e APIFY_TOKEN=<your token> -- python publicrecords_mcp.py

Data is public-record, not legal/credit/employment advice. No personal contact data is sold; facility/company-side data only.

## Docker
    docker build -t publicrecords-mcp . && docker run -i -e APIFY_TOKEN=... publicrecords-mcp

License: MIT
