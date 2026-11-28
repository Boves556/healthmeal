import asyncio

import psycopg

from app.database import database_url


DATABASE_PROBE_TIMEOUT_SECONDS = 3


async def database_ready() -> bool:
    try:
        url = database_url("application")
        async with asyncio.timeout(DATABASE_PROBE_TIMEOUT_SECONDS):
            connection = await psycopg.AsyncConnection.connect(
                host=url.host, port=url.port, dbname=url.database, user=url.username,
                password=url.password, connect_timeout=3, autocommit=True,
            )
            async with connection:
                await connection.execute("SELECT 1")
    except (psycopg.Error, TimeoutError, ValueError):
        return False
    return True
