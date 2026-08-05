"""
Connection helper for Lakebase (the Postgres database backing this app).

Postgres doesn't know about OAuth, so under the hood we still connect with
a plain username/password -- the trick is the "password" is a short-lived
token (60 min) that we ask Databricks for right before opening each new
connection, instead of a fixed password sitting in a config file somewhere.
"""

import os

import psycopg
from databricks.sdk import WorkspaceClient
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

# No args needed here -- when this runs as a deployed app it picks up the
# app's own service principal automatically. Locally (with `databricks auth
# login` set up) it just uses your own account instead.
_w = WorkspaceClient()


class OAuthConnection(psycopg.Connection):
    """psycopg connection that grabs a fresh token every time the pool
    needs to open a new physical connection."""

    @classmethod
    def connect(cls, conninfo="", **kwargs):
        # injected automatically once the Lakebase resource is attached to the app
        endpoint_name = os.environ["PGENDPOINT"]
        credential = _w.postgres.generate_database_credential(endpoint=endpoint_name)
        kwargs["password"] = credential.token
        return super().connect(conninfo, **kwargs)


def _build_pool() -> ConnectionPool:
    database = os.environ["PGDATABASE"]
    user = os.environ["PGUSER"]
    host = os.environ["PGHOST"]
    port = os.environ.get("PGPORT", "5432")
    sslmode = os.environ.get("PGSSLMODE", "require")

    conninfo = f"dbname={database} user={user} host={host} port={port} sslmode={sslmode}"
    return ConnectionPool(
        conninfo=conninfo,
        connection_class=OAuthConnection,
        min_size=1,
        max_size=10,
        open=True,
    )


_pool = _build_pool()


def run_query(sql: str, params: tuple | dict | None = None) -> list[dict]:
    """SELECT -> list of dicts."""
    with _pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, params)
            return cur.fetchall()


def run_query_one(sql: str, params: tuple | dict | None = None) -> dict | None:
    """SELECT expected to return 0 or 1 row."""
    rows = run_query(sql, params)
    return rows[0] if rows else None


def run_write(sql: str, params: tuple | dict | None = None) -> list[dict]:
    """INSERT/UPDATE/DELETE. Returns RETURNING rows if the query has them."""
    with _pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, params)
            conn.commit()
            if cur.description:
                return cur.fetchall()
            return []
