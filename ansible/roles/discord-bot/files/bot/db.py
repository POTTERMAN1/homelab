"""
db.py — aiosqlite helpers for the Discord bot.
All tables are created here on first run.
"""

import aiosqlite

DB_PATH = "/data/bot.db"


async def init_db() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS config (
                key   TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS feeds (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                appid         TEXT    NOT NULL UNIQUE,
                game_name     TEXT    NOT NULL,
                channel_id    TEXT,
                added_at      TEXT    NOT NULL DEFAULT (datetime('now')),
                last_entry_id TEXT
            )
        """)
        await db.commit()


# ---------------------------------------------------------------------------
# Config helpers
# ---------------------------------------------------------------------------


async def get_config(key: str) -> str | None:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT value FROM config WHERE key = ?", (key,)
        ) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else None


async def set_config(key: str, value: str) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO config (key, value) VALUES (?, ?)"
            " ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
        await db.commit()


# ---------------------------------------------------------------------------
# Feed helpers
# ---------------------------------------------------------------------------


async def get_feed(appid: str) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM feeds WHERE appid = ?", (appid,)
        ) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None


async def get_all_feeds() -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM feeds") as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]


async def add_feed(appid: str, game_name: str, channel_id: str | None) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO feeds (appid, game_name, channel_id) VALUES (?, ?, ?)",
            (appid, game_name, channel_id),
        )
        await db.commit()


async def remove_feed(appid: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("DELETE FROM feeds WHERE appid = ?", (appid,))
        await db.commit()
        return cursor.rowcount > 0


async def update_last_entry(appid: str, entry_id: str) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE feeds SET last_entry_id = ? WHERE appid = ?",
            (entry_id, appid),
        )
        await db.commit()
