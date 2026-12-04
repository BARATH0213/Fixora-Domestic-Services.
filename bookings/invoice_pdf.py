import textwrap


def _pdf_safe_text(value):
    """Normalize text for WinAnsi PDF Type1 fonts and escape PDF string literals."""
    text = str(value or '').replace('₹', 'Rs. ')
    text = text.encode('latin-1', errors='replace').decode('latin-1')
    return text.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')


def _wrap_lines(value, width=48, max_lines=3):
    lines = textwrap.wrap(str(value or '-'), width=width) or ['-']
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1][: max(0, width - 3)] + '...'
    return lines


def generate_booking_invoice_pdf(booking):
    """Build a valid single-page A4 PDF invoice for a confirmed completed booking."""
    invoice_no = f'INV-{booking.pk:05d}'
    booking_ref = f'#{booking.pk}'
    issued_date = booking.updated_at.strftime('%d %b %Y, %I:%M %p')
    scheduled_str = f"{booking.booking_date.strftime('%d %b %Y')} at {booking.booking_time.strftime('%I:%M %p')}"
    technician_name = booking.employee.full_name if booking.employee else 'Assigned Technician'
    technician_spec = booking.employee.specialization if booking.employee else 'Domestic Service'
    price_str = f'Rs. {booking.total_price}'

    commands = []

    def add_rect(x, y, w, h, fill_rgb=None, stroke_rgb=None, line_width=1):
        commands.append('q')
        if line_width != 1:
            commands.append(f'{line_width} w')
        if fill_rgb is not None:
            commands.append(f'{fill_rgb[0]:.3f} {fill_rgb[1]:.3f} {fill_rgb[2]:.3f} rg')
        if stroke_rgb is not None:
            commands.append(f'{stroke_rgb[0]:.3f} {stroke_rgb[1]:.3f} {stroke_rgb[2]:.3f} RG')
        op = 'B' if (fill_rgb and stroke_rgb) else ('f' if fill_rgb else 'S')
        commands.append(f'{x} {y} {w} {h} re {op}')
        commands.append('Q')

    def add_text(x, y, text, font='F1', size=11, rgb=(0.059, 0.090, 0.165)):
        safe = _pdf_safe_text(text)
        commands.append('BT')
        commands.append(f'/{font} {size} Tf')
        commands.append(f'{rgb[0]:.3f} {rgb[1]:.3f} {rgb[2]:.3f} rg')
        commands.append(f'1 0 0 1 {x} {y} Tm')
        commands.append(f'({safe}) Tj')
        commands.append('ET')

    def add_line(x1, y1, x2, y2, rgb=(0.85, 0.91, 0.99), width=1):
        commands.append('q')
        commands.append(f'{width} w')
        commands.append(f'{rgb[0]:.3f} {rgb[1]:.3f} {rgb[2]:.3f} RG')
        commands.append(f'{x1} {y1} m {x2} {y2} l S')
        commands.append('Q')

    # Header banner (A4: 595 x 842)
    add_rect(0, 730, 595, 112, fill_rgb=(0.114, 0.306, 0.847))
    add_text(42, 792, 'FIXORA DOMESTIC SERVICES', font='F2', size=20, rgb=(1, 1, 1))
    add_text(42, 770, 'Reliable Home Services at Your Doorstep', font='F1', size=11, rgb=(0.86, 0.93, 1))
    add_text(435, 792, 'INVOICE', font='F2', size=22, rgb=(1, 1, 1))
    add_text(435, 770, invoice_no, font='F2', size=11, rgb=(0.86, 0.93, 1))

    # Invoice summary box
    add_rect(42, 635, 511, 74, fill_rgb=(0.937, 0.965, 1.0), stroke_rgb=(0.749, 0.859, 0.996))
    add_text(58, 686, 'Invoice Number:', font='F2', size=10)
    add_text(158, 686, invoice_no, font='F1', size=10)
    add_text(58, 667, 'Booking Reference:', font='F2', size=10)
    add_text(158, 667, booking_ref, font='F1', size=10)
    add_text(58, 648, 'Completion Status:', font='F2', size=10)
    add_text(158, 648, 'Completed (Verified by Customer)', font='F2', size=10, rgb=(0.024, 0.373, 0.275))

    add_text(345, 686, 'Invoice Date:', font='F2', size=10)
    add_text(425, 686, issued_date, font='F1', size=10)
    add_text(345, 667, 'Service Date:', font='F2', size=10)
    add_text(425, 667, booking.booking_date.strftime('%d %b %Y'), font='F1', size=10)
    add_text(345, 648, 'Total Paid:', font='F2', size=10)
    add_text(425, 648, price_str, font='F2', size=11, rgb=(0.114, 0.306, 0.847))

    # Billed To & Service Provider columns
    add_text(42, 602, 'BILLED TO (CUSTOMER)', font='F2', size=11, rgb=(0.114, 0.306, 0.847))
    add_text(310, 602, 'SERVICE & TECHNICIAN DETAILS', font='F2', size=11, rgb=(0.114, 0.306, 0.847))
    add_line(42, 594, 553, 594)

    add_text(42, 574, booking.customer_name, font='F2', size=11)
    add_text(42, 557, f'Phone: {booking.contact_phone}', font='F1', size=10)
    addr_lines = _wrap_lines(booking.service_address, width=38, max_lines=3)
    y_addr = 540
    for idx, line in enumerate(addr_lines):
        prefix = 'Address: ' if idx == 0 else '         '
        add_text(42, y_addr, f'{prefix}{line}', font='F1', size=10)
        y_addr -= 15

    add_text(310, 574, f'Service: {booking.service.name}', font='F2', size=11)
    add_text(310, 557, f'Scheduled: {scheduled_str}', font='F1', size=10)
    add_text(310, 540, f'Technician: {technician_name}', font='F1', size=10)
    add_text(310, 525, f'Role: {technician_spec}', font='F1', size=10)

    # Line items table
    add_rect(42, 446, 511, 28, fill_rgb=(0.145, 0.388, 0.922))
    add_text(54, 456, 'SERVICE DESCRIPTION', font='F2', size=10, rgb=(1, 1, 1))
    add_text(340, 456, 'SCHEDULED SLOT', font='F2', size=10, rgb=(1, 1, 1))
    add_text(478, 456, 'AMOUNT', font='F2', size=10, rgb=(1, 1, 1))

    add_rect(42, 376, 511, 70, fill_rgb=(0.985, 0.992, 1.0), stroke_rgb=(0.85, 0.91, 0.99))
    add_text(54, 424, booking.service.name, font='F2', size=11)
    desc_lines = _wrap_lines(booking.service.description, width=45, max_lines=2)
    add_text(54, 406, desc_lines[0], font='F1', size=9, rgb=(0.35, 0.42, 0.52))
    if len(desc_lines) > 1:
        add_text(54, 392, desc_lines[1], font='F1', size=9, rgb=(0.35, 0.42, 0.52))

    add_text(340, 424, booking.booking_date.strftime('%d %b %Y'), font='F1', size=10)
    add_text(340, 408, booking.booking_time.strftime('%I:%M %p'), font='F1', size=10)
    add_text(478, 422, price_str, font='F2', size=11)

    # Total box
    add_rect(340, 326, 213, 38, fill_rgb=(0.937, 0.965, 1.0), stroke_rgb=(0.145, 0.388, 0.922))
    add_text(354, 341, 'GRAND TOTAL:', font='F2', size=11)
    add_text(468, 341, price_str, font='F2', size=12, rgb=(0.114, 0.306, 0.847))

    # Verification box
    add_rect(42, 240, 511, 62, fill_rgb=(0.925, 0.992, 0.961), stroke_rgb=(0.655, 0.953, 0.816))
    add_text(58, 281, 'DUAL-VERIFICATION RECORD', font='F2', size=10, rgb=(0.024, 0.373, 0.275))
    add_text(58, 263, f'Employee Work Completed: Yes ({technician_name})', font='F1', size=10, rgb=(0.024, 0.373, 0.275))
    add_text(58, 248, f'Customer Confirmation: Yes ({booking.customer_name})', font='F1', size=10, rgb=(0.024, 0.373, 0.275))

    # Footer
    add_line(42, 96, 553, 96)
    add_text(42, 76, 'Thank you for choosing Fixora Domestic Services!', font='F2', size=10, rgb=(0.114, 0.306, 0.847))
    add_text(42, 60, 'For billing or service support: fixorasupport123@gmail.com | +91 9876543210', font='F1', size=9, rgb=(0.4, 0.45, 0.52))
    add_text(42, 46, 'This is a computer-generated invoice for your confirmed service booking.', font='F1', size=9, rgb=(0.4, 0.45, 0.52))

    stream_data = '\n'.join(commands).encode('latin-1')

    objects = [
        b'1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n',
        b'2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n',
        (
            b'3 0 obj\n'
            b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] '
            b'/Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> '
            b'/Contents 6 0 R >>\n'
            b'endobj\n'
        ),
        b'4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>\nendobj\n',
        b'5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>\nendobj\n',
        (
            f'6 0 obj\n<< /Length {len(stream_data)} >>\nstream\n'.encode('ascii')
            + stream_data
            + b'\nendstream\nendobj\n'
        ),
    ]

    pdf_parts = [b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n']
    offsets = [0]
    current_offset = len(pdf_parts[0])
    for obj in objects:
        offsets.append(current_offset)
        pdf_parts.append(obj)
        current_offset += len(obj)

    xref_offset = current_offset
    xref_lines = [f'xref\n0 {len(objects) + 1}\n0000000000 65535 f \n'.encode('ascii')]
    for offset in offsets[1:]:
        xref_lines.append(f'{offset:010d} 00000 n \n'.encode('ascii'))

    trailer = (
        f'trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n'
        f'startxref\n{xref_offset}\n%%EOF\n'
    ).encode('ascii')

    return b''.join(pdf_parts + xref_lines + [trailer])
