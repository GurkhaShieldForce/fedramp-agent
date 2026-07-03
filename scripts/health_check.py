"""Verify data freshness for monitoring."""

import asyncio
import sys

import httpx

from core.config import get_settings


async def main() -> None:
    settings = get_settings()
    url = f"{settings.base_url}/api/v1/health"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url)
            data = resp.json()
            print(data)
            if data.get("status") == "unhealthy":
                sys.exit(1)
            if not data.get("rules_fresh", True):
                print("WARNING: Rules are stale")
    except Exception as e:
        print(f"Health check failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
