import json
import os
import tempfile

import pytest
from fastmcp import Client

from server import mcp


@pytest.fixture(autouse=True)
def use_temp_db(tmp_path):
    """Use a temporary database for each test."""
    db_path = str(tmp_path / "test.db")
    os.environ["SQLITE_DB_PATH"] = db_path
    yield
    os.environ.pop("SQLITE_DB_PATH", None)


async def create_test_table(client: Client, table_name: str = "users"):
    """Helper to create a standard test table."""
    return await client.call_tool(
        "create_table",
        {
            "table_name": table_name,
            "columns": [
                {"name": "id", "type": "INTEGER", "primary_key": True},
                {"name": "name", "type": "TEXT", "not_null": True},
                {"name": "email", "type": "TEXT"},
                {"name": "age", "type": "INTEGER"},
            ],
        },
    )


# --- Test 1: create_table + list_tables ---


@pytest.mark.asyncio
async def test_create_table_then_list():
    async with Client(mcp) as client:
        result = await client.call_tool(
            "create_table",
            {
                "table_name": "products",
                "columns": [
                    {"name": "id", "type": "INTEGER", "primary_key": True},
                    {"name": "name", "type": "TEXT", "not_null": True},
                    {"name": "price", "type": "REAL"},
                ],
            },
        )
        assert "products" in result.data
        assert "created successfully" in result.data

        tables_result = await client.call_tool("list_tables", {})
        tables = json.loads(tables_result.data)
        assert "products" in tables


# --- Test 2: insert_row + verify via query ---


@pytest.mark.asyncio
async def test_insert_row_then_query():
    async with Client(mcp) as client:
        await create_test_table(client)

        insert_result = await client.call_tool(
            "insert_row",
            {
                "table_name": "users",
                "data": {"name": "Alice", "email": "alice@example.com", "age": 30},
            },
        )
        assert "Inserted row" in insert_result.data

        query_result = await client.call_tool(
            "query", {"sql": "SELECT * FROM users"}
        )
        rows = json.loads(query_result.data)
        assert len(rows) == 1
        assert rows[0]["name"] == "Alice"
        assert rows[0]["email"] == "alice@example.com"
        assert rows[0]["age"] == 30


# --- Test 3: insert_rows batch + verify count ---


@pytest.mark.asyncio
async def test_insert_rows_batch():
    async with Client(mcp) as client:
        await create_test_table(client)

        rows_to_insert = [
            {"name": "Alice", "email": "alice@example.com", "age": 30},
            {"name": "Bob", "email": "bob@example.com", "age": 25},
            {"name": "Charlie", "email": "charlie@example.com", "age": 35},
        ]
        result = await client.call_tool(
            "insert_rows",
            {"table_name": "users", "rows": rows_to_insert},
        )
        assert "Inserted 3 rows" in result.data

        query_result = await client.call_tool(
            "query", {"sql": "SELECT COUNT(*) as cnt FROM users"}
        )
        rows = json.loads(query_result.data)
        assert rows[0]["cnt"] == 3


# --- Test 4: query with WHERE clause ---


@pytest.mark.asyncio
async def test_query_with_where():
    async with Client(mcp) as client:
        await create_test_table(client)

        await client.call_tool(
            "insert_rows",
            {
                "table_name": "users",
                "rows": [
                    {"name": "Alice", "email": "alice@example.com", "age": 30},
                    {"name": "Bob", "email": "bob@example.com", "age": 25},
                    {"name": "Charlie", "email": "charlie@example.com", "age": 35},
                ],
            },
        )

        query_result = await client.call_tool(
            "query",
            {"sql": "SELECT * FROM users WHERE age > ?", "params": [28]},
        )
        rows = json.loads(query_result.data)
        assert len(rows) == 2
        names = {r["name"] for r in rows}
        assert names == {"Alice", "Charlie"}


# --- Test 5: update_rows + verify ---


@pytest.mark.asyncio
async def test_update_rows():
    async with Client(mcp) as client:
        await create_test_table(client)

        await client.call_tool(
            "insert_row",
            {
                "table_name": "users",
                "data": {"name": "Alice", "email": "alice@example.com", "age": 30},
            },
        )

        update_result = await client.call_tool(
            "update_rows",
            {
                "table_name": "users",
                "data": {"age": 31, "email": "alice@new.com"},
                "where": "name = ?",
                "params": ["Alice"],
            },
        )
        assert "Updated 1 rows" in update_result.data

        query_result = await client.call_tool(
            "query",
            {"sql": "SELECT * FROM users WHERE name = ?", "params": ["Alice"]},
        )
        rows = json.loads(query_result.data)
        assert rows[0]["age"] == 31
        assert rows[0]["email"] == "alice@new.com"


# --- Test 6: delete_rows + verify ---


@pytest.mark.asyncio
async def test_delete_rows():
    async with Client(mcp) as client:
        await create_test_table(client)

        await client.call_tool(
            "insert_rows",
            {
                "table_name": "users",
                "rows": [
                    {"name": "Alice", "email": "alice@example.com", "age": 30},
                    {"name": "Bob", "email": "bob@example.com", "age": 25},
                ],
            },
        )

        delete_result = await client.call_tool(
            "delete_rows",
            {
                "table_name": "users",
                "where": "name = ?",
                "params": ["Alice"],
            },
        )
        assert "Deleted 1 rows" in delete_result.data

        query_result = await client.call_tool(
            "query", {"sql": "SELECT * FROM users"}
        )
        rows = json.loads(query_result.data)
        assert len(rows) == 1
        assert rows[0]["name"] == "Bob"


# --- Test 7: describe_table ---


@pytest.mark.asyncio
async def test_describe_table():
    async with Client(mcp) as client:
        await create_test_table(client)

        result = await client.call_tool(
            "describe_table", {"table_name": "users"}
        )
        columns = json.loads(result.data)
        assert len(columns) == 4

        col_names = [c["name"] for c in columns]
        assert col_names == ["id", "name", "email", "age"]

        id_col = columns[0]
        assert id_col["type"] == "INTEGER"
        assert id_col["primary_key"] is True

        name_col = columns[1]
        assert name_col["type"] == "TEXT"
        assert name_col["nullable"] is False


# --- Test 8: drop_table ---


@pytest.mark.asyncio
async def test_drop_table():
    async with Client(mcp) as client:
        await create_test_table(client)

        drop_result = await client.call_tool(
            "drop_table", {"table_name": "users"}
        )
        assert "dropped successfully" in drop_result.data

        tables_result = await client.call_tool("list_tables", {})
        tables = json.loads(tables_result.data)
        assert "users" not in tables


# --- Test 9: ToolError on duplicate table ---


@pytest.mark.asyncio
async def test_error_duplicate_table():
    async with Client(mcp) as client:
        await create_test_table(client)

        result = await client.call_tool(
            "create_table",
            {
                "table_name": "users",
                "columns": [{"name": "id", "type": "INTEGER"}],
            },
            raise_on_error=False,
        )
        assert result.is_error
        assert "already exists" in result.content[0].text


# --- Test 10: ToolError on non-SELECT query ---


@pytest.mark.asyncio
async def test_error_non_select_query():
    async with Client(mcp) as client:
        result = await client.call_tool(
            "query",
            {"sql": "DROP TABLE users"},
            raise_on_error=False,
        )
        assert result.is_error
        assert "SELECT" in result.content[0].text


# --- Test 11: ToolError on delete without WHERE ---


@pytest.mark.asyncio
async def test_error_delete_without_where():
    async with Client(mcp) as client:
        result = await client.call_tool(
            "delete_rows",
            {"table_name": "users", "where": ""},
            raise_on_error=False,
        )
        assert result.is_error
        assert "WHERE clause is required" in result.content[0].text


# --- Resource Tests ---


@pytest.mark.asyncio
async def test_resource_tables():
    async with Client(mcp) as client:
        # Empty initially
        result = await client.read_resource("db://tables")
        tables = json.loads(result[0].text)
        assert tables == []

        # After creating a table
        await create_test_table(client)
        result = await client.read_resource("db://tables")
        tables = json.loads(result[0].text)
        assert "users" in tables


@pytest.mark.asyncio
async def test_resource_table_schema():
    async with Client(mcp) as client:
        await create_test_table(client)

        result = await client.read_resource("db://tables/users/schema")
        columns = json.loads(result[0].text)
        assert len(columns) == 4
        assert columns[0]["name"] == "id"
        assert columns[0]["primary_key"] is True


@pytest.mark.asyncio
async def test_resource_table_count():
    async with Client(mcp) as client:
        await create_test_table(client)
        await client.call_tool(
            "insert_rows",
            {
                "table_name": "users",
                "rows": [
                    {"name": "Alice", "email": "a@b.com", "age": 30},
                    {"name": "Bob", "email": "b@b.com", "age": 25},
                ],
            },
        )

        result = await client.read_resource("db://tables/users/count")
        data = json.loads(result[0].text)
        assert data["table"] == "users"
        assert data["count"] == 2


@pytest.mark.asyncio
async def test_resource_db_stats():
    async with Client(mcp) as client:
        await create_test_table(client)
        await client.call_tool(
            "insert_row",
            {
                "table_name": "users",
                "data": {"name": "Alice", "email": "a@b.com", "age": 30},
            },
        )

        result = await client.read_resource("db://stats")
        stats = json.loads(result[0].text)
        assert stats["table_count"] == 1
        assert stats["total_rows"] == 1
        assert stats["file_size_bytes"] > 0
