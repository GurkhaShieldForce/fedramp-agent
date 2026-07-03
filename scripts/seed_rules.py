"""Seed rules from GitHub."""

import asyncio

from data.indexer import IndexBuilder
from data.ingest import FedrampRulesSyncEngine
from data.models import get_session_factory, init_db


async def main() -> None:
    await init_db()
    factory = get_session_factory()
    async with factory() as session:
        engine = FedrampRulesSyncEngine()
        version = await engine.bootstrap_or_sync(session)
        if version:
            await IndexBuilder(session).rebuild(version)
            print(f"Seeded rules version {version.semver}")
        else:
            print("No rules seeded.")


if __name__ == "__main__":
    asyncio.run(main())
