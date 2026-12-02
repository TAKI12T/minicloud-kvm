from fastapi import Depends, HTTPException

from backend.api_auth import get_current_user


def require_reader(
    user: dict = Depends(get_current_user)
):
    if user["role"] not in {
        "admin", "operator", "viewer"
    }:
        raise HTTPException(
            status_code=403,
            detail="Permissions insuffisantes"
        )

    return user


def require_operator(
    user: dict = Depends(get_current_user)
):
    if user["role"] not in {
        "admin", "operator"
    }:
        raise HTTPException(
            status_code=403,
            detail="Permissions insuffisantes"
        )

    return user
