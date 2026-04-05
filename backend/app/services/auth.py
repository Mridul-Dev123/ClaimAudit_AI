from backend.app.api.dependencies import CurrentUser, get_current_user


def current_user_dependency(user: CurrentUser) -> dict:
    return user
