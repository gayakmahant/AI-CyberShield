from flask import Flask, request, render_template, redirect, session, Response, send_file
from blockchain import Blockchain
import mysql.connector
import pickle

# ----------------- LOAD ML -----------------
model = pickle.load(open("model.pkl", "rb"))
vectorizer = pickle.load(open("vectorizer.pkl", "rb"))

# ----------------- FLASK -----------------
app = Flask(__name__)
app.secret_key = "secretkey"

# ----------------- BLOCKCHAIN -----------------
blockchain = Blockchain()

# ----------------- DATABASE -----------------
db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="",
    database="ai_cybershield"
)
cursor = db.cursor()

# ----------------- ML ANALYSIS -----------------
def analyze_text(text):
    vec = vectorizer.transform([text])
    prediction = model.predict(vec)[0]

    if prediction == 1:
        return 80, "High Risk (ML Detected)", 1
    else:
        return 10, "Low Risk (ML Detected)", 0


# ----------------- HOME -----------------
@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "POST":
        msg = request.form.get("message", "").strip()

        if not msg:
            return render_template("index.html", error="Message cannot be empty")

        if len(msg) < 5:
            return render_template("index.html", error="Message too short")

        score, result, prediction = analyze_text(msg)

        cursor.execute(
            "SELECT id FROM reports WHERE input_text=%s AND ai_result=%s",
            (msg, result)
        )
        exists = cursor.fetchone()

        if not exists:
            # ✅ IMPORTANT FIX
            blockchain_status = "No"
            block_index = None
            block_hash = None

            if "High Risk" in result:
                last_block = blockchain.get_last_block()
                new_block = blockchain.create_block(
                    data=f"{msg} | Score:{score} | {result}",
                    previous_hash=last_block["hash"]
                )
                blockchain_status = "Yes"
                block_index = new_block["index"]
                block_hash = new_block["hash"]

            cursor.execute(
                """
                INSERT INTO reports
                (input_text, risk_score, ai_result, blockchain_status, block_index, block_hash)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (msg, score, result, blockchain_status, block_index, block_hash)
            )
            db.commit()

        return render_template(
            "index.html",
            message=msg,
            score=score,
            result=result
        )

    return render_template("index.html")


# ----------------- LOGIN -----------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = request.form["username"]
        p = request.form["password"]

        cursor.execute(
            "SELECT * FROM admin WHERE username=%s AND password=%s",
            (u, p)
        )
        if cursor.fetchone():
            session["admin"] = u
            return redirect("/dashboard")

        return render_template("login.html", error="Invalid credentials")

    return render_template("login.html")


# ----------------- LOGOUT -----------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# ----------------- DASHBOARD -----------------
@app.route("/dashboard")
def dashboard():
    if "admin" not in session:
        return redirect("/login")

    filter_type = request.args.get("filter", "all")

    cursor.execute("SELECT COUNT(*) FROM reports")
    total = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM reports WHERE ai_result LIKE '%High Risk%'")
    high = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM reports WHERE ai_result LIKE '%Low Risk%'")
    low = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM audit_log WHERE status='Tampered'")
    tampered_count = cursor.fetchone()[0]

    if filter_type == "verified":
        cursor.execute("""
            SELECT r.*
            FROM reports r
            JOIN audit_log a ON r.block_hash = a.block_hash
            WHERE a.status='Verified'
            ORDER BY r.created_at DESC
        """)
    else:
        cursor.execute("SELECT * FROM reports ORDER BY created_at DESC")

    reports = cursor.fetchall()

    return render_template(
        "dashboard.html",
        reports=reports,
        total=total,
        high=high,
        low=low,
        tampered=tampered_count
    )


# ----------------- VERIFY BLOCK -----------------
@app.route("/verify/<block_hash>")
def verify(block_hash):

    # 🔍 1. Find block from blockchain
    block = next((b for b in blockchain.chain if b["hash"] == block_hash), None)

    if not block:
        return "Invalid Proof", 404

    # 🔐 2. Verify blockchain integrity
    is_valid = blockchain.is_chain_valid()
    status = "Verified" if is_valid else "Tampered"

    # ❗ 3. Check: already audited with same status?
    cursor.execute("""
        SELECT id FROM audit_log
        WHERE block_hash = %s AND status = %s
    """, (block_hash, status))
    already = cursor.fetchone()

    # 📝 4. Insert audit log ONLY if not exists
    if not already:
        cursor.execute("""
            INSERT INTO audit_log (block_hash, status)
            VALUES (%s, %s)
        """, (block_hash, status))
        db.commit()

    # 📜 5. Fetch audit trail for UI
    cursor.execute("""
        SELECT * FROM audit_log
        WHERE block_hash = %s
        ORDER BY checked_at DESC
    """, (block_hash,))
    audit_logs = cursor.fetchall()

    return render_template(
        "verify.html",
        block=block,
        valid=is_valid,
        audit_logs=audit_logs
    )




# ----------------- EXPORT CSV -----------------
@app.route("/export")
def export_csv():
    if "admin" not in session:
        return redirect("/login")

    cursor.execute("SELECT input_text, risk_score, ai_result, created_at FROM reports")
    rows = cursor.fetchall()

    def generate():
        yield "Message,Risk Score,Result,Time\n"
        for r in rows:
            yield ",".join(map(str, r)) + "\n"

    return Response(
        generate(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=cyber_reports.csv"}
    )

@app.route("/test-chain")
def test_chain():
    return {
         "length": len(blockchain.chain), 
         "blockchain": blockchain.chain 
         }

# ----------------- PDF PROOF -----------------
from reportlab.platypus import SimpleDocTemplate, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4

@app.route("/download-proof/<block_hash>")
def download_proof(block_hash):
    block = next((b for b in blockchain.chain if b["hash"] == block_hash), None)
    if not block:
        return "Invalid Proof", 404

    file_path = f"proof_{block_hash[:8]}.pdf"
    doc = SimpleDocTemplate(file_path, pagesize=A4)
    styles = getSampleStyleSheet()
    content = []

    content.append(Paragraph("<b>AI CyberShield – Blockchain Proof</b>", styles["Title"]))
    content.append(Paragraph(f"Block Index: {block['index']}", styles["Normal"]))
    content.append(Paragraph(f"Timestamp: {block['timestamp']}", styles["Normal"]))
    content.append(Paragraph(f"Data: {block['data']}", styles["Normal"]))
    content.append(Paragraph(f"Hash: {block['hash']}", styles["Normal"]))
    content.append(Paragraph("Status: VERIFIED", styles["Normal"]))

    doc.build(content)
    return send_file(file_path, as_attachment=True)


# ----------------- RUN -----------------
if __name__ == "__main__":
    app.run(debug=True)
