from flask import Flask, render_template, request, redirect, url_for, make_response
import json, os

app = Flask(__name__)
app.secret_key = "devkey"

VALID_USER = {"email": "admin@example.com", "password": "letmein"}

@app.route("/")
def index():
    return redirect(url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        email = request.form.get("email")
        pw = request.form.get("password")
        if email == VALID_USER["email"] and pw == VALID_USER["password"]:
            resp = redirect(url_for("dashboard"))
            resp.set_cookie("auth", "ok")
            return resp
        error = "Invalid credentials"
    return render_template("login.html", error=error)

@app.route("/dashboard")
def dashboard():
    if request.cookies.get("auth") != "ok":
        return redirect(url_for("login"))
    return render_template("dashboard.html")

@app.route("/export")
def export():
    path = os.path.join(os.path.dirname(__file__), "data", "candidates_july.json")
    rows = json.load(open(path))
    cols = list(rows[0].keys()) if rows else []
    csv = ",".join(cols) + "\n" + "\n".join(
        ",".join(str(r.get(c, "")) for c in cols) for r in rows
    )
    resp = make_response(csv)
    resp.headers["Content-Disposition"] = "attachment; filename=candidates_July_2024.csv"
    resp.headers["Content-Type"] = "text/csv"
    return resp

if __name__ == "__main__":
    app.run(port=5057, debug=True)
