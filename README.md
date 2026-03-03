# SQLite MCP Server

A Model Context Protocol (MCP) server built with [FastMCP](https://github.com/jlowin/fastmcp) that provides full CRUD access to a SQLite database. Clients such as Claude Desktop and Claude Code can create tables, insert rows, query data, update records, and manage schema — all through MCP tools and resources.

## Installation

```bash
uv add fastmcp pytest pytest-asyncio
```

## Running

```bash
# STDIO mode (for Claude Desktop / Claude Code)
uv run python server.py

# Or via FastMCP CLI
fastmcp run server.py
```

The database file defaults to `data/database.db`. Override with the `SQLITE_DB_PATH` environment variable:

```bash
SQLITE_DB_PATH=/path/to/my.db uv run python server.py
```

## Claude Code Setup

Add to your project's `.mcp.json`:

```json
{
  "mcpServers": {
    "sqlite": {
      "command": "uv",
      "args": ["run", "--with", "fastmcp", "fastmcp", "run", "server.py"]
    }
  }
}
```

## Tools

| Tool | Parameters | Description |
|------|-----------|-------------|
| `create_table` | `table_name: str`, `columns: list[dict]` | Create a new table. Each column dict has `name`, `type`, and optional `primary_key`, `not_null`, `default`. Supported types: TEXT, INTEGER, REAL, BLOB, BOOLEAN, DATETIME. |
| `list_tables` | *(none)* | List all table names in the database. |
| `describe_table` | `table_name: str` | Get column info (name, type, nullable, default, primary_key) for a table. |
| `drop_table` | `table_name: str` | Drop a table from the database. |
| `insert_row` | `table_name: str`, `data: dict` | Insert a single row. `data` is a column-to-value mapping. |
| `insert_rows` | `table_name: str`, `rows: list[dict]` | Batch insert multiple rows using `executemany`. |
| `query` | `sql: str`, `params: list` (optional) | Execute a SELECT query. Returns list of dicts. Limited to 1000 rows. Non-SELECT queries are rejected. |
| `update_rows` | `table_name: str`, `data: dict`, `where: str`, `params: list` (optional) | Update rows matching the WHERE clause. WHERE is required for safety. |
| `delete_rows` | `table_name: str`, `where: str`, `params: list` (optional) | Delete rows matching the WHERE clause. WHERE is required for safety. |

## Resources

| URI | Description |
|-----|-------------|
| `db://tables` | JSON array of all table names |
| `db://tables/{table_name}/schema` | JSON schema for a specific table (name, type, nullable, default, primary_key) |
| `db://tables/{table_name}/count` | Row count for a specific table |
| `db://stats` | Database statistics: file size, table count, total rows |

## Testing

Run the full test suite with pytest:

```bash
uv run pytest test_server.py -v
```

Tests use FastMCP's in-memory Client — no running server or network required. Each test gets an isolated temporary database.

## Project Structure

```
server.py          — FastMCP server with all tools and resources
test_server.py     — Pytest test suite (15 tests)
pyproject.toml     — Python dependencies
data/              — Default SQLite database directory
README.md          — This file
```
