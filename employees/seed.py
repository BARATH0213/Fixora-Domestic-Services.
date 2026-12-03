from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import User
from django.db import transaction

from services.models import Service
from services.seed import ensure_default_services

from .models import Employee

DEFAULT_EMPLOYEE_PASSWORD = 'emp@123'

EMPLOYEES_BY_SERVICE = {
    'Plumbing': [
        ('Murugan', 'Velu', 'muruganvelu', 'Senior Plumber', '9840010001', 'T Nagar, Chennai'),
        ('Senthil', 'Nathan', 'senthilnathan', 'Pipe Fitting Specialist', '9840010002', 'RS Puram, Coimbatore'),
        ('Selvam', 'Pandian', 'selvampandian', 'Leak & Drain Expert', '9840010003', 'Anna Nagar, Madurai'),
        ('Muthu', 'Kumar', 'muthukumar', 'Bathroom Maintenance Tech', '9840010004', 'Thillai Nagar, Trichy'),
        ('Arumugam', 'Rajan', 'arumugamrajan', 'Water Tank & Pump Tech', '9840010005', 'Fairlands, Salem'),
        ('Ganesh', 'Moorthy', 'ganeshmoorthy', 'Sanitaryware Specialist', '9840010006', 'Adyar, Chennai'),
        ('Pandi', 'Durai', 'pandidurai', 'Tap & Valve Technician', '9840010007', 'Palayamkottai, Tirunelveli'),
        ('Velmurugan', 'Samy', 'velmurugansamy', 'Residential Plumber', '9840010008', 'Perundurai Road, Erode'),
        ('Palani', 'Swamy', 'palaniswamy', 'Drain Unclogging Expert', '9840010009', 'Gandhipuram, Coimbatore'),
        ('Ramar', 'Kannan', 'ramarkannan', 'Pipeline Repair Tech', '9840010010', 'Medical College Road, Thanjavur'),
    ],
    'Electrical Repairs': [
        ('Karthik', 'Rajan', 'karthikrajan', 'Certified Electrician', '9840020001', 'Velachery, Chennai'),
        ('Saravanan', 'Babu', 'saravananbabu', 'Switchboard & Wiring Tech', '9840020002', 'Peelamedu, Coimbatore'),
        ('Vignesh', 'Waran', 'vigneshwaran', 'MCB & Inverter Specialist', '9840020003', 'KK Nagar, Madurai'),
        ('Aravind', 'Swamy', 'aravindswamy', 'Lighting Installation Tech', '9840020004', 'Cantonment, Trichy'),
        ('Prabhu', 'Shankar', 'prabhushankar', 'Home Electrical Engineer', '9840020005', 'Katpadi, Vellore'),
        ('Manikandan', 'Selvam', 'manikandanselvam', 'Appliance Wiring Tech', '9840020006', 'Hasthampatti, Salem'),
        ('Dinesh', 'Babu', 'dineshbabu', 'Fault Diagnostic Tech', '9840020007', 'Tambaram, Chennai'),
        ('Suresh', 'Kannan', 'sureshkannan', 'Ceiling Fan & Fixture Tech', '9840020008', 'Vannarpettai, Tirunelveli'),
        ('Balamurugan', 'Sundar', 'balamurugansundar', 'Panel Maintenance Tech', '9840020009', 'Surampatti, Erode'),
        ('Kumaran', 'Vel', 'kumaranvel', 'Residential Electrician', '9840020010', 'Anna Nagar, Chennai'),
    ],
    'House Cleaning': [
        ('Priya', 'Dharshini', 'priyadharshini', 'Deep Cleaning Lead', '9840030001', 'Mylapore, Chennai'),
        ('Kavitha', 'Murugan', 'kavithamurugan', 'Kitchen & Bath Specialist', '9840030002', 'Saibaba Colony, Coimbatore'),
        ('Divya', 'Bharathi', 'divyabharathi', 'Home Sanitization Expert', '9840030003', 'Simmakkal, Madurai'),
        ('Revathi', 'Sundaram', 'revathisundaram', 'Floor & Carpet Cleaner', '9840030004', 'Srirangam, Trichy'),
        ('Meenakshi', 'Sundaresan', 'meenakshisundaresan', 'Full Home Cleaning Tech', '9840030005', 'Mattuthavani, Madurai'),
        ('Deepa', 'Lakshmi', 'deepalakshmi', 'Sofa & Upholstery Cleaner', '9840030006', 'Porur, Chennai'),
        ('Nithya', 'Kalyani', 'nithyakalyani', 'Hygiene & Disinfection Tech', '9840030007', 'Race Course, Coimbatore'),
        ('Shanthi', 'Malar', 'shanthimalar', 'Window & Glass Cleaner', '9840030008', 'Alagapuram, Salem'),
        ('Janaki', 'Raman', 'janakiraman', 'Move-in Cleaning Expert', '9840030009', 'Old Bus Stand, Thanjavur'),
        ('Lakshmi', 'Narayanan', 'lakshminarayanan', 'Residential Cleaning Pro', '9840030010', 'Chromepet, Chennai'),
    ],
    'AC Service': [
        ('Prakash', 'Velu', 'prakashvelu', 'Split AC Technician', '9840040001', 'Guindy, Chennai'),
        ('Sathish', 'Kumar', 'sathishkumar', 'AC Gas & Cooling Expert', '9840040002', 'Singanallur, Coimbatore'),
        ('Rajesh', 'Kannan', 'rajeshkannan', 'HVAC Maintenance Tech', '9840040003', 'Tallakulam, Madurai'),
        ('Elangovan', 'Mani', 'elangovanmani', 'Coil & Jet Wash Tech', '9840040004', 'Woraiyur, Trichy'),
        ('Anand', 'Babu', 'anandbabu', 'Window & Split AC Pro', '9840040005', 'Sathuvachari, Vellore'),
        ('Siva', 'Subramanian', 'sivasubramanian', 'Compressor Repair Tech', '9840040006', 'Junction Road, Tirunelveli'),
        ('Naveen', 'Prasad', 'naveenprasad', 'AC Installation Expert', '9840040007', 'OMR Sholinganallur, Chennai'),
        ('Raghavan', 'Iyengar', 'raghavaniyengar', 'Cooling Diagnostics Tech', '9840040008', 'Ammapet, Salem'),
        ('Harish', 'Kalyan', 'harishkalyan', 'Preventive AC Specialist', '9840040009', 'Brough Road, Erode'),
        ('Mahesh', 'Waran', 'maheshwaran', 'Inverter AC Technician', '9840040010', 'Avadi, Chennai'),
    ],
    'Painting': [
        ('Vijayakumar', 'Rajan', 'vijayakumarrajan', 'Interior Wall Painter', '9840050001', 'Kodambakkam, Chennai'),
        ('Surya', 'Narayanan', 'suryanarayanan', 'Exterior Coating Expert', '9840050002', 'Ukkadam, Coimbatore'),
        ('Sundar', 'Rajan', 'sundarrajan', 'Putty & Primer Specialist', '9840050003', 'Tirupparankundram, Madurai'),
        ('Sekar', 'Babu', 'sekarbabu', 'Texture & Finish Painter', '9840050004', 'Kattur, Trichy'),
        ('Ramesh', 'Nathan', 'rameshnathan', 'Home Repainting Tech', '9840050005', 'Bagayam, Vellore'),
        ('Natarajan', 'Pillai', 'natarajanpillai', 'Waterproof Paint Expert', '9840050006', 'Nagercoil Road, Tirunelveli'),
        ('Thirumalai', 'Samy', 'thirumalaisamy', 'Wood & Grill Painter', '9840050007', 'Shevapet, Salem'),
        ('Balasubramanian', 'Velu', 'balasubramanian', 'Stencil & Accent Painter', '9840050008', 'Gobichettipalayam, Erode'),
        ('Kamaraj', 'Durai', 'kamarajdurai', 'Spray Painting Technician', '9840050009', 'Royapettah, Chennai'),
        ('Chockalingam', 'Raman', 'chockalingam', 'Residential Painter', '9840050010', 'Karaikudi, Sivaganga'),
    ],
    'Carpentry': [
        ('Gopal', 'Krishnan', 'gopalkrishnan', 'Master Carpenter', '9840060001', 'Ambattur, Chennai'),
        ('Shanmugam', 'Vel', 'shanmugamvel', 'Furniture Repair Expert', '9840060002', 'Pollachi Road, Coimbatore'),
        ('Subramani', 'Rajan', 'subramanirajan', 'Door & Lock Technician', '9840060003', 'Avaniyapuram, Madurai'),
        ('Perumal', 'Samy', 'perumalsamy', 'Wardrobe & Hinge Tech', '9840060004', 'Lalgudi, Trichy'),
        ('Balaji', 'Venkatesh', 'balajivenkatesh', 'Modular Kitchen Carpenter', '9840060005', 'Hosur Road, Krishnagiri'),
        ('Veeramani', 'Kandan', 'veeramanikandan', 'Custom Woodwork Expert', '9840060006', 'Attur, Salem'),
        ('Marimuthu', 'Selvam', 'marimuthuselvam', 'Cabinet & Shelf Tech', '9840060007', 'Tuticorin Road, Tirunelveli'),
        ('Kandasamy', 'Vel', 'kandasamyvel', 'Timber & Polish Specialist', '9840060008', 'Bhavani, Erode'),
        ('Chelladurai', 'Pandian', 'chelladurai', 'Window Frame Carpenter', '9840060009', 'Pallavaram, Chennai'),
        ('Anbazhagan', 'Rajan', 'anbazhagan', 'General Wood Repair Tech', '9840060010', 'Kumbakonam, Thanjavur'),
    ],
}


@transaction.atomic
def ensure_default_employees():
    """Create 10 sample employees for each of the 6 core domestic services if missing."""
    ensure_default_services()
    created_count = 0
    hashed_password = make_password(DEFAULT_EMPLOYEE_PASSWORD)

    for service_name, entries in EMPLOYEES_BY_SERVICE.items():
        service = Service.objects.filter(name=service_name).first()
        for first_name, last_name, username, specialization, phone, address in entries:
            user, _ = User.objects.get_or_create(
                username=username,
                defaults={
                    'first_name': first_name,
                    'last_name': last_name,
                    'email': f'{username}@fixora.com',
                    'password': hashed_password,
                },
            )

            _, emp_created = Employee.objects.get_or_create(
                user=user,
                defaults={
                    'phone': phone,
                    'specialization': specialization,
                    'service': service,
                    'address': address,
                    'is_available': True,
                },
            )
            if emp_created:
                created_count += 1

    return created_count
