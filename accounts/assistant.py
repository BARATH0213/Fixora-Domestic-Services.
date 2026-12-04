from django.urls import reverse

from bookings.models import Booking
from services.models import Service
from services.seed import ensure_default_services


DEFAULT_SUGGESTIONS = [
    'What services and prices do you offer?',
    'My tap is leaking, which service?',
    'How do I book a service?',
    'How does completion & PDF invoice work?',
    'What is my booking status?',
]

PROBLEM_KEYWORDS = {
    'Plumbing': ('leak', 'tap', 'pipe', 'sink', 'drain', 'toilet', 'bathroom', 'water', 'clog', 'plumb'),
    'Electrical Repairs': ('wire', 'wiring', 'switch', 'socket', 'fan', 'light', 'bulb', 'mcb', 'power', 'spark', 'electric'),
    'House Cleaning': ('clean', 'cleaning', 'dust', 'kitchen', 'sofa', 'floor', 'bath', 'sanitize', 'maid', 'mop'),
    'AC Service': ('ac', 'air conditioner', 'cooling', 'cool', 'compressor', 'gas', 'hvac', 'split ac'),
    'Painting': ('paint', 'painting', 'wall', 'primer', 'putty', 'color', 'colour', 'texture'),
    'Carpentry': ('wood', 'furniture', 'door', 'lock', 'hinge', 'cupboard', 'wardrobe', 'cabinet', 'table', 'chair', 'carpent'),
}


def _match_specific_service(query, services):
    for service in services:
        name_lower = service.name.lower()
        tokens = [part for part in name_lower.split() if len(part) > 2]
        if name_lower in query or any(tok in query for tok in tokens):
            return service
    for service_name, keywords in PROBLEM_KEYWORDS.items():
        if any(kw in query for kw in keywords):
            for service in services:
                if service.name.lower() == service_name.lower():
                    return service
    return None


def build_assistant_reply(question, user=None):
    """Generate a helpful, live-DB-aware response to Fixora customer and visitor queries."""
    ensure_default_services()
    q = (question or '').strip().lower()
    services = list(Service.objects.all().order_by('name'))

    if not q:
        return {
            'reply': 'Please type a question about Fixora services, bookings, accounts, or invoices.',
            'links': [],
            'suggestions': DEFAULT_SUGGESTIONS,
        }

    # 1. Personalized live booking lookup for signed-in customers
    if user and user.is_authenticated and any(
        kw in q for kw in ('my booking', 'my order', 'my status', 'my technician', 'my job', 'when is my')
    ):
        latest = (
            Booking.objects.filter(customer=user)
            .select_related('service', 'employee__user')
            .first()
        )
        if not latest:
            return {
                'reply': 'You have no bookings yet. Browse our available services to schedule your first visit!',
                'links': [{'label': 'Explore Services', 'url': reverse('services:list')}],
                'suggestions': ['What services and prices do you offer?', 'How do I book a service?'],
            }
        tech_info = (
            f'Assigned technician: {latest.employee.full_name} ({latest.employee.phone}).'
            if latest.employee
            else 'A technician has not been assigned yet.'
        )
        extra = ''
        links = [{'label': f'View Booking #{latest.pk}', 'url': reverse('bookings:detail', args=[latest.pk])}]
        if latest.can_customer_confirm_completion():
            extra = ' Your technician marked the job done — please open the booking to Confirm Completed.'
        elif latest.can_download_invoice():
            extra = ' Your PDF invoice is ready to download!'
            links.append({'label': 'Download PDF Invoice', 'url': reverse('bookings:invoice_pdf', args=[latest.pk])})
        return {
            'reply': (
                f'Your latest booking is #{latest.pk} ({latest.service.name}) scheduled for '
                f'{latest.booking_date.strftime("%d %b %Y")} at {latest.booking_time.strftime("%I:%M %p")}. '
                f'Current status: {latest.status}. {tech_info}{extra}'
            ),
            'links': links,
            'suggestions': ['How does completion & PDF invoice work?', 'How do I cancel a booking?'],
        }

    # 2. Specific service or household problem query (live price and availability from DB)
    matched_service = _match_specific_service(q, services)
    if matched_service and (
        any(kw in q for kw in ('price', 'cost', 'rate', 'charge', 'much', 'detail', 'available', 'book', 'about', 'what', 'which', 'need', 'fix', 'repair', 'broken', 'not working'))
        or any(any(kw in q for kw in kws) for kws in PROBLEM_KEYWORDS.values())
        or len(q.split()) <= 3
    ):
        status_text = 'Available for booking' if matched_service.is_available else 'Currently unavailable'
        links = [
            {'label': f'View {matched_service.name}', 'url': reverse('services:detail', args=[matched_service.pk])},
        ]
        if matched_service.is_available:
            links.append({'label': f'Book {matched_service.name}', 'url': reverse('bookings:create', args=[matched_service.pk])})
        return {
            'reply': (
                f"For that, we recommend {matched_service.name} ({status_text} at ₹{matched_service.price}). "
                f"{matched_service.description}"
            ),
            'links': links,
            'suggestions': [
                'How do I book a service?',
                'What are the booking statuses?',
                'How does completion & PDF invoice work?',
            ],
        }

    # 3. PDF Invoice & Download
    if any(kw in q for kw in ('invoice', 'pdf', 'bill', 'receipt', 'download', 'print')):
        return {
            'reply': (
                'Once your assigned technician marks a job done and you click "Confirm Completed", '
                'the booking status becomes Completed. You will immediately see "View Invoice" '
                '(with Print) and "Download PDF Invoice" buttons on your Customer Dashboard, '
                'Booking History, and Booking Detail pages.'
            ),
            'links': [
                {'label': 'My Bookings', 'url': reverse('bookings:history')},
            ],
            'suggestions': [
                'How does completion verification work?',
                'What are the booking statuses?',
            ],
        }

    # 4. Dual-verification / anti-fraud completion
    if any(kw in q for kw in ('fraud', 'confirm', 'verify', 'verification', 'complete', 'completed')):
        return {
            'reply': (
                'Fixora uses two-step completion verification to prevent fraud: '
                '1) First, the assigned employee marks the work as completed (status stays In Progress '
                'with an "Awaiting Customer Confirm" badge). '
                '2) Next, only you (the customer) can click "Confirm Completed" on your booking. '
                'Only after both confirm does the status change to Completed and unlock your PDF invoice.'
            ),
            'links': [
                {'label': 'Go to My Bookings', 'url': reverse('bookings:history')},
            ],
            'suggestions': [
                'How do I download my PDF invoice?',
                'How do I cancel a booking?',
            ],
        }

    # 5. Cancellation rules
    if any(kw in q for kw in ('cancel', 'cancellation', 'stop booking')):
        return {
            'reply': (
                'You can cancel your own booking anytime while its status is Pending, Accepted, or Assigned '
                'from your Customer Dashboard, Booking History, or Booking Detail page. '
                'Once a technician starts work (In Progress) or marks it done, cancellation is locked.'
            ),
            'links': [
                {'label': 'My Booking History', 'url': reverse('bookings:history')},
            ],
            'suggestions': [
                'What are the booking statuses?',
                'How do I book a service?',
            ],
        }

    # 6. Booking statuses & tracking
    if any(kw in q for kw in ('status', 'track', 'tracking', 'pending', 'accepted', 'assigned', 'progress', 'rejected')):
        return {
            'reply': (
                'Bookings follow 7 clear statuses: '
                'Pending (submitted) -> Accepted (approved by admin) -> Assigned (technician assigned) -> '
                'In Progress (work started / awaiting your confirmation) -> Completed (verified by both). '
                'Cancelled (by customer before work starts) and Rejected (by admin) are also shown clearly.'
            ),
            'links': [
                {'label': 'Track My Bookings', 'url': reverse('bookings:history')},
            ],
            'suggestions': [
                'How does completion verification work?',
                'How do I download my PDF invoice?',
            ],
        }

    # 7. How to book a service
    if any(kw in q for kw in ('book', 'booking', 'schedule', 'appointment', 'how to use', 'how it works')):
        return {
            'reply': (
                'To book a service: 1) Register or log in as a Customer. '
                '2) Open Services and pick a service (Plumbing, Electrical Repairs, House Cleaning, AC Service, Painting, or Carpentry). '
                '3) Click "Book Now", choose a future date and time, enter your contact phone (10-15 digits) and service address, and confirm!'
            ),
            'links': [
                {'label': 'Explore Services', 'url': reverse('services:list')},
                {'label': 'Create Account', 'url': reverse('accounts:register')},
            ],
            'suggestions': [
                'What services and prices do you offer?',
                'What are the booking statuses?',
            ],
        }

    # 8. All services & prices
    if any(kw in q for kw in ('service', 'services', 'price', 'prices', 'cost', 'rate', 'charges', 'offer', 'available')):
        available = [s for s in services if s.is_available]
        if available:
            summary = ', '.join(f'{s.name} (₹{s.price})' for s in available)
            reply = f'We currently offer {len(available)} available services: {summary}. Click Explore Services to view full details or book.'
        else:
            reply = 'No services are currently marked available. Please check back shortly or contact support.'
        return {
            'reply': reply,
            'links': [
                {'label': 'Explore Services', 'url': reverse('services:list')},
            ],
            'suggestions': [
                'My tap is leaking, which service?',
                'How do I book a service?',
                'Tell me about AC Service',
            ],
        }

    # 9. Username, registration, password eye icon
    if any(kw in q for kw in ('username', 'register', 'signup', 'sign up', 'password', 'eye', 'account')):
        return {
            'reply': (
                'When creating a Customer or Employee account, usernames must contain ONLY English alphabets (A-Z, a-z) — '
                'no numbers, spaces, underscores, or symbols (example: "rahul" or "priyadharshini"). '
                'Use a 10-15 digit phone number, and click the eye icon inside any password box to show or hide your password.'
            ),
            'links': [
                {'label': 'Customer Register', 'url': reverse('accounts:register')},
                {'label': 'Customer Login', 'url': reverse('accounts:login')},
            ],
            'suggestions': [
                'How do Employee and Admin logins work?',
                'How do I book a service?',
            ],
        }

    # 10. Employee & Admin portals / switching roles
    if any(kw in q for kw in ('employee', 'technician', 'staff', 'admin', 'portal', 'switch', 'login', 'dashboard')):
        return {
            'reply': (
                'Fixora has 3 dedicated role portals: '
                'Customer Login (/login/), Employee Login (/employees/login/), and Admin Login (/admin-login/). '
                'For security, switching between Customer, Employee, and Admin portals always prompts for that portal\'s login credentials.'
            ),
            'links': [
                {'label': 'Customer Login', 'url': reverse('accounts:login')},
                {'label': 'Employee Login', 'url': reverse('employees:login')},
                {'label': 'Admin Login', 'url': reverse('accounts:admin_login')},
            ],
            'suggestions': [
                'What are the username rules?',
                'How does completion & PDF invoice work?',
            ],
        }

    # 11. Contact / Support / About
    if any(kw in q for kw in ('contact', 'support', 'email', 'phone', 'call', 'helpdesk', 'about', 'hours')):
        return {
            'reply': (
                'You can reach Fixora Support at fixorasupport123@gmail.com or +91 9876543210 '
                '(Monday to Sunday, 8:00 AM - 8:00 PM), or send a message on the Contact page.'
            ),
            'links': [
                {'label': 'Contact Us', 'url': reverse('contact')},
                {'label': 'About Fixora', 'url': reverse('about')},
            ],
            'suggestions': DEFAULT_SUGGESTIONS[:3],
        }

    # 12. Greeting / General fallback
    name = (user.get_full_name() or user.username) if (user and user.is_authenticated) else 'there'
    if any(kw in q for kw in ('hi', 'hello', 'hey', 'hai', 'help', 'start', 'guide')):
        return {
            'reply': (
                f'Hello {name}! I am the Fixora AI Guide. '
                'Ask me anything about our services, live prices, household problems (like leaks or AC issues), '
                'how to book, username rules, booking tracking, completion verification, or downloading PDF invoices.'
            ),
            'links': [
                {'label': 'Explore Services', 'url': reverse('services:list')},
                {'label': 'About Fixora', 'url': reverse('about')},
            ],
            'suggestions': DEFAULT_SUGGESTIONS,
        }

    return {
        'reply': (
            f'Hi {name}, I can help with questions about Fixora! Try asking about '
            'available services & prices, a home issue (like leaking tap or AC cooling), '
            'how to book, username rules (letters only), booking statuses, cancelling a booking, '
            'Customer/Employee/Admin portals, or downloading PDF invoices.'
        ),
        'links': [
            {'label': 'Explore Services', 'url': reverse('services:list')},
            {'label': 'Contact Support', 'url': reverse('contact')},
        ],
        'suggestions': DEFAULT_SUGGESTIONS,
    }
