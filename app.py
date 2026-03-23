from flask import Flask, render_template, request, redirect, session, send_file
import sqlite3
from model import predict_risk
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
import io

app = Flask(__name__)
app.secret_key = "smartfarmsecret"


# ----------------------------
# DATABASE CONNECTION
# ----------------------------
def connect_db():
    return sqlite3.connect('database.db')


# ----------------------------
# CREATE TABLES
# ----------------------------
def create_tables():
    conn = connect_db()

    # users table
    conn.execute("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT,
        password TEXT
    )
    """)

    # farm data table
    conn.execute("""
CREATE TABLE IF NOT EXISTS farm_data(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    feed REAL,
    weight REAL,
    eggs INTEGER,
    mortality INTEGER,
    fcr REAL,
    risk TEXT,
    email TEXT
)
""")
    

    conn.commit()
    conn.close()


create_tables()


# ----------------------------
# LOGOUT
# ----------------------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


# ----------------------------
# LOGIN PAGE
# ----------------------------
@app.route("/farmer_login", methods=["GET", "POST"])
def home():
    if request.method == "POST":

        email = request.form["email"]
        password = request.form["password"]

        conn = connect_db()

        user = conn.execute(
            "SELECT * FROM users WHERE email=? AND password=?",
            (email, password)
        ).fetchone()

        conn.close()

        if user:
            session["user"] = email
            return redirect("/dashboard")
        else:
            return "Invalid Login"

    return render_template("login.html")


# ----------------------------
# REGISTER PAGE
# ----------------------------
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]

        conn = connect_db()

        conn.execute(
            "INSERT INTO users (name,email,password) VALUES (?,?,?)",
            (name, email, password)
        )

        conn.commit()
        conn.close()

        return redirect("/")

    return render_template("register.html")


# ----------------------------
# DASHBOARD
# ----------------------------
def generate_ai_suggestion(risk):
    risk = risk.lower()

    if "high" in risk:
        return "⚠️ High Risk: Immediately check temperature, provide clean water, isolate sick birds, and consult a vet."
    elif "medium" in risk:
        return "⚠️ Medium Risk: Monitor birds closely, maintain hygiene, and ensure proper feeding."
    else:
        return "✅ Low Risk: Farm conditions are good. Continue current management practices."
@app.route("/dashboard")
def dashboard():

    if "user" not in session:
        return redirect("/")

    email = session["user"]

    conn = connect_db()

    data = conn.execute(
        "SELECT * FROM farm_data WHERE email=?",
        (email,)
    ).fetchall()

    total_eggs = conn.execute(
        "SELECT SUM(eggs) FROM farm_data WHERE email=?",
        (email,)
    ).fetchone()[0]

    total_mortality = conn.execute(
        "SELECT SUM(mortality) FROM farm_data WHERE email=?",
        (email,)
    ).fetchone()[0]

    high_risk_count = conn.execute(
        "SELECT COUNT(*) FROM farm_data WHERE email=? AND risk LIKE '%High%'",
        (email,)
    ).fetchone()[0]

    conn.close()

    # Handle None values
    total_eggs = total_eggs or 0
    total_mortality = total_mortality or 0

    # 🔥 AI LOGIC
    if len(data) > 0:
        latest_risk = str(data[-1][6])

        if "High" in latest_risk:
            ai_suggestion = "⚠️ High Risk: Check temperature, isolate sick birds, and call a vet immediately."
        elif "Medium" in latest_risk:
            ai_suggestion = "⚠️ Medium Risk: Monitor birds closely and maintain hygiene."
        else:
            ai_suggestion = "✅ Low Risk: Farm conditions are normal. Maintain current practices."

    else:
        latest_risk = "No Data"
        ai_suggestion = "No data available. Please add farm data to get AI suggestions."

    return render_template(
        "dashboard.html",
        data=data,
        total_eggs=total_eggs,
        total_mortality=total_mortality,
        high_risk_count=high_risk_count,
        latest_risk=latest_risk,
        ai_suggestion=ai_suggestion
    )

    
# ----------------------------
# DATA ENTRY
# ----------------------------
@app.route("/data", methods=["GET","POST"])
def data():

    if "user" not in session:
        return redirect("/")

    if request.method == "POST":

        feed = float(request.form["feed"])
        weight = float(request.form["weight"])
        eggs = int(request.form["eggs"])
        mortality = int(request.form["mortality"])

        fcr = feed / weight
        risk = predict_risk(feed, weight, eggs)

        email = session["user"]

        conn = connect_db()

        conn.execute("""
        INSERT INTO farm_data
        (feed,weight,eggs,mortality,fcr,risk,email)
        VALUES (?,?,?,?,?,?,?)
        """,(feed,weight,eggs,mortality,fcr,risk,email))

        conn.commit()
        conn.close()

        return redirect("/dashboard")

    return render_template("data_entry.html")

# ----------------------------
# PDF REPORT
# ----------------------------
@app.route("/report")
def report():

    if "user" not in session:
        return redirect("/")

    conn = connect_db()

    data = conn.execute("SELECT * FROM farm_data").fetchall()

    conn.close()

    buffer = io.BytesIO()

    pdf = canvas.Canvas(buffer, pagesize=letter)

    pdf.setFont("Helvetica", 14)
    pdf.drawString(200, 750, "Poultry Farm Data Report")

    y = 700

    pdf.setFont("Helvetica", 10)

    pdf.drawString(50, y, "Feed")
    pdf.drawString(120, y, "Weight")
    pdf.drawString(190, y, "Eggs")
    pdf.drawString(250, y, "Mortality")
    pdf.drawString(330, y, "FCR")
    pdf.drawString(380, y, "Risk")

    y -= 20

    for row in data:

        pdf.drawString(50, y, str(row[1]))
        pdf.drawString(120, y, str(row[2]))
        pdf.drawString(190, y, str(row[3]))
        pdf.drawString(250, y, str(row[4]))
        pdf.drawString(330, y, str(row[5]))
        pdf.drawString(380, y, str(row[6]))

        y -= 20

        if y < 50:
            pdf.showPage()
            y = 750

    pdf.save()

    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name="farm_report.pdf",
        mimetype="application/pdf"
    )
@app.route("/about")
def about():
    return render_template("about.html")
@app.route("/admin_dashboard")
def admin_dashboard():

    if "admin" not in session:
        return redirect("/admin")

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    # total users
    cur.execute("SELECT COUNT(*) FROM users")
    total_users = cur.fetchone()[0]

    # total farms
    cur.execute("SELECT COUNT(*) FROM farm_data")
    total_farms = cur.fetchone()[0]

    # high risk farms
    cur.execute("SELECT COUNT(*) FROM farm_data WHERE risk LIKE '%High%'")
    high_risk = cur.fetchone()[0]

    conn.close()

    return render_template(
        "admin_dashboard.html",
        total_users=total_users,
        total_farms=total_farms,
        high_risk=high_risk
    )
@app.route("/delete_farm/<int:id>")
def delete_farm(id):

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    cur.execute("DELETE FROM farm_data WHERE id=?", (id,))

    conn.commit()
    conn.close()
@app.route("/delete_user/<int:id>")
def delete_user(id):

    conn = connect_db()
    conn.execute("DELETE FROM users WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect("/view_users")
    return redirect("/view_farm_data")
@app.route("/edit_user/<int:id>", methods=["GET","POST"])
def edit_user(id):

    conn = connect_db()

    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]

        conn.execute(
            "UPDATE users SET name=?, email=? WHERE id=?",
            (name, email, id)
        )
        conn.commit()
        conn.close()

        return redirect("/view_users")

    user = conn.execute(
        "SELECT * FROM users WHERE id=?",
        (id,)
    ).fetchone()

    conn.close()

    return render_template("edit_user.html", user=user)
@app.route("/view_users")
def view_users():

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    cur.execute("SELECT * FROM users")
    users = cur.fetchall()

    conn.close()

    return render_template("view_users.html", users=users)
@app.route("/admin", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        print("LOGIN ATTEMPT:", username, password)  # 🔍 DEBUG

        if username == "admin" and password == "admin123":
            session["admin"] = True
            print("LOGIN SUCCESS")  # 🔍 DEBUG
            return redirect("/admin_dashboard")
        else:
            print("LOGIN FAILED")  # 🔍 DEBUG
            return "Invalid Admin Credentials"

    return render_template("admin_login.html")

@app.route("/admin_logout")
def admin_logout():

    session.pop("admin", None)

    return redirect("/admin")
# -------------------------
#my_farm_data
# ------------------------
@app.route("/my_farm_data")
def my_farm_data():

    if "user" not in session:
        return redirect("/")

    email = session["user"]

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    cur.execute("SELECT * FROM farm_data WHERE email=?", (email,))
    data = cur.fetchall()

    conn.close()

    return render_template("my_farm_data.html", data=data)
@app.route("/view_farm_data")
def view_farm_data():

    if "admin" not in session:
        return redirect("/admin")

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    # get all farmers
    cur.execute("SELECT DISTINCT email FROM farm_data")
    farmers = cur.fetchall()

    farm_data = {}

    for farmer in farmers:

        email = farmer[0]

        cur.execute("SELECT * FROM farm_data WHERE email=?", (email,))
        data = cur.fetchall()

        farm_data[email] = data

    conn.close()

    return render_template("view_farm_data.html", farm_data=farm_data)
@app.route("/")
def landing():
    return render_template("home.html")
    
# ----------------------------
# RUN APP
# ----------------------------
if __name__ == "__main__":
    app.run(debug=True)
