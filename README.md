# Gesetze im Internet MCP Server

An MCP (Model Context Protocol) server that provides access to German federal laws and administrative regulations through the official government portals.

## What it does

This server exposes tools for searching and reading German legal texts, including:

- **Federal laws** (Bundesgesetze) from gesetze-im-internet.de
- **Administrative regulations** (Verwaltungsvorschriften) from verwaltungsvorschriften-im-internet.de

## Running locally

```bash
pip install -r requirements.txt
python server.py
```

The server runs on port 8009 using streamable HTTP transport.

## Docker

```bash
docker build -t gesetze-mcp .
docker run -p 8009:8009 gesetze-mcp
```

Or with docker-compose:

```bash
docker-compose up
```

## Available tools

| Tool | Description |
|------|-------------|
| `gesetze_full_text_search` | Search gesetze-im-internet.de with AND/OR operator support |
| `verwaltungsvorschriften_full_text_search` | Search verwaltungsvorschriften-im-internet.de with AND/OR operator support |
| `gesetze_read` | Fetch and parse a law page from either portal |

## Data source

All data comes from the public German government portals:

- [gesetze-im-internet.de](https://www.gesetze-im-internet.de) – Federal laws maintained by the Federal Ministry of Justice
- [verwaltungsvorschriften-im-internet.de](https://www.verwaltungsvorschriften-im-internet.de) – Administrative regulations

No authentication required.
