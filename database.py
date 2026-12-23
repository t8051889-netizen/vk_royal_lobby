import os
import datetime
import aiosqlite
import pytz
from typing import Optional, List, Dict, Any

DATA_DIR = "/data" if os.path.isdir("/data") and os.access("/data", os.W_OK) else "."
DB_PATH = os.path.join(DATA_DIR, "royal_lobby.db")
TIMEZONE = pytz.timezone("Europe/Moscow")

async def init_db() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("PRAGMA journal_mode=WAL;")

        await db.execute("""
            CREATE TABLE IF NOT EXISTS members (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                url TEXT NOT NULL,
                target_id INTEGER NOT NULL,
                target_type TEXT NOT NULL,
                role TEXT NOT NULL,
                status TEXT DEFAULT 'active',
                owner_id INTEGER DEFAULT 0
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS applicants (
                user_id INTEGER PRIMARY KEY,
                status TEXT NOT NULL,
                chosen_plan TEXT DEFAULT 'both',
                updated_at TEXT NOT NULL
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS approved_subscriptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                target_id INTEGER NOT NULL,
                target_type TEXT NOT NULL,
                url TEXT NOT NULL,
                UNIQUE(user_id, target_id, target_type)
            )
        """)
        await db.commit()

async def add_member(
    name: str,
    url: str,
    target_id: int,
    target_type: str,
    role: str,
    status: str = "active",
    owner_id: int = 0
) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT id FROM members WHERE target_id = ? AND target_type = ?",
            (target_id, target_type)
        )
        row = await cur.fetchone()
        if row:
            await db.execute(
                "UPDATE members SET name = ?, url = ?, role = ?, status = ?, owner_id = ? WHERE id = ?",
                (name, url, role, status, owner_id, row[0])
            )
        else:
            await db.execute(
                "INSERT INTO members (name, url, target_id, target_type, role, status, owner_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (name, url, target_id, target_type, role, status, owner_id)
            )
        await db.commit()

async def delete_member(identifier: str) -> bool:
    clean = identifier.strip()
    async with aiosqlite.connect(DB_PATH) as db:
        if clean.isdigit():
            cur = await db.execute("DELETE FROM members WHERE id = ? OR target_id = ?", (int(clean), int(clean)))
        else:
            cur = await db.execute("DELETE FROM members WHERE url LIKE ?", (f"%{clean}%",))
        await db.commit()
        return cur.rowcount > 0

async def update_member_status(url: str, new_status: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("UPDATE members SET status = ? WHERE url LIKE ?", (new_status, f"%{url.strip()}%"))
        await db.commit()
        return cur.rowcount > 0

async def get_members_for_plan(plan: str) -> Dict[str, List[Dict[str, Any]]]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur_adm = await db.execute("SELECT * FROM members WHERE role = 'admin' ORDER BY id ASC")
        admins = [dict(r) for r in await cur_adm.fetchall()]

        if plan == "active":
            cur_mem = await db.execute("SELECT * FROM members WHERE role IN ('active', 'both') ORDER BY id ASC")
        elif plan == "light":
            cur_mem = await db.execute("SELECT * FROM members WHERE role IN ('light', 'both') ORDER BY id ASC")
        else:
            cur_mem = await db.execute("SELECT * FROM members WHERE role != 'admin' ORDER BY id ASC")

        members = [dict(r) for r in await cur_mem.fetchall()]
        return {"admins": admins, "members": members}

async def get_member_by_owner(owner_id: int) -> Optional[Dict[str, Any]]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM members WHERE owner_id = ? ORDER BY id DESC LIMIT 1", (owner_id,))
        row = await cur.fetchone()
        return dict(row) if row else None

async def upsert_applicant(user_id: int, status: str, chosen_plan: Optional[str] = None) -> None:
    now_str = datetime.datetime.now(TIMEZONE).strftime("%Y-%m-%d %H:%M:%S")
    async with aiosqlite.connect(DB_PATH) as db:
        if chosen_plan is not None:
            await db.execute("""
                INSERT INTO applicants (user_id, status, chosen_plan, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    status = excluded.status,
                    chosen_plan = excluded.chosen_plan,
                    updated_at = excluded.updated_at
            """, (user_id, status, chosen_plan, now_str))
        else:
            await db.execute("""
                INSERT INTO applicants (user_id, status, chosen_plan, updated_at)
                VALUES (?, ?, 'both', ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    status = excluded.status,
                    updated_at = excluded.updated_at
            """, (user_id, status, now_str))
        await db.commit()

async def get_applicant(user_id: int) -> Optional[Dict[str, Any]]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM applicants WHERE user_id = ?", (user_id,))
        row = await cur.fetchone()
        return dict(row) if row else None

async def save_approved_subscriptions(user_id: int, items: List[Dict[str, Any]]) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        for it in items:
            await db.execute(
                "INSERT OR IGNORE INTO approved_subscriptions (user_id, target_id, target_type, url) VALUES (?, ?, ?, ?)",
                (user_id, it["target_id"], it["target_type"], it["url"])
            )
        await db.commit()

async def get_all_active_subscriptions() -> List[Dict[str, Any]]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("""
            SELECT s.user_id, s.target_id, s.target_type, s.url
            FROM approved_subscriptions s
            JOIN applicants a ON s.user_id = a.user_id
            WHERE a.status IN ('approved', 'waiting_link') AND s.target_type = 'group'
        """)
        return [dict(r) for r in await cur.fetchall()]

async def fix_broken_urls() -> int:
    slash = chr(47)
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT id, target_id, target_type, url FROM members")
        rows = await cur.fetchall()
        fixed = 0
        for row_id, tid, ttype, url in rows:
            if "vk.ru" not in url and "vk.com" not in url or f"{slash}club" not in url and f"{slash}id" not in url and url.endswith("vk.ru"):
                prefix = "club" if ttype == "group" else "id"
                new_url = f"https:{slash}{slash}vk.ru{slash}{prefix}{tid}"
                await db.execute("UPDATE members SET url = ? WHERE id = ?", (new_url, row_id))
                fixed += 1
        await db.commit()
        return fixed
