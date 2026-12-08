# AI Booking & Ordering Assistant

An AI chat assistant for service businesses (salons, spas, clinics, studios, cafés) that **books
appointments and takes orders by itself**, plus an **admin panel** where the owner sees every booking
the moment it happens and runs the business day to day.

- **Customers** chat on the website: ask questions, book, move or cancel appointments, order products,
  check order status. The AI checks real availability, prices and stock before confirming anything.
- **The owner** gets an instant alert for every new booking, change, cancellation and order: a bell
  with a sound in the admin panel, a desktop notification, and optionally an email. Customers get
  confirmation emails too.

Built with Python · FastAPI · SQLAlchemy · Gemini or OpenAI tool calling · React · TypeScript.

## What's in the admin panel

| Page | What the owner can do |
|---|---|
| **Dashboard** | Today's appointments, bookings for the next 7 days, 30-day revenue, open orders, new customers, follow-ups; 14-day charts; latest activity |
| **Alerts** (bell) | Live alerts for new / moved / cancelled bookings, new / cancelled orders and customers asking for a person. Sound + desktop notification; click to open the booking or order |
| **Bookings** | Today / upcoming / past, grouped by day; search; mark done or no-show, move, cancel; add phone or walk-in bookings |
| **Orders** | To-do list; mark ready for pickup, shipped, picked up / delivered; cancel (stock goes back automatically) |
| **Customers** | Everyone who booked or ordered, with history and spend |
| **Chats** | Read every conversation the assistant had; "Needs follow-up" list for customers who asked for a person |
| **Services & products** | Add or edit services (duration, price) and products (price, stock); hide items |
| **Settings** | Business name, address, phone, welcome message, opening hours and days, how many appointments can overlap, notice period, alert email, extra instructions for the AI |

## Run it (Windows PowerShell)

You need Python 3.11+ and Node 18+. Keep the project in a short folder path (for example
`C:\projects\ai-business-chatbot`): Windows can't install the Python packages in very long paths.

**Backend**

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Open `backend/.env` and add your AI key: `GEMINI_API_KEY=...` (free at aistudio.google.com), or set
`LLM_PROVIDER=openai` and `OPENAI_API_KEY=...`. Set `BUSINESS_TIMEZONE` (for example `Asia/Kolkata`).

```powershell
uvicorn app.main:app --reload --port 8000
```

**Frontend** (second terminal)

```powershell
cd frontend
npm install
npm run dev
```

- Website + chat: http://localhost:5173
- Admin panel: http://localhost:5173/#/admin (demo login `admin@example.com` / `admin123`, shown on the
  sign-in page while `DEMO_MODE=true`)

**Tests:** `cd backend` then `python -m pytest -q` (50 tests, no API key needed).

## Industry templates

One app, five ready-made businesses. **Settings → Industry template → Use this template** switches
the website text, chat welcome and suggestion buttons, business hours, services, products, AI rules
and (in demo mode) all sample bookings, orders and chats:

| Template | Example business | Bookings are… | Products are… |
|---|---|---|---|
| `salon` | Bloom Salon & Spa | haircuts, colour, massage, facials | hair and skin care |
| `clinic` | BrightSmile Dental Clinic | check-ups, whitening, fillings, emergencies | dental care products |
| `restaurant` | Olive & Ember | table reservations (free), tasting menu | takeaway dishes |
| `gym` | Pulse Fitness Studio | free trial class, personal training | supplements, class packs |
| `repair` | FixPoint Repairs | screen and battery repairs, free diagnostic | phone and laptop accessories |

Show a dentist the clinic, a restaurant owner the restaurant, all from the same link. Set
`STARTER_TEMPLATE` to choose the industry on first start (useful on hosts that reset the database
on restart). Outside demo mode a template can only be applied before the first booking or order,
because it replaces the catalogue. Add your own in `backend/app/templates.py`.

## Demo script for a client (5 minutes)

1. Open the **admin panel** on one side of the screen and the **website** on the other.
   Dashboard is already full of two weeks of sample activity.
2. On the website, chat: *"Can I book a massage on Thursday at 11? I'm Priya, priya@example.com,
   555 010 7788"*. The assistant checks free times and confirms with a reference.
3. Within 10 seconds the admin panel **chimes**, shows a pop-up and the bell count goes up.
   Click it: it opens that booking.
4. In the chat, ask to **move** or **cancel** it: the owner is alerted again.
5. Order a product for pickup. Open **Orders**, click *Ready for pickup*.
6. Say *"I want a refund"*: the chat is flagged under **Chats → Needs follow-up**.
7. In **Settings**, close the business on Saturdays and save. Ask the chat for Saturday: it says
   you're closed. Change a price in **Services & products**: the chat quotes the new price at once.

*Settings → Reload sample data* resets the demo between clients. Before the call, pick the
client's industry under *Settings → Industry template*.

## Email alerts (optional)

Fill in `SMTP_*` in `backend/.env` (Gmail: `smtp.gmail.com`, port 587, your address and an
[App Password](https://myaccount.google.com/apppasswords)), then enter the owner's address in
**Settings → Alerts**. Without SMTP, alerts still appear in the admin panel and emails are skipped.

## Going live for a real business

1. `DEMO_MODE=false`, and a strong `ADMIN_PASSWORD` **before the first start** (the first admin is
   created from these values). Delete `chatbot.db` if you ran the demo.
2. Enter the real services, products and settings in the admin panel.
3. Use PostgreSQL for production (`DATABASE_URL=postgresql+psycopg://...`, add `psycopg[binary]`).
4. Build the frontend (`npm run build`), serve `frontend/dist` and the API under one HTTPS domain,
   and set `ALLOWED_ORIGINS` to that domain.
5. Put the chat on the client's existing site with an iframe:
   `<iframe src="https://your-domain/?embed=1" style="width:400px;height:640px;border:0"></iframe>`

## How it works

```
backend/app/
  main.py        public API: chat, chat history, site config
  admin.py       admin API: login, dashboard, alerts, bookings, orders, customers, chats, catalogue, settings
  agent.py       conversation loop: message -> AI -> tool calls -> AI -> reply
  tools.py       14 business tools the AI can call; all business rules live here
  validation.py  checks every argument the AI sends (email, phone, dates, quantities...)
  notify.py      owner alerts + emails
  business.py    business settings edited in the admin panel
  auth.py        admin passwords (PBKDF2) and sessions
  templates.py   industry templates (salon, clinic, restaurant, gym, repair)
  seed.py        starting catalogue, template switching + demo data
frontend/src/
  ChatWidget.tsx website chat;  admin/  the admin panel
```

**Reliability and safety.** The AI never confirms anything itself. Every booking or order goes
through code that checks opening hours, notice period, capacity, stock and the customer's details,
and the AI is told exactly what to fix when something is wrong. Customers can only see or change their
own bookings and orders. Failed multi-item orders roll back. The admin panel needs a login, and
sign-in attempts are rate-limited.

## Portfolio blurb

> **AI Booking & Ordering Assistant.** A website chatbot that books appointments and takes orders on
> its own using LLM tool calling (Gemini/OpenAI), with a real-time admin panel for the business owner:
> live alerts, bookings calendar, order workflow, customer list, chat history, catalogue and
> business-rule settings. FastAPI + SQLAlchemy backend with validated tools and 39 automated tests;
> React + TypeScript frontend.
