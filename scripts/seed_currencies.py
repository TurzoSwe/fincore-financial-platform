
import asyncio

import pycountry
from babel.numbers import get_currency_precision

from app.db.session import AsyncSessionLocal
from app.models.currency import Currency


INACTIVE_CODES = {
    "CLF",
    "XAD",
    "XAG",
    "XAU",
    "XBA",
    "XBB",
    "XBC",
    "XBD",
    "XDR",
    "XPD",
    "XPT",
    "XSU",
    "XTS",
    "XUA",
    "XXX",
}


async def seed_currencies():
    async with AsyncSessionLocal() as db:
        count = 0
        active_count = 0
        inactive_count = 0

        try:
            for item in pycountry.currencies:
                code = item.alpha_3

                if len(code) != 3:
                    continue

                name = item.name[:100]
                precision = get_currency_precision(code)
                is_active = code not in INACTIVE_CODES

                existing = await db.get(Currency, code)

                if existing:
                    existing.name = name
                    existing.minor_unit = precision
                    existing.is_active = is_active
                else:
                    db.add(
                        Currency(
                            code=code,
                            name=name,
                            symbol=None,
                            minor_unit=precision,
                            is_active=is_active,
                        )
                    )

                count += 1

                if is_active:
                    active_count += 1
                else:
                    inactive_count += 1

            await db.commit()

            print("Currency seeding successful!")
            print(f"Total currencies: {count}")
            print(f"Active currencies: {active_count}")
            print(f"Inactive currencies: {inactive_count}")

        except Exception:
            await db.rollback()
            raise


if __name__ == "__main__":
    asyncio.run(seed_currencies())
