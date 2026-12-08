"""Ready-made industry templates: business details, website text, catalogue and demo chats.

Applying one (admin panel → Settings → Industry template) switches the whole app to that kind of
business. In demo mode it also reloads matching sample bookings, orders and chats.

Products with stock >= 999 are digital (gift cards, class packs) and are left out of sample orders.
The three demo chats belong to the first three demo customers; the third one is a follow-up request.
"""

DEFAULT_TEMPLATE = "salon"

TEMPLATES: dict[str, dict] = {
    # ------------------------------------------------------------------ salon & spa
    "salon": {
        "label": "Salon & Spa",
        "summary": "Haircuts, treatments and beauty products",
        "settings": {
            "business_name": "Bloom Salon & Spa",
            "tagline": "Salon · Spa · Shop",
            "address": "12 Harbour Street, Springfield",
            "phone": "+1 555 010 2000",
            "welcome_message": "Hi! I'm the virtual assistant. I can book or change appointments, place product orders and answer questions. What can I do for you today?",
            "opening_hour": 9,
            "closing_hour": 18,
            "closed_weekdays": [6],
            "concurrent_capacity": 2,
            "min_lead_minutes": 60,
            "max_days_ahead": 90,
            "extra_instructions": "",
        },
        "site": {
            "logo": "✿",
            "hero_title": "Feel good, the easy way.",
            "hero_text": "Book an appointment, order your favourite products or ask us anything. Our assistant is here around the clock, and it can actually get things done.",
            "highlights": [
                ["Book & reschedule", "appointments in seconds"],
                ["Order products", "for pickup or delivery"],
                ["Track orders", "and manage bookings"],
                ["Talk to a person", "whenever you need one"],
            ],
            "suggestions": ["Book a haircut tomorrow", "What services do you offer?", "Order shampoo for pickup", "Where is my order?"],
        },
        "services": [
            ("Haircut & Style", "Wash, precision cut and blow-dry.", 45, 4500),
            ("Hair Colour", "Full colour with gloss treatment.", 120, 11000),
            ("Swedish Massage", "Relaxing full-body massage.", 60, 7500),
            ("Classic Facial", "Cleanse, exfoliate, mask and moisturise.", 50, 6500),
            ("Manicure", "Shape, cuticle care and polish.", 30, 3000),
        ],
        "products": [
            ("SHAMP-01", "Argan Repair Shampoo", "Sulfate-free shampoo, 300 ml.", 1800, 40),
            ("COND-01", "Argan Repair Conditioner", "Deep conditioner, 300 ml.", 1900, 35),
            ("OIL-01", "Lavender Massage Oil", "Organic massage oil, 100 ml.", 2400, 20),
            ("MASK-01", "Hydrating Clay Mask", "Weekly face mask, 75 ml.", 2200, 15),
            ("GIFT-50", "Gift Card $50", "Digital gift card, emailed instantly.", 5000, 999),
        ],
        "chats": [
            (
                "Emma Johnson",
                [
                    ("user", "Hi, can I book a haircut on Friday afternoon?"),
                    ("assistant", "Of course! On Friday I have **14:00**, **15:30** and **16:00** free for a Haircut & Style ($45, 45 min). Which works best?"),
                    ("user", "15:30 please. Emma Johnson, emma.johnson@example.com, 555 010 1001"),
                    ("assistant", "You're booked for **Haircut & Style** on Friday at 15:30. A confirmation email is on its way. See you then!"),
                ],
                None,
            ),
            (
                "Liam Patel",
                [
                    ("user", "Do you sell the argan shampoo? I'd like 2 for pickup"),
                    ("assistant", "Yes, the **Argan Repair Shampoo** is $18.00 and in stock. 2 bottles for pickup comes to **$36.00**. Shall I place the order?"),
                    ("user", "Yes"),
                    ("assistant", "Done! Your order is placed for pickup. We'll email you when it's ready."),
                ],
                None,
            ),
            (
                "Sofia Garcia",
                [
                    ("user", "I had a colour done last week and I'm not happy with it. I want a refund."),
                    ("assistant", "I'm really sorry to hear that, Sofia. I've passed this to our team and someone will contact you within one business day to make it right."),
                ],
                "Unhappy with last week's hair colour, asking for a refund.",
            ),
        ],
    },
    # ------------------------------------------------------------------ dental clinic
    "clinic": {
        "label": "Dental Clinic",
        "summary": "Check-ups, treatments and dental care products",
        "settings": {
            "business_name": "BrightSmile Dental Clinic",
            "tagline": "Family & cosmetic dentistry",
            "address": "48 Elm Road, Springfield",
            "phone": "+1 555 010 3000",
            "welcome_message": "Hi! I'm BrightSmile's virtual assistant. I can book or move your appointment, order dental care products and answer questions about our treatments. How can I help?",
            "opening_hour": 9,
            "closing_hour": 19,
            "closed_weekdays": [6],
            "concurrent_capacity": 2,
            "min_lead_minutes": 120,
            "max_days_ahead": 60,
            "extra_instructions": (
                "You are not a dentist: never diagnose or give medical advice. If a patient mentions severe pain, swelling, "
                "bleeding or a knocked-out tooth, tell them to call the clinic now and use request_human_handoff. "
                "Suggest a Check-up & Clean to new patients."
            ),
        },
        "site": {
            "logo": "✚",
            "hero_title": "Healthy smiles, booked in seconds.",
            "hero_text": "Book a check-up, move an appointment or order dental care products at any hour. Our assistant answers instantly and books real slots in our diary.",
            "highlights": [
                ["Book check-ups", "and treatments in seconds"],
                ["Reschedule", "without calling the front desk"],
                ["Order dental care", "for pickup or delivery"],
                ["Reach our team", "for urgent or medical questions"],
            ],
            "suggestions": ["Book a check-up next week", "How much is teeth whitening?", "I have a toothache", "Move my appointment"],
        },
        "services": [
            ("Check-up & Clean", "Exam, scale and polish, with X-rays if needed.", 45, 7500),
            ("Teeth Whitening", "In-chair whitening, up to 8 shades brighter.", 60, 25000),
            ("Tooth-coloured Filling", "Composite filling matched to your tooth.", 45, 12000),
            ("Emergency Appointment", "Same-day visit for pain or a broken tooth.", 30, 9000),
            ("Kids' Check-up", "Gentle check-up for children under 12.", 30, 4500),
        ],
        "products": [
            ("BRUSH-01", "Sonic Electric Toothbrush", "Rechargeable, 3 cleaning modes.", 6900, 25),
            ("PASTE-01", "Sensitive Whitening Toothpaste", "Enamel-safe whitening, 100 ml.", 900, 60),
            ("FLOSS-01", "Cordless Water Flosser", "4 pressure settings, travel case.", 5900, 12),
            ("GUARD-01", "Night Guard Cleaning Kit", "Case and cleaning tablets.", 1500, 30),
            ("GIFT-WHT", "Whitening Gift Voucher", "Digital voucher for one whitening session.", 25000, 999),
        ],
        "chats": [
            (
                "Emma Johnson",
                [
                    ("user", "Can I get a check-up and clean next Tuesday morning?"),
                    ("assistant", "Sure! Next Tuesday I have **09:00**, **10:30** and **11:15** free for a Check-up & Clean ($75, 45 min). Which suits you?"),
                    ("user", "10:30 please. Emma Johnson, emma.johnson@example.com, 555 010 1001"),
                    ("assistant", "All set: **Check-up & Clean** next Tuesday at 10:30. A confirmation email is on its way."),
                ],
                None,
            ),
            (
                "Liam Patel",
                [
                    ("user", "Do you sell the water flosser? I'd like one for pickup"),
                    ("assistant", "Yes, the **Cordless Water Flosser** is $59.00 and in stock. 1 for pickup comes to **$59.00**. Shall I place the order?"),
                    ("user", "Yes please"),
                    ("assistant", "Done! Your order is placed for pickup. We'll email you when it's ready."),
                ],
                None,
            ),
            (
                "Sofia Garcia",
                [
                    ("user", "My crown came off last night and it hurts when I chew."),
                    ("assistant", "I'm sorry, Sofia, that sounds painful. I've alerted our team and they'll call you shortly to fit you in as soon as possible."),
                ],
                "Crown came off, pain when chewing, needs an urgent slot.",
            ),
        ],
    },
    # ------------------------------------------------------------------ restaurant
    "restaurant": {
        "label": "Restaurant",
        "summary": "Table reservations and takeaway orders",
        "settings": {
            "business_name": "Olive & Ember",
            "tagline": "Wood-fired kitchen · Takeaway",
            "address": "7 Market Square, Springfield",
            "phone": "+1 555 010 4000",
            "welcome_message": "Hi! I'm Olive & Ember's assistant. I can reserve a table, take a takeaway order or answer questions about the menu. What would you like?",
            "opening_hour": 12,
            "closing_hour": 23,
            "closed_weekdays": [0],
            "concurrent_capacity": 8,
            "min_lead_minutes": 30,
            "max_days_ahead": 30,
            "extra_instructions": (
                "Bookings are table reservations: pick the table that fits the party size (5 to 8 people: 'Table for 6-8'; "
                "9 to 14: 'Private Dining Room'). Groups over 14 or custom set menus: use request_human_handoff. "
                "Takeaway dishes are products. Never promise that food is allergen-free; for allergies, use request_human_handoff."
            ),
        },
        "site": {
            "logo": "♨",
            "hero_title": "Wood-fired food, without the wait.",
            "hero_text": "Reserve a table, order takeaway or ask about the menu. Our assistant confirms real tables and orders instantly, day or night.",
            "highlights": [
                ["Reserve a table", "for 2 to 14 guests"],
                ["Order takeaway", "for pickup or delivery"],
                ["Change a booking", "in a couple of messages"],
                ["Ask about the menu", "dietary needs and events"],
            ],
            "suggestions": ["Table for 2 tonight at 8", "Order 2 Margherita pizzas", "Do you have vegan options?", "Book the private dining room"],
        },
        "services": [
            ("Table for 2", "Standard table for up to 2 guests, 90 minutes.", 90, 0),
            ("Table for 4", "Table for 3-4 guests, 90 minutes.", 90, 0),
            ("Table for 6-8", "Large table for groups of 5-8, 2 hours.", 120, 0),
            ("Chef's Tasting Menu", "Seven courses at the chef's counter, price per guest.", 150, 6500),
            ("Private Dining Room", "Private room for 9-14 guests, room hire.", 180, 15000),
        ],
        "products": [
            ("PIZZA-01", "Margherita Pizza", "San Marzano tomato, fior di latte, basil.", 1400, 50),
            ("PIZZA-02", "Spicy Salami Pizza", "Salami, chilli honey, mozzarella.", 1600, 50),
            ("PASTA-01", "Truffle Mushroom Pasta", "Fresh tagliatelle, wild mushrooms, truffle.", 1800, 40),
            ("SALAD-01", "Burrata Salad", "Burrata, heirloom tomatoes, basil oil. Vegetarian.", 1200, 30),
            ("DESSERT-01", "Tiramisu", "Classic mascarpone and espresso.", 800, 25),
            ("GIFT-50", "Gift Card $50", "Digital gift card, emailed instantly.", 5000, 999),
        ],
        "chats": [
            (
                "Emma Johnson",
                [
                    ("user", "Can I book a table for 4 on Saturday at 7:30pm?"),
                    ("assistant", "Yes! A **Table for 4** on Saturday at **19:30** is free (90 min, no charge). Shall I book it?"),
                    ("user", "Yes. Emma Johnson, emma.johnson@example.com, 555 010 1001"),
                    ("assistant", "Booked: **Table for 4**, Saturday at 19:30. See you then!"),
                ],
                None,
            ),
            (
                "Liam Patel",
                [
                    ("user", "2 margherita pizzas and a tiramisu for pickup please"),
                    ("assistant", "**2 × Margherita Pizza** ($28.00) and **1 × Tiramisu** ($8.00) for pickup comes to **$36.00**. Shall I place the order?"),
                    ("user", "Yes"),
                    ("assistant", "Done! We'll email you when it's ready to collect."),
                ],
                None,
            ),
            (
                "Sofia Garcia",
                [
                    ("user", "I'm planning a birthday dinner for 20 people with a set menu. Can you help?"),
                    ("assistant", "That sounds lovely! Groups of 20 need a custom set menu, so I've passed your request to our events team. They'll contact you within one business day."),
                ],
                "Birthday dinner for 20 guests, wants a custom set menu.",
            ),
        ],
    },
    # ------------------------------------------------------------------ gym / fitness studio
    "gym": {
        "label": "Gym & Fitness",
        "summary": "Personal training, classes and supplements",
        "settings": {
            "business_name": "Pulse Fitness Studio",
            "tagline": "Personal training · Classes · Recovery",
            "address": "220 River Road, Springfield",
            "phone": "+1 555 010 5000",
            "welcome_message": "Hey! I'm Pulse's assistant. I can book a coach or a free trial class, order supplements and answer questions about the studio. What are you after?",
            "opening_hour": 6,
            "closing_hour": 22,
            "closed_weekdays": [],
            "concurrent_capacity": 4,
            "min_lead_minutes": 60,
            "max_days_ahead": 30,
            "extra_instructions": (
                "New visitors should start with a Free Trial Class or a Fitness Assessment. You are not a doctor: for injuries "
                "or health conditions, suggest checking with a doctor first and offer a Fitness Assessment. "
                "Membership changes, freezes and cancellations: use request_human_handoff."
            ),
        },
        "site": {
            "logo": "⚡",
            "hero_title": "Train smarter. Book in seconds.",
            "hero_text": "Book a session with a coach, grab a free trial class or order supplements. Our assistant knows the timetable and confirms your spot instantly.",
            "highlights": [
                ["Book a coach", "or a free trial class"],
                ["Reschedule sessions", "around your week"],
                ["Order supplements", "for pickup at the desk"],
                ["Ask anything", "about classes and memberships"],
            ],
            "suggestions": ["Book a free trial class", "Personal training tomorrow at 7am", "Order whey protein", "What memberships do you offer?"],
        },
        "services": [
            ("Free Trial Class", "Try any group class, first visit only.", 60, 0),
            ("Personal Training", "One-to-one session with a certified coach.", 60, 6000),
            ("Fitness Assessment", "Body composition, mobility check and goal plan.", 45, 3500),
            ("Sports Massage", "Deep-tissue recovery massage.", 45, 5500),
            ("Nutrition Consultation", "A meal plan built around your goals.", 30, 4000),
        ],
        "products": [
            ("PROT-01", "Whey Protein 1 kg", "Chocolate, 33 servings.", 3900, 30),
            ("BAR-01", "Protein Bars (box of 12)", "20 g protein each, mixed flavours.", 2400, 40),
            ("BTL-01", "Pulse Shaker Bottle", "700 ml, leak-proof.", 1200, 60),
            ("BAND-01", "Resistance Band Set", "5 bands, light to extra heavy.", 2500, 20),
            ("PACK-10", "10-Class Pack", "10 group classes, valid for 3 months.", 15000, 999),
        ],
        "chats": [
            (
                "Emma Johnson",
                [
                    ("user", "I'd like to try a class, do you have anything Thursday evening?"),
                    ("assistant", "Yes! Your first class is free. On Thursday I have **18:00** and **19:00** open for a **Free Trial Class**. Which one?"),
                    ("user", "18:00. Emma Johnson, emma.johnson@example.com, 555 010 1001"),
                    ("assistant", "You're in: **Free Trial Class**, Thursday at 18:00. Bring water and trainers!"),
                ],
                None,
            ),
            (
                "Liam Patel",
                [
                    ("user", "Can I get the whey protein and a shaker for pickup?"),
                    ("assistant", "**Whey Protein 1 kg** ($39.00) and a **Pulse Shaker Bottle** ($12.00) for pickup comes to **$51.00**. Shall I place the order?"),
                    ("user", "Yes"),
                    ("assistant", "Done! It'll be waiting for you at the front desk."),
                ],
                None,
            ),
            (
                "Sofia Garcia",
                [
                    ("user", "I want to freeze my membership for 2 months while I recover from surgery."),
                    ("assistant", "Of course, Sofia, I hope the recovery goes well. Membership changes are handled by our team, so I've passed this on and they'll be in touch within one business day."),
                ],
                "Wants to freeze membership for 2 months after surgery.",
            ),
        ],
    },
    # ------------------------------------------------------------------ phone & laptop repair
    "repair": {
        "label": "Phone & Laptop Repair",
        "summary": "Repair bookings and accessories shop",
        "settings": {
            "business_name": "FixPoint Repairs",
            "tagline": "Phone & laptop repair · Accessories",
            "address": "15 Station Street, Springfield",
            "phone": "+1 555 010 6000",
            "welcome_message": "Hi! I'm FixPoint's assistant. I can book a repair, give you a price, order accessories and track your order. What's wrong with your device?",
            "opening_hour": 10,
            "closing_hour": 19,
            "closed_weekdays": [6],
            "concurrent_capacity": 3,
            "min_lead_minutes": 30,
            "max_days_ahead": 30,
            "extra_instructions": (
                "Always ask which device it is (make and model). Prices are for common models; the final price is confirmed "
                "after a Free Diagnostic. Data recovery and warranty claims: use request_human_handoff."
            ),
        },
        "site": {
            "logo": "⚙",
            "hero_title": "Broken screen? Fixed today.",
            "hero_text": "Book a repair slot, get a price or order accessories. Our assistant checks the workshop diary and confirms your slot instantly.",
            "highlights": [
                ["Book a repair", "most are fixed the same day"],
                ["Free diagnostic", "with a quote before any work"],
                ["Order accessories", "for pickup or delivery"],
                ["Track your order", "and manage bookings"],
            ],
            "suggestions": ["My phone screen is cracked", "Book a battery replacement", "Order a USB-C charger", "Where is my order?"],
        },
        "services": [
            ("Screen Replacement", "Phone screen replacement with a 6-month warranty.", 60, 8900),
            ("Battery Replacement", "New battery for phones and tablets.", 45, 5900),
            ("Free Diagnostic", "We find the fault and quote before any work.", 30, 0),
            ("Laptop Tune-up", "Deep clean, new thermal paste and software clean-up.", 90, 6900),
            ("Water Damage Treatment", "Ultrasonic cleaning and board check.", 120, 9900),
        ],
        "products": [
            ("CASE-01", "Shockproof Phone Case", "Slim case with raised edges.", 1900, 50),
            ("GLASS-01", "Tempered Glass Screen Protector", "9H hardness, fitted free in store.", 1200, 80),
            ("CHRG-01", "65W USB-C Fast Charger", "Charges phones and laptops.", 3500, 25),
            ("CABLE-01", "Braided USB-C Cable 2 m", "Fast charging and data.", 1500, 60),
            ("PBANK-01", "10,000 mAh Power Bank", "USB-C in and out, 20 W.", 3900, 20),
        ],
        "chats": [
            (
                "Emma Johnson",
                [
                    ("user", "My phone screen is cracked, can you fix it today?"),
                    ("assistant", "Yes! **Screen Replacement** ($89, about 60 min) is free today at **14:00** or **16:30**. Which phone is it?"),
                    ("user", "iPhone 13, 16:30 please. Emma Johnson, emma.johnson@example.com, 555 010 1001"),
                    ("assistant", "Booked: **Screen Replacement** today at 16:30 for your iPhone 13. See you soon!"),
                ],
                None,
            ),
            (
                "Liam Patel",
                [
                    ("user", "Do you have a 65W USB-C charger? I need 1 delivered"),
                    ("assistant", "Yes, the **65W USB-C Fast Charger** is $35.00 and in stock. What's the delivery address?"),
                    ("user", "22 Maple Avenue, Springfield. Go ahead"),
                    ("assistant", "Done! 1 × 65W USB-C Fast Charger for delivery, **$35.00**. We'll email you when it ships."),
                ],
                None,
            ),
            (
                "Sofia Garcia",
                [
                    ("user", "You replaced my battery last month and it's already dying. I want it fixed under warranty."),
                    ("assistant", "I'm sorry about that, Sofia. Warranty claims are handled by our technicians, so I've passed this to the team and they'll contact you within one business day."),
                ],
                "Battery replaced last month is already failing: warranty claim.",
            ),
        ],
    },
}


def get_template(template_id: str | None) -> dict | None:
    return TEMPLATES.get(template_id or "")


def template_business(template_id: str) -> dict:
    """The business settings (including website text) a template sets."""
    t = TEMPLATES[template_id]
    return {**t["settings"], **t["site"], "industry": template_id}
