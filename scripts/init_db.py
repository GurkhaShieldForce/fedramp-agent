"""Initialize database tables."""

import asyncio

from data.models import init_db


async def main() -> None:
    await init_db()
    print("Database initialized.")


if __name__ == "__main__":
    asyncio.run(main())
