from flask import Flask, render_template, request, redirect, url_for, session
										
import sqlite3
import os

app = Flask(__name__)
app.secret_key = os.environ["SECRET_KEY"]

ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")

def get_db():
    return sqlite3.connect("contest.db")

def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS players (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            points INTEGER DEFAULT 0
        )
    """)
    conn.commit()
    conn.close()

init_db()
def init_payment_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            player_id INTEGER NOT NULL,
            payment_method TEXT NOT NULL,
            transaction_reference TEXT NOT NULL,
            status TEXT DEFAULT 'PENDING',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (player_id) REFERENCES players(id)
        )
    """)
    conn.commit()
    conn.close()

init_payment_db()
@app.route("/payment", methods=["GET", "POST"])
def payment():
    if request.method == "GET":
        return render_template("payment.html")

    email = request.form.get("email", "").strip()
    method = request.form.get("payment_method", "").strip()
    reference = request.form.get("transaction_reference", "").strip()

    if not email or not method or not reference:
        return "Please fill in all fields."

    if method not in ["bank_transfer", "crypto"]:
        return "Invalid payment method."

    conn = get_db()

    player = conn.execute(
        "SELECT id FROM players WHERE email = ?",
        (email,)
    ).fetchone()

    if player is None:
        conn.close()
        return "Please register before submitting payment."

    existing = conn.execute(
        "SELECT id FROM payments WHERE transaction_reference = ?",
        (reference,)
    ).fetchone()

    if existing:
        conn.close()
        return "This transaction reference was already submitted."

    conn.execute(
        """INSERT INTO payments
        (player_id, payment_method, transaction_reference, status)
        VALUES (?, ?, ?, 'PENDING')""",
        (player[0], method, reference)
    )

    conn.commit()
    conn.close()

    return "Payment details submitted. Status: PENDING REVIEW."
@app.route("/")
def home():
    return render_template("index.html")
									
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("register.html")
    username = request.form.get("username", "").strip()
    email = request.form.get("email", "").strip()
	
    if not username or not email:
        return "Please fill in all fields."

    try:
        conn = get_db()
        conn.execute(
            "INSERT INTO players (username, email) VALUES (?, ?)",
            (username, email)
        )					
        conn.commit()
        conn.close()
        return redirect(url_for("registration_success"))
    except sqlite3.IntegrityError:
        return "This email is already registered"
@app.route("/registration-success")
def registration_success():
    conn = get_db()
									
    players = conn.execute(
        "SELECT username, points FROM players ORDER BY points DESC"
    ).fetchall()

    conn.close()

    return render_template(
        "registration_success.html",
        players=players
    )																											
@app.route("/leaderboard")
def leaderboard():
    conn = get_db()
    players = conn.execute(
        "SELECT username, points FROM players ORDER BY points DESC"
    ).fetchall()
    conn.close()
    return render_template("leaderboard.html", players=players)

@app.route("/admin", methods=["GET", "POST"])
@app.route("/admin", methods=["GET", "POST"])
def admin():
    if request.method == "POST":
        if not ADMIN_PASSWORD:
            return "Admin password is not configured.", 503

        if request.form.get("password") == ADMIN_PASSWORD:
            session["admin"] = True
            return redirect(url_for("admin"))

        return "Incorrect password."

    if not session.get("admin"):
        return """
        <h2>Administrator Login</h2>
        <form method="POST">
            <input type="password" name="password"
            placeholder="Admin password" required>
            <button type="submit">Login</button>
        </form>
        """

    conn = get_db()

    players = conn.execute(
        "SELECT id, username, points FROM players ORDER BY points DESC"
    ).fetchall()

    payments = conn.execute("""
        SELECT payments.id, players.username, players.email,
        payments.payment_method, payments.transaction_reference,
        payments.status, payments.created_at
        FROM payments
        JOIN players ON payments.player_id = players.id
        ORDER BY payments.created_at DESC
    """).fetchall()

    conn.close()

    return render_template(
        "admin.html",
        players=players,
        payments=payments
    )


@app.route("/verify-payment", methods=["POST"])
def verify_payment():
    if not session.get("admin"):
        return "Unauthorized", 403

    payment_id = request.form.get("payment_id", type=int)

    if payment_id is None:
        return "Invalid payment ID."

    conn = get_db()

    conn.execute("""
        UPDATE payments
        SET status = 'PAID'
        WHERE id = ? AND status = 'PENDING'
    """, (payment_id,))

    conn.commit()
    conn.close()

    return redirect(url_for("admin"))
@app.route("/award", methods=["POST"])
def award():
    if not session.get("admin"):
        return "Unauthorized", 403

    player_id = request.form.get("player_id", type=int)
    points = request.form.get("points", type=int)

    if player_id is None or points is None or not 1 <= points <= 200:
        return "Invalid points. Enter between 1 and 200."

    conn = get_db()
    conn.execute(
        "UPDATE players SET points = points + ? WHERE id = ?",
        (points, player_id)
    )
    conn.commit()
    conn.close()

    return redirect(url_for("admin"))

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)

