import os
import smtplib
from datetime import datetime, timedelta
from email.message import EmailMessage

from flask import Flask, flash, redirect, render_template, request, session, url_for
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv("SECRET_KEY", "development-only-change-me"),
    DATABASE=os.getenv("DATABASE", os.path.join(BASE_DIR, "hotel.db")),
    MAIL_HOST=os.getenv("MAIL_HOST", ""),
    MAIL_PORT=int(os.getenv("MAIL_PORT", "587")),
    MAIL_USERNAME=os.getenv("MAIL_USERNAME", ""),
    MAIL_PASSWORD=os.getenv("MAIL_PASSWORD", ""),
    MAIL_FROM=os.getenv("MAIL_FROM", os.getenv("MAIL_USERNAME", "no-reply@bluehotel.local")),
    MAIL_USE_TLS=os.getenv("MAIL_USE_TLS", "true").lower() in {"1", "true", "yes"},
)


def get_db():
    import sqlite3
    db = sqlite3.connect(app.config["DATABASE"])
    db.row_factory = sqlite3.Row
    return db


def init_db():
    db = get_db()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            is_verified INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS rooms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            room_type TEXT NOT NULL,
            description TEXT NOT NULL,
            price_per_night REAL NOT NULL,
            capacity INTEGER NOT NULL,
            image TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            room_id INTEGER NOT NULL,
            check_in TEXT NOT NULL,
            check_out TEXT NOT NULL,
            guests INTEGER NOT NULL,
            total REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'Confirmed',
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (room_id) REFERENCES rooms(id)
        );
    """)

    # Keep the schema safe for an existing empty or partially initialized database.
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users(email)")

    if db.execute("SELECT COUNT(*) FROM rooms").fetchone()[0] == 0:
        db.executemany("INSERT INTO rooms (name, room_type, description, price_per_night, capacity, image) VALUES (?, ?, ?, ?, ?, ?)", [
            ("Azure King", "Deluxe Room", "A bright king-room with a private balcony and ocean-inspired decor.", 185, 2, "azure"),
            ("Cobalt Suite", "Executive Suite", "Separate lounge and bedroom, ideal for a luxurious extended stay.", 260, 3, "cobalt"),
            ("Blue Horizon", "Ocean View", "Panoramic windows, premium linens, and uninterrupted coastal views.", 220, 2, "horizon"),
            ("Family Tide", "Family Room", "A spacious two-queen room for comfortable family getaways.", 240, 4, "family"),
        ])
    db.commit()
    db.close()


init_db()


def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    db.close()
    return user


def login_required(view):
    from functools import wraps

    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def token_serializer():
    return URLSafeTimedSerializer(app.config["SECRET_KEY"])


def send_email(to_email, subject, text, html=None):
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = app.config["MAIL_FROM"]
    msg["To"] = to_email
    msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype="html")

    if not app.config["MAIL_HOST"]:
        print("\n--- EMAIL PREVIEW ---")
        print(msg.as_string())
        print("--- END EMAIL PREVIEW ---\n")
        return True

    try:
        with smtplib.SMTP(app.config["MAIL_HOST"], app.config["MAIL_PORT"]) as smtp:
            if app.config["MAIL_USE_TLS"]:
                smtp.starttls()
            if app.config["MAIL_USERNAME"]:
                smtp.login(app.config["MAIL_USERNAME"], app.config["MAIL_PASSWORD"])
            smtp.send_message(msg)
        return True
    except Exception as exc:
        app.logger.error("Email delivery failed: %s", exc)
        return False


def send_verification_email(user):
    token = token_serializer().dumps({"email": user["email"]}, salt="email-verify")
    link = url_for("verify_email", token=token, _external=True)
    html = render_template("emails/verify.html", name=user["name"], link=link)
    return send_email(user["email"], "Verify your Blue Hotel account", f"Welcome {user['name']}! Verify your account: {link}", html)


@app.context_processor
def inject_user():
    return {"user": current_user()}


@app.route("/")
def home():
    db = get_db()
    rooms = db.execute("SELECT * FROM rooms LIMIT 4").fetchall()
    db.close()
    return render_template("home.html", rooms=rooms)


@app.route("/rooms")
def rooms():
    db = get_db()
    rooms = db.execute("SELECT * FROM rooms").fetchall()
    db.close()
    return render_template("rooms.html", rooms=rooms)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 8:
            flash("Complete all fields; password must be at least 8 characters.", "error")
            return render_template("register.html")

        db = get_db()
        if db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone():
            db.close()
            flash("An account with this email already exists.", "error")
            return render_template("register.html")

        db.execute("INSERT INTO users (name, email, password_hash, is_verified, created_at) VALUES (?, ?, ?, 0, ?)",
                   (name, email, generate_password_hash(password), datetime.utcnow().isoformat()))
        db.commit()
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        db.close()

        sent = send_verification_email(user)
        if sent:
            flash("Account created! Check your email to verify your address.", "success")
        else:
            flash("Account created, but the verification email could not be sent.", "warning")
        return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/verify/<token>")
def verify_email(token):
    try:
        data = token_serializer().loads(token, salt="email-verify", max_age=86400)
        email = data["email"]
    except SignatureExpired:
        flash("This verification link has expired. Please sign in and request a new one.", "error")
        return redirect(url_for("login"))
    except BadSignature:
        flash("This verification link is invalid.", "error")
        return redirect(url_for("login"))

    db = get_db()
    db.execute("UPDATE users SET is_verified = 1 WHERE email = ?", (email,))
    db.commit()
    db.close()
    flash("Email verified successfully. You can now make bookings.", "success")
    return redirect(url_for("login"))


@app.route("/resend-verification", methods=["POST"])
def resend_verification():
    email = request.form.get("email", "").strip().lower()
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    db.close()
    if user and not user["is_verified"]:
        send_verification_email(user)
    flash("If an unverified account exists for that email, a verification link has been sent.", "success")
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        db.close()
        if not user or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.", "error")
            return render_template("login.html")
        if not user["is_verified"]:
            flash("Please verify your email before signing in.", "warning")
            return render_template("login.html", unverified_email=email)

        session.clear()
        session["user_id"] = user["id"]
        flash("Welcome back, " + user["name"] + "!", "success")
        next_url = request.args.get("next")
        return redirect(next_url or url_for("dashboard"))
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("home"))


@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    bookings = db.execute("""
        SELECT b.*, r.name, r.room_type, r.image
        FROM bookings b JOIN rooms r ON r.id = b.room_id
        WHERE b.user_id = ? ORDER BY b.created_at DESC
    """, (session["user_id"],)).fetchall()
    db.close()
    return render_template("dashboard.html", bookings=bookings)


@app.route("/book/<int:room_id>", methods=["GET", "POST"])
@login_required
def book(room_id):
    db = get_db()
    room = db.execute("SELECT * FROM rooms WHERE id = ?", (room_id,)).fetchone()
    if not room:
        db.close()
        flash("Room not found.", "error")
        return redirect(url_for("rooms"))

    user = db.execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()
    if not user["is_verified"]:
        db.close()
        flash("Verify your email before making a booking.", "warning")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        check_in = request.form.get("check_in", "")
        check_out = request.form.get("check_out", "")
        guests = int(request.form.get("guests", "1") or 1)
        try:
            start = datetime.strptime(check_in, "%Y-%m-%d")
            end = datetime.strptime(check_out, "%Y-%m-%d")
        except ValueError:
            db.close()
            flash("Choose valid check-in and check-out dates.", "error")
            return redirect(request.url)

        nights = (end - start).days
        if start.date() < datetime.utcnow().date() or nights < 1:
            db.close()
            flash("Check-in must be today or later, and check-out must follow it.", "error")
            return redirect(request.url)
        if guests < 1 or guests > room["capacity"]:
            db.close()
            flash(f"This room accommodates up to {room['capacity']} guests.", "error")
            return redirect(request.url)

        total = nights * room["price_per_night"]
        cursor = db.execute("""
            INSERT INTO bookings (user_id, room_id, check_in, check_out, guests, total, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'Confirmed', ?)
        """, (user["id"], room_id, check_in, check_out, guests, total, datetime.utcnow().isoformat()))
        db.commit()
        booking_id = cursor.lastrowid

        html = render_template("emails/booking.html", user=user, room=room, booking_id=booking_id,
                               check_in=check_in, check_out=check_out, guests=guests,
                               nights=nights, total=total)
        text = (f"Booking confirmed!\nReference: BH-{booking_id:06d}\nRoom: {room['name']}\n"
                f"Check-in: {check_in}\nCheck-out: {check_out}\nGuests: {guests}\n"
                f"Total: ${total:.2f}")
        sent = send_email(user["email"], f"Booking Confirmed — BH-{booking_id:06d}", text, html)
        db.close()

        if sent:
            flash("Booking confirmed! Your booking details were emailed to you.", "success")
        else:
            flash("Booking confirmed, but the confirmation email could not be sent.", "warning")
        return redirect(url_for("dashboard"))

    db.close()
    today = datetime.utcnow().date().isoformat()
    return render_template("book.html", room=room, today=today)


@app.route("/cancel/<int:booking_id>", methods=["POST"])
@login_required
def cancel_booking(booking_id):
    db = get_db()
    booking = db.execute("SELECT * FROM bookings WHERE id = ? AND user_id = ?", (booking_id, session["user_id"])).fetchone()
    if booking:
        db.execute("UPDATE bookings SET status = 'Cancelled' WHERE id = ?", (booking_id,))
        db.commit()
        flash("Booking cancelled.", "success")
    db.close()
    return redirect(url_for("dashboard"))


@app.errorhandler(404)
def page_not_found(error):
    return render_template("404.html"), 404


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=os.getenv("FLASK_DEBUG", "1") == "1")
