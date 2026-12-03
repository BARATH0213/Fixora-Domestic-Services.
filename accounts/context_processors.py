from .utils import get_user_role


def user_role_context(request):
    """Expose the current user's application role to all templates."""
    return {
        'user_role': get_user_role(getattr(request, 'user', None)),
    }
