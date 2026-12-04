from .models import ContactMessage
from .utils import get_user_role


def user_role_context(request):
    """Expose the current user's role and unread admin message count to templates."""
    role = get_user_role(getattr(request, 'user', None))
    unread_messages_count = ContactMessage.objects.filter(is_read=False).count() if role == 'admin' else 0
    return {
        'user_role': role,
        'unread_messages_count': unread_messages_count,
    }
