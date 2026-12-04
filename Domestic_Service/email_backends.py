import json
import urllib.error
import urllib.request
from email.utils import parseaddr

from django.core.mail.backends.base import BaseEmailBackend


class HTTPSApiEmailBackend(BaseEmailBackend):
    """Send emails over HTTPS (port 443) for hosts like Render free tier that block SMTP ports."""

    ENDPOINTS = {
        'resend': 'https://api.resend.com/emails',
        'brevo': 'https://api.brevo.com/v3/smtp/email',
    }

    def __init__(self, provider='resend', api_key='', timeout=8, fail_silently=False, **kwargs):
        super().__init__(**kwargs)
        self.provider = (provider or 'resend').strip().lower()
        self.api_key = (api_key or '').strip()
        self.timeout = timeout
        self.fail_silently = fail_silently
        if self.provider not in self.ENDPOINTS:
            raise ValueError(f'Unsupported HTTPS email provider: {self.provider!r}')

    def send_messages(self, email_messages):
        """Send each EmailMessage via the configured HTTPS API provider."""
        if not email_messages:
            return 0
        sent_count = 0
        for message in email_messages:
            if self._send_single(message):
                sent_count += 1
        return sent_count

    def _send_single(self, message):
        if not message.to:
            return False
        if not self.api_key:
            if self.fail_silently:
                return False
            raise RuntimeError(f'API key is not configured for HTTPS email provider {self.provider!r}.')

        payload, headers = self._build_request(message)
        req = urllib.request.Request(
            self.ENDPOINTS[self.provider],
            data=json.dumps(payload).encode('utf-8'),
            headers=headers,
            method='POST',
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                if 200 <= response.status < 300:
                    return True
                raise RuntimeError(f'Email API returned status {response.status}')
        except urllib.error.HTTPError as exc:
            error_body = exc.read().decode('utf-8', errors='replace')
            if self.fail_silently:
                return False
            raise RuntimeError(f'Email API error {exc.code}: {error_body}') from exc
        except Exception:
            if self.fail_silently:
                return False
            raise

    def _build_request(self, message):
        common_headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'User-Agent': 'Fixora-Django/1.0',
        }
        if self.provider == 'resend':
            payload = {
                'from': message.from_email,
                'to': list(message.to),
                'subject': message.subject,
                'text': message.body,
            }
            if message.reply_to:
                payload['reply_to'] = list(message.reply_to)
            headers = {
                **common_headers,
                'Authorization': f'Bearer {self.api_key}',
            }
            return payload, headers

        sender_name, sender_email = parseaddr(message.from_email)
        sender_obj = {'email': sender_email or message.from_email}
        if sender_name:
            sender_obj['name'] = sender_name
        payload = {
            'sender': sender_obj,
            'to': [{'email': addr} for addr in message.to],
            'subject': message.subject,
            'textContent': message.body,
        }
        if message.reply_to:
            reply_name, reply_email = parseaddr(message.reply_to[0])
            reply_obj = {'email': reply_email or message.reply_to[0]}
            if reply_name:
                reply_obj['name'] = reply_name
            payload['replyTo'] = reply_obj
        headers = {
            **common_headers,
            'api-key': self.api_key,
        }
        return payload, headers
