from datetime import date, time, timedelta
from decimal import Decimal
import json
from unittest.mock import MagicMock, patch

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import ContactMessage, CustomerProfile
from bookings.models import Booking
from employees.models import Employee
from services.models import Service
from services.seed import ensure_default_services


class DomesticServiceSystemTests(TestCase):
    def setUp(self):
        ensure_default_services()
        self.admin_user = User.objects.create_superuser(
            username='admin_test',
            email='admin@fixora.com',
            password='StrongPassword123!',
        )
        self.customer_user = User.objects.create_user(
            username='john_customer',
            email='john@example.com',
            password='StrongPassword123!',
            first_name='John',
            last_name='Doe',
        )
        CustomerProfile.objects.create(
            user=self.customer_user,
            phone='9876543210',
            address='123 Blue Street, Kochi',
        )
        self.other_customer = User.objects.create_user(
            username='jane_customer',
            email='jane@example.com',
            password='StrongPassword123!',
            first_name='Jane',
            last_name='Smith',
        )
        CustomerProfile.objects.create(
            user=self.other_customer,
            phone='9876500000',
            address='456 White Avenue, Kochi',
        )
        self.service = Service.objects.get(name='Plumbing')

        self.emp_user = User.objects.create_user(
            username='raj_plumber',
            email='raj@fixora.com',
            password='StrongPassword123!',
            first_name='Raj',
            last_name='Kumar',
        )
        self.employee = Employee.objects.create(
            user=self.emp_user,
            phone='9123456789',
            specialization='Plumbing Specialist',
            service=self.service,
            is_available=True,
        )

        self.other_emp_user = User.objects.create_user(
            username='sam_tech',
            email='sam@fixora.com',
            password='StrongPassword123!',
            first_name='Sam',
            last_name='Varghese',
        )
        self.other_employee = Employee.objects.create(
            user=self.other_emp_user,
            phone='9123456780',
            specialization='Electrician',
            is_available=True,
        )

    def test_homepage_and_seeded_services(self):
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Reliable Home Services at Your Doorstep')
        self.assertContains(response, f'href="{reverse("services:list")}"')
        self.assertNotContains(response, 'href="#services"')
        self.assertEqual(Service.objects.count(), 6)
        for name in [
            'Plumbing',
            'Electrical Repairs',
            'House Cleaning',
            'AC Service',
            'Painting',
            'Carpentry',
        ]:
            self.assertTrue(Service.objects.filter(name=name).exists())

    def test_separate_about_and_contact_pages(self):
        about_resp = self.client.get(reverse('about'))
        self.assertEqual(about_resp.status_code, 200)
        self.assertContains(about_resp, 'How Fixora Works')

        contact_resp = self.client.get(reverse('contact'))
        self.assertEqual(contact_resp.status_code, 200)
        self.assertContains(contact_resp, 'Send Us a Message')
        self.assertContains(contact_resp, 'fixorasupport123@gmail.com')

        post_resp = self.client.post(
            reverse('contact'),
            {
                'name': 'John Doe',
                'email': 'john@example.com',
                'subject': 'Plumbing Inquiry',
                'message': 'Need quote for bathroom pipe replacement.',
            },
        )
        self.assertRedirects(post_resp, reverse('contact'))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['fixorasupport123@gmail.com'])
        self.assertEqual(mail.outbox[0].reply_to, ['john@example.com'])
        self.assertIn('Plumbing Inquiry', mail.outbox[0].subject)
        self.assertIn('Need quote for bathroom pipe replacement.', mail.outbox[0].body)

        saved_msg = ContactMessage.objects.get()
        self.assertEqual(saved_msg.name, 'John Doe')
        self.assertFalse(saved_msg.is_read)

        # Customer cannot access admin messages inbox
        self.client.login(username='john_customer', password='StrongPassword123!')
        self.assertRedirects(
            self.client.get(reverse('admin_panel:messages')),
            f"{reverse('accounts:admin_login')}?next={reverse('admin_panel:messages')}",
            fetch_redirect_response=False,
        )

        # Admin sees message on dashboard and messages inbox, toggles read, and deletes
        self.client.login(username='admin_test', password='StrongPassword123!')
        admin_dash = self.client.get(reverse('admin_panel:dashboard'))
        self.assertContains(admin_dash, 'Customer Messages (1)')
        self.assertContains(admin_dash, 'btn-primary w-100 py-2')

        inbox_resp = self.client.get(reverse('admin_panel:messages'))
        self.assertEqual(inbox_resp.status_code, 200)
        self.assertContains(inbox_resp, 'Plumbing Inquiry')
        self.assertContains(inbox_resp, 'Need quote for bathroom pipe replacement.')

        self.client.post(reverse('admin_panel:toggle_message_read', args=[saved_msg.pk]))
        saved_msg.refresh_from_db()
        self.assertTrue(saved_msg.is_read)

        # Dashboard unread count drops to 0 and button reverts to normal outline
        admin_dash_after = self.client.get(reverse('admin_panel:dashboard'))
        self.assertContains(admin_dash_after, 'Customer Messages (0)')
        self.assertNotContains(admin_dash_after, 'btn-primary w-100 py-2')

        self.client.post(reverse('admin_panel:delete_message', args=[saved_msg.pk]))
        self.assertFalse(ContactMessage.objects.filter(pk=saved_msg.pk).exists())

    def test_ai_assistant_button_and_responses(self):
        home_resp = self.client.get(reverse('home'))
        self.assertContains(home_resp, 'id="open-ai-assistant-btn"')
        self.assertContains(home_resp, 'Trusted Household &amp; Maintenance Platform')
        self.assertContains(home_resp, 'id="fixora-assistant-panel"')

        ask_url = reverse('accounts:assistant_ask')
        empty_resp = self.client.post(
            ask_url,
            data='{"question": ""}',
            content_type='application/json',
        )
        self.assertEqual(empty_resp.status_code, 400)

        plumbing_resp = self.client.post(
            ask_url,
            data='{"question": "What is the price of Plumbing?"}',
            content_type='application/json',
        )
        self.assertEqual(plumbing_resp.status_code, 200)
        self.assertIn('Plumbing', plumbing_resp.json()['reply'])
        self.assertIn(str(self.service.price), plumbing_resp.json()['reply'])

        invoice_resp = self.client.post(
            ask_url,
            data='{"question": "How do I download PDF invoice?"}',
            content_type='application/json',
        )
        self.assertEqual(invoice_resp.status_code, 200)
        self.assertIn('Confirm Completed', invoice_resp.json()['reply'])

        symptom_resp = self.client.post(
            ask_url,
            data='{"question": "My bathroom tap is leaking"}',
            content_type='application/json',
        )
        self.assertEqual(symptom_resp.status_code, 200)
        self.assertIn('Plumbing', symptom_resp.json()['reply'])

    def test_customer_registration_and_login(self):
        reg_url = reverse('accounts:register')
        bad_reg = self.client.post(
            reg_url,
            {
                'username': 'alice123',
                'first_name': 'Alice',
                'last_name': 'Mathew',
                'email': 'alice@example.com',
                'phone': '+91 9988776655',
                'address': '789 Garden Road',
                'password1': 'ComplexPass123!',
                'password2': 'ComplexPass123!',
            },
        )
        self.assertEqual(bad_reg.status_code, 200)
        self.assertContains(bad_reg, 'only alphabets')
        self.assertFalse(User.objects.filter(username='alice123').exists())

        response = self.client.post(
            reg_url,
            {
                'username': 'newcustomer',
                'first_name': 'Alice',
                'last_name': 'Mathew',
                'email': 'alice@example.com',
                'phone': '+91 9988776655',
                'address': '789 Garden Road',
                'password1': 'ComplexPass123!',
                'password2': 'ComplexPass123!',
            },
        )
        self.assertRedirects(response, reverse('accounts:login'))
        created_user = User.objects.get(username='newcustomer')
        self.assertTrue(CustomerProfile.objects.filter(user=created_user).exists())

        login_response = self.client.post(
            reverse('accounts:login'),
            {'username': 'newcustomer', 'password': 'ComplexPass123!'},
        )
        self.assertRedirects(login_response, reverse('accounts:dashboard_redirect'), fetch_redirect_response=False)

    def test_customer_booking_creation_validation_isolation_and_cancel(self):
        self.client.login(username='john_customer', password='StrongPassword123!')

        # Past date rejected
        past_date = timezone.localdate() - timedelta(days=1)
        bad_resp = self.client.post(
            reverse('bookings:create', args=[self.service.pk]),
            {
                'booking_date': past_date.isoformat(),
                'booking_time': '10:30',
                'customer_name': 'John Doe',
                'contact_phone': '9876543210',
                'service_address': '123 Blue Street, Kochi',
                'notes': 'Tap leak',
            },
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.assertEqual(Booking.objects.count(), 0)

        # Valid future booking created
        tomorrow = timezone.localdate() + timedelta(days=1)
        ok_resp = self.client.post(
            reverse('bookings:create', args=[self.service.pk]),
            {
                'booking_date': tomorrow.isoformat(),
                'booking_time': '11:00',
                'customer_name': 'John Doe',
                'contact_phone': '9876543210',
                'service_address': '123 Blue Street, Kochi',
                'notes': 'Kitchen sink leak',
            },
        )
        booking = Booking.objects.get()
        self.assertRedirects(ok_resp, reverse('bookings:detail', args=[booking.pk]))
        self.assertEqual(booking.status, Booking.STATUS_PENDING)
        self.assertEqual(booking.total_price, self.service.price)

        # Other customer cannot view or cancel John's booking
        self.client.login(username='jane_customer', password='StrongPassword123!')
        self.assertEqual(self.client.get(reverse('bookings:detail', args=[booking.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('bookings:cancel', args=[booking.pk])).status_code, 404)

        # John cancels while Pending
        self.client.login(username='john_customer', password='StrongPassword123!')
        cancel_resp = self.client.post(reverse('bookings:cancel', args=[booking.pk]))
        self.assertRedirects(cancel_resp, reverse('bookings:detail', args=[booking.pk]))
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.STATUS_CANCELLED)

    def test_end_to_end_admin_assignment_and_employee_completion(self):
        tomorrow = timezone.localdate() + timedelta(days=2)
        booking = Booking.objects.create(
            customer=self.customer_user,
            service=self.service,
            booking_date=tomorrow,
            booking_time=time(14, 0),
            customer_name='John Doe',
            contact_phone='9876543210',
            service_address='123 Blue Street, Kochi',
            total_price=self.service.price,
            status=Booking.STATUS_PENDING,
        )

        # Customer and employee accessing admin dashboard are prompted for admin login credentials
        self.client.login(username='john_customer', password='StrongPassword123!')
        resp = self.client.get(reverse('admin_panel:dashboard'))
        self.assertRedirects(
            resp,
            f"{reverse('accounts:admin_login')}?next={reverse('admin_panel:dashboard')}",
            fetch_redirect_response=False,
        )
        # Moving from customer to admin login asks for admin credentials
        cust_to_admin = self.client.get(reverse('accounts:admin_login'))
        self.assertEqual(cust_to_admin.status_code, 200)
        self.assertContains(cust_to_admin, 'Administrator Login')

        self.client.login(username='raj_plumber', password='StrongPassword123!')
        resp = self.client.get(reverse('admin_panel:dashboard'))
        self.assertRedirects(
            resp,
            f"{reverse('accounts:admin_login')}?next={reverse('admin_panel:dashboard')}",
            fetch_redirect_response=False,
        )
        # Moving from employee to admin login asks for admin credentials
        emp_to_admin = self.client.get(reverse('accounts:admin_login'))
        self.assertEqual(emp_to_admin.status_code, 200)
        self.assertContains(emp_to_admin, 'Administrator Login')

        # Admin logs in through admin portal from employee session
        admin_switch = self.client.post(
            reverse('accounts:admin_login'),
            {'username': 'admin_test', 'password': 'StrongPassword123!'},
        )
        self.assertRedirects(admin_switch, reverse('admin_panel:dashboard'), fetch_redirect_response=False)

        # Moving from admin to employee login asks for employee credentials
        admin_to_emp = self.client.get(reverse('employees:login'))
        self.assertEqual(admin_to_emp.status_code, 200)
        self.assertContains(admin_to_emp, 'Employee Portal')
        admin_to_emp_dash = self.client.get(reverse('employees:dashboard'))
        self.assertRedirects(
            admin_to_emp_dash,
            f"{reverse('employees:login')}?next={reverse('employees:dashboard')}",
            fetch_redirect_response=False,
        )

        # Admin dashboard stats check
        dash_resp = self.client.get(reverse('admin_panel:dashboard'))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertEqual(dash_resp.context['stats']['total_customers'], 2)
        self.assertEqual(dash_resp.context['stats']['total_employees'], 2)
        self.assertEqual(dash_resp.context['stats']['total_services'], 6)
        self.assertEqual(dash_resp.context['stats']['pending_bookings'], 1)

        self.client.post(reverse('admin_panel:accept_booking', args=[booking.pk]))
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.STATUS_ACCEPTED)

        self.client.post(
            reverse('admin_panel:assign_employee', args=[booking.pk]),
            {'employee_id': self.employee.pk},
        )
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.STATUS_ASSIGNED)
        self.assertEqual(booking.employee, self.employee)

        # Other employee cannot see or update Raj's job
        self.client.login(username='sam_tech', password='StrongPassword123!')
        self.assertEqual(self.client.get(reverse('employees:job_detail', args=[booking.pk])).status_code, 404)
        self.assertEqual(
            self.client.post(
                reverse('employees:update_status', args=[booking.pk]),
                {'status': Booking.STATUS_COMPLETED},
            ).status_code,
            404,
        )

        # Customer cannot log in via employee login portal
        self.client.logout()
        non_emp_resp = self.client.post(
            reverse('employees:login'),
            {'username': 'john_customer', 'password': 'StrongPassword123!'},
        )
        self.assertEqual(non_emp_resp.status_code, 200)
        self.assertContains(non_emp_resp, 'not registered as an employee')

        # Raj logs in via employee portal and moves Assigned -> In Progress -> Completed
        self.client.post(
            reverse('employees:login'),
            {'username': 'raj_plumber', 'password': 'StrongPassword123!'},
        )
        emp_dash = self.client.get(reverse('employees:dashboard'))
        self.assertContains(emp_dash, '123 Blue Street, Kochi')
        self.assertContains(emp_dash, '9876543210')

        emp_jobs_all = self.client.get(reverse('employees:jobs'))
        self.assertEqual(emp_jobs_all.status_code, 200)
        self.assertContains(emp_jobs_all, '123 Blue Street, Kochi')
        self.assertContains(emp_jobs_all, 'Start Job (In Progress)')

        emp_jobs_assigned = self.client.get(reverse('employees:jobs') + '?status=Assigned')
        self.assertContains(emp_jobs_assigned, 'Assigned Jobs (Pending Start)')
        self.assertContains(emp_jobs_assigned, 'John Doe')

        self.client.post(
            reverse('employees:update_status', args=[booking.pk]),
            {'status': Booking.STATUS_IN_PROGRESS},
        )
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.STATUS_IN_PROGRESS)

        # Customer cannot cancel or confirm completion before employee marks completed
        self.client.login(username='john_customer', password='StrongPassword123!')
        self.client.post(reverse('bookings:cancel', args=[booking.pk]))
        self.client.post(reverse('bookings:confirm_complete', args=[booking.pk]))
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.STATUS_IN_PROGRESS)
        self.assertFalse(booking.customer_confirmed)

        # Employee marks Completed -> recorded, awaiting customer confirmation
        self.client.login(username='raj_plumber', password='StrongPassword123!')
        self.client.post(
            reverse('employees:update_status', args=[booking.pk]),
            {'status': Booking.STATUS_COMPLETED},
        )
        booking.refresh_from_db()
        self.assertTrue(booking.employee_completed)
        self.assertFalse(booking.customer_confirmed)
        self.assertEqual(booking.status, Booking.STATUS_IN_PROGRESS)

        # Other customer cannot confirm someone else's booking
        self.client.login(username='jane_customer', password='StrongPassword123!')
        self.assertEqual(
            self.client.post(reverse('bookings:confirm_complete', args=[booking.pk])).status_code,
            404,
        )

        # Customer cannot download invoice before confirming completion
        self.client.login(username='john_customer', password='StrongPassword123!')
        pre_invoice = self.client.get(reverse('bookings:invoice_pdf', args=[booking.pk]))
        self.assertRedirects(pre_invoice, reverse('bookings:detail', args=[booking.pk]))

        # Customer confirms completion -> booking becomes Completed
        confirm_resp = self.client.post(reverse('bookings:confirm_complete', args=[booking.pk]))
        self.assertRedirects(confirm_resp, reverse('bookings:detail', args=[booking.pk]))
        booking.refresh_from_db()
        self.assertTrue(booking.employee_completed)
        self.assertTrue(booking.customer_confirmed)
        self.assertEqual(booking.status, Booking.STATUS_COMPLETED)

        # Customer can view HTML invoice and download valid PDF invoice
        html_inv = self.client.get(reverse('bookings:invoice', args=[booking.pk]))
        self.assertEqual(html_inv.status_code, 200)
        self.assertContains(html_inv, f'INV-{booking.pk:05d}')
        self.assertContains(html_inv, 'Download PDF')

        pdf_resp = self.client.get(reverse('bookings:invoice_pdf', args=[booking.pk]))
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp['Content-Type'], 'application/pdf')
        self.assertIn(f'fixora-invoice-{booking.pk:05d}.pdf', pdf_resp['Content-Disposition'])
        self.assertTrue(pdf_resp.content.startswith(b'%PDF-1.4'))
        self.assertTrue(pdf_resp.content.endswith(b'%%EOF\n'))

        # Other customer cannot access or download John's invoice
        self.client.login(username='jane_customer', password='StrongPassword123!')
        self.assertEqual(self.client.get(reverse('bookings:invoice', args=[booking.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('bookings:invoice_pdf', args=[booking.pk])).status_code, 404)

    def test_admin_service_and_employee_crud(self):
        self.client.login(username='admin_test', password='StrongPassword123!')

        # Add service
        self.client.post(
            reverse('admin_panel:service_add'),
            {
                'name': 'Pest Control',
                'description': 'Safe pest control treatment for homes.',
                'price': '1299.00',
                'is_available': 'on',
            },
        )
        pest = Service.objects.get(name='Pest Control')
        self.assertEqual(pest.price, Decimal('1299.00'))

        # Edit service price
        self.client.post(
            reverse('admin_panel:service_edit', args=[pest.pk]),
            {
                'name': 'Pest Control',
                'description': 'Updated pest control treatment.',
                'price': '1399.00',
                'is_available': 'on',
            },
        )
        pest.refresh_from_db()
        self.assertEqual(pest.price, Decimal('1399.00'))

        # Delete service with no bookings
        self.client.post(reverse('admin_panel:service_delete', args=[pest.pk]))
        self.assertFalse(Service.objects.filter(pk=pest.pk).exists())

        # Add & remove employee
        self.client.post(
            reverse('admin_panel:employee_add'),
            {
                'username': 'tempemp',
                'first_name': 'Temp',
                'last_name': 'Worker',
                'email': 'temp@fixora.com',
                'phone': '9000011111',
                'specialization': 'Painter',
                'is_available': 'on',
                'password1': 'ComplexPass123!',
                'password2': 'ComplexPass123!',
            },
        )
        temp_emp = Employee.objects.get(user__username='tempemp')
        self.client.post(reverse('admin_panel:employee_delete', args=[temp_emp.pk]))
        self.assertFalse(Employee.objects.filter(pk=temp_emp.pk).exists())
        self.assertFalse(User.objects.filter(username='tempemp').exists())

    def test_https_email_backend_and_contact_timeout_fallback(self):
        from Domestic_Service.email_backends import HTTPSApiEmailBackend

        fake_resp = MagicMock()
        fake_resp.status = 200
        fake_resp.__enter__.return_value = fake_resp
        fake_resp.__exit__.return_value = False

        with patch('urllib.request.urlopen', return_value=fake_resp) as mocked_open:
            resend_backend = HTTPSApiEmailBackend(provider='resend', api_key='re_test_123', timeout=5)
            msg = mail.EmailMessage(
                subject='Test Subject',
                body='Hello Fixora',
                from_email='Fixora Support <onboarding@resend.dev>',
                to=['fixorasupport123@gmail.com'],
                reply_to=['customer@example.com'],
            )
            self.assertEqual(resend_backend.send_messages([msg]), 1)
            req = mocked_open.call_args[0][0]
            self.assertEqual(req.full_url, 'https://api.resend.com/emails')
            payload = json.loads(req.data.decode('utf-8'))
            self.assertEqual(payload['to'], ['fixorasupport123@gmail.com'])
            self.assertEqual(payload['reply_to'], ['customer@example.com'])

        with patch('urllib.request.urlopen', return_value=fake_resp) as mocked_open:
            brevo_backend = HTTPSApiEmailBackend(provider='brevo', api_key='xkeysib_test_123', timeout=5)
            msg = mail.EmailMessage(
                subject='Brevo Subject',
                body='Hello via Brevo',
                from_email='Fixora <fixorasupport123@gmail.com>',
                to=['fixorasupport123@gmail.com'],
                reply_to=['customer@example.com'],
            )
            self.assertEqual(brevo_backend.send_messages([msg]), 1)
            req = mocked_open.call_args[0][0]
            self.assertEqual(req.full_url, 'https://api.brevo.com/v3/smtp/email')
            payload = json.loads(req.data.decode('utf-8'))
            self.assertEqual(payload['sender']['email'], 'fixorasupport123@gmail.com')
            self.assertEqual(payload['replyTo']['email'], 'customer@example.com')

        with patch('django.core.mail.EmailMessage.send', side_effect=TimeoutError('SMTP blocked')):
            resp = self.client.post(
                reverse('contact'),
                {
                    'name': 'Timeout Tester',
                    'email': 'timeout@example.com',
                    'subject': 'Fallback Test',
                    'message': 'Checking timeout resilience.',
                },
                follow=True,
            )
            self.assertEqual(resp.status_code, 200)
            self.assertContains(resp, 'Your message was saved for our admin team.')
            self.assertTrue(ContactMessage.objects.filter(name='Timeout Tester').exists())
