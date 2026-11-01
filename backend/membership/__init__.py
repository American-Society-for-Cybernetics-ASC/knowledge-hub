from typing import Annotated

from fastapi import Depends, HTTPException

import database
from auth_module import user_id
from . import membership_module
from .exceptions import NotACurrentMemberError


def current_member(user_id: Annotated[int | None, Depends(user_id)]) -> int:
    """Require an active membership and return the authenticated user's ID."""
    if user_id is None:
        raise HTTPException(401, "Authentication required")

    # Overdue members retain access until their membership is made inactive
    with database.get_session() as session:
        try:
            membership_module.get_active_member(session, user_id)
        except NotACurrentMemberError:
            raise HTTPException(403, "A current membership is required") from None

    return user_id
