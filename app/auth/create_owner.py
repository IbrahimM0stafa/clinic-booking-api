"""Command that creates a platform owner: python -m app.auth.create_owner

There is no endpoint for this, so only someone with access to the server can do it.
"""

from getpass import getpass

from pydantic import ValidationError

from app.auth.models import Role
from app.auth.schemas import RegisterRequest
from app.auth.service import add_user
from app.core.database import SessionLocal
from app.core.errors import ConflictError


def main() -> None:
    try:
        data = RegisterRequest(
            email=input("Email: "),
            full_name=input("Full name: "),
            phone=input("Phone: "),
            password=getpass("Password (hidden while you type): "),
        )
    except ValidationError as exc:
        # Printing exc itself would also show the password.
        problems = [f"{error['loc'][0]}: {error['msg']}" for error in exc.errors()]
        raise SystemExit("\n".join(problems)) from None

    with SessionLocal() as db:
        try:
            owner = add_user(db, data, Role.PLATFORM_OWNER)
            db.commit()
        except ConflictError as exc:
            raise SystemExit(str(exc)) from None
        print(f"Platform owner created: {owner.email}")


# True only when this file is run as a command, not when it is imported.
if __name__ == "__main__":
    main()
