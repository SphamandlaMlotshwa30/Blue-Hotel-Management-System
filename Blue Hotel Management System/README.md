# Blue Hotel Management System

A Flask hotel booking application with SQLite storage, account registration, email verification, room reservations, cancellation, and confirmation emails.

## Setup (Windows PowerShell)

```powershell
cd "c:\Users\22302831\Downloads\Blue Hotel Management System"
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000

## Email configuration

Copy `.env.example` to `.env`. Then set `MAIL_HOST`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`, and `MAIL_FROM`.

For Gmail, use an App Password rather than the normal account password. If email settings are left blank, the app prints verification and booking emails to the terminal, making local development and testing easy.

PowerShell example:

```powershell
$env:MAIL_HOST="smtp.gmail.com"
$env:MAIL_PORT="587"
$env:MAIL_USERNAME="your-email@gmail.com"
$env:MAIL_PASSWORD="your-app-password"
$env:MAIL_FROM="your-email@gmail.com"
python app.py
```

## Features

- Registration with name, email, and password
- Unique user email addresses
- 24-hour email verification links
- Password hashing with Werkzeug
- Room availability pages
- Date and guest validation
- Booking totals calculated by night count
- Booking confirmation sent to the registered email
- Personal dashboard and booking cancellation
