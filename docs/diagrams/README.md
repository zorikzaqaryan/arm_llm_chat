# Downloadable application-flow diagrams

PNG and SVG exports of the live architecture (2026-12-16). Source for each chart is the matching
`.mmd` file; regenerate with:

```bash
npx --yes @mermaid-js/mermaid-cli@11.4.2 -i docs/diagrams/NAME.mmd -o docs/diagrams/NAME.png -b white -s 2
```

| File | What it shows |
|---|---|
| [app-flow-overview.png](app-flow-overview.png) / [.svg](app-flow-overview.svg) | End-to-end ingest + chat (corrected vs a vector-only sketch) |
| [chat-retrieval-detail.png](chat-retrieval-detail.png) / [.svg](chat-retrieval-detail.svg) | Hybrid search: dense + keyword ranking → Postgres text load |
| [ingest-flow.png](ingest-flow.png) / [.svg](ingest-flow.svg) | Upload → extract → chunk → embed → publish |

Related prose diagrams: [architecture-diagrams.md](../architecture-diagrams.md).
