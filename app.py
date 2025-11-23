# ---------------------------
# app.py
# ---------------------------

from flask import Flask, render_template, redirect, request, session, flash
from flask_session import Session
from werkzeug.security import check_password_hash, generate_password_hash
import sqlite3
import os
from helpers import login_required  # your custom decorator

# ---------------------------
# FLASK APP SETUP
# ---------------------------

app = Flask(__name__)

# Session configuration
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "filesystem"
Session(app)

# ---------------------------
# DATABASE CONNECTION HELPER
# ---------------------------

def get_db():
    import os
    db_path = os.path.join(os.path.dirname(__file__), "manifest.db")
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


# ---------------------------
# AUTH ROUTES
# ---------------------------

@app.route("/login", methods=["GET", "POST"])
def login():
    session.clear()

    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        db = get_db()
        user = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()

        if user is None or not check_password_hash(user["hash"], password):
            return render_template("login.html", error="Invalid username or password")

        session["user_id"] = user["id"]
        return redirect("/")

    return render_template("login.html")



@app.route("/logout")
def logout():
    """Log user out."""
    session.clear()
    return redirect("/login")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        db = get_db()
        existing = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if existing:
            return render_template("register.html", error="Username already exists")

        # Insert new user, set first_login flag to True (1)
        db.execute(
            "INSERT INTO users (username, hash, first_login) VALUES (?, ?, 1)",
            (username, generate_password_hash(password))
        )
        db.commit()

        flash("Registration complete! Please log in.")
        return redirect("/login")

    return render_template("register.html")


# ---------------------------
# DASHBOARD
# ---------------------------

@app.route("/")
@login_required
def dashboard():
    db = get_db()
    user_id = session["user_id"]

    user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    show_popup = False

    # Trigger popup only on first-ever login
    if user["first_login"]:
        show_popup = True

        # Insert $999 welcome deposit
        db.execute("""
            INSERT INTO transactions (user_id, type, amount, label, description)
            VALUES (?, 'deposit', 999, 'Welcome Bonus', 'Thanks for aligning with us at MoMa! Brighter days are here!')
        """, (user_id,))

        # Mark first_login as done
        db.execute("UPDATE users SET first_login = 0 WHERE id = ?", (user_id,))
        db.commit()

    # Calculate balance
    balance_row = db.execute("""
        SELECT SUM(
            CASE WHEN type='deposit' THEN amount
                 WHEN type='expense' THEN -amount
            END
        ) AS balance
        FROM transactions
        WHERE user_id = ?
    """, (user_id,)).fetchone()
    balance = balance_row["balance"] if balance_row["balance"] else 0

    # Fetch recent transactions
    rows = db.execute("""
        SELECT label, type, amount, date
        FROM transactions
        WHERE user_id = ?
        ORDER BY date DESC
        LIMIT 10
    """, (user_id,)).fetchall()

    return render_template("dashboard.html", balance=balance, rows=rows, show_popup=show_popup)


# ---------------------------
# DEPOSITS
# ---------------------------

@app.route("/deposit", methods=["GET", "POST"])
@login_required
def deposit():
    """Add a deposit transaction."""
    if request.method == "POST":
        amount = float(request.form.get("amount"))
        label = request.form.get("label")
        note = request.form.get("note")

        db = get_db()
        db.execute("""
            INSERT INTO transactions (user_id, type, amount, label, description)
            VALUES (?, 'deposit', ?, ?, ?)
        """, (session["user_id"], amount, label, note))
        db.commit()

        return redirect("/")

    return render_template("deposit.html")


# ---------------------------
# EXPENSES
# ---------------------------

@app.route("/expense", methods=["GET", "POST"])
@login_required
def expense():
    """Add an expense transaction."""
    if request.method == "POST":
        amount = float(request.form.get("amount"))
        label = request.form.get("label")
        note = request.form.get("note")

        db = get_db()
        db.execute("""
            INSERT INTO transactions (user_id, type, amount, label, description)
            VALUES (?, 'expense', ?, ?, ?)
        """, (session["user_id"], amount, label, note))
        db.commit()

        return redirect("/")

    return render_template("expense.html")


# ---------------------------
# TRANSACTION HISTORY
# ---------------------------

@app.route("/history")
@login_required
def history():
    """Show all user transactions."""
    db = get_db()
    rows = db.execute("""
        SELECT *
        FROM transactions
        WHERE user_id = ?
        ORDER BY date DESC
    """, (session["user_id"],)).fetchall()

    return render_template("history.html", rows=rows)


# ---------------------------
# MAIN
# ---------------------------

if __name__ == "__main__":
    # Ensure we are running inside the correct folder
    print("Starting Flask app...")
    print("Current working directory:", os.getcwd())
    app.run(debug=True)
