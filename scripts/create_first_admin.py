
import asyncio
import getpass

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.security import hash_password
from app.core.config import settings
from app.db.session import AsyncSessionLocal, engine
from app.models.user import User


async def create_first_admin():
    database_name = settings.DB_NAME

    print("\n=== FinCore First Admin Bootstrap ===")
    print(f"Target database: {database_name}")

    confirmation = input(
        f"\nType CREATE ADMIN IN {database_name} to continue: "
    ).strip()

    if confirmation != f"CREATE ADMIN IN {database_name}":
        print("Confirmation failed. No changes made.")
        return

    name = input("\nAdmin name: ").strip()
    email = input("Admin email: ").strip().lower()

    if not name or len(name) > 100:
        print("Invalid name. Name must be between 1 and 100 characters.")
        return

    if not email or len(email) > 255:
        print("Invalid email.")
        return

    password = getpass.getpass("Admin password: ")
    password_confirmation = getpass.getpass("Confirm password: ")

    if password != password_confirmation:
        print("Passwords do not match.")
        return

    if len(password) < 12:
        print("Password must contain at least 12 characters.")
        return

    if len(password) > 128:
        print("Password is too long.")
        return

    try:
        async with AsyncSessionLocal() as db:
            async with db.begin():

                existing_admin = await db.execute(
                    select(User.id).where(User.role == "admin").limit(1)
                )

                if existing_admin.scalar_one_or_none() is not None:
                    print("An admin already exists. Bootstrap denied.")
                    return

                existing_user = await db.execute(
                    select(User.id).where(User.email == email)
                )

                if existing_user.scalar_one_or_none() is not None:
                    print("This email is already registered.")
                    return

                admin = User(
                    name=name,
                    email=email,
                    password_hash=hash_password(password),
                    role="admin",
                    is_active=True,
                )

                db.add(admin)
                await db.flush()

        print("\nFirst Admin created successfully.")
        print(f"Admin email: {email}")

    except IntegrityError:
        print(
            "\nAdmin creation failed because of a database constraint. "
            "No changes were committed."
        )

    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(create_first_admin())
