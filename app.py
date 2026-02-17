from flask import Flask, render_template, request, jsonify
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import json
from datetime import datetime

app = Flask(__name__)

# 🔐 Google Sheets Setup
# 🔐 Google Sheets Setup
scope = [
    "https://spreadsheets.google.com/feeds",
    "https://www.googleapis.com/auth/drive"
]


creds = ServiceAccountCredentials.from_json_keyfile_name(
    "credentials.json", scope)

client = gspread.authorize(creds)

# ✅ YOUR REAL SHEET ID
SHEET_ID = "1dK3d2ZbcPTn7SwFRNeN9-BSqA3BmV_iQEVItkc3a7FE"

sheet = client.open_by_key(SHEET_ID)

users_sheet = sheet.worksheet("Users")
tokens_sheet = sheet.worksheet("Today_Tokens")

# 📁 Load Config
def load_config():
    with open("config.json") as f:
        return json.load(f)

# 🌐 Pages
@app.route("/")
def login():
    return render_template("login.html")

@app.route("/admin")
def admin():
    return render_template("admin.html")

@app.route("/doctor")
def doctor():
    return render_template("doctor.html")

@app.route("/config")
def config():
    return render_template("config.html", config=load_config())

# 🔐 Login API
@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.json
    users = users_sheet.get_all_records()

    for user in users:
        if user["Username"] == data["username"] and user["Password"] == data["password"]:
            return jsonify({
                "success": True,
                "role": user["Role"],
                "doctorName": user.get("DoctorName", "")
            })

    return jsonify({"success": False})

@app.route("/api/add_token", methods=["POST"])
def add_token():
    data = request.json
    print("Received data:", data)  # 👈 DEBUG LINE

    if not data:
        return jsonify({"error": "No data received"}), 400

    records = tokens_sheet.get_all_values()
    token = len(records)

    now = datetime.now().strftime("%d/%m/%Y %I:%M %p")

    tokens_sheet.append_row([
        token,
        data.get("name", ""),
        data.get("mobile", ""),
        data.get("dept", ""),
        data.get("doctor", ""),
        "Waiting",
        now
    ])

    return jsonify({"message": "Token Added"})


# 📋 Get Tokens
@app.route("/api/tokens")
def get_tokens():
    tokens = tokens_sheet.get_all_records()
    return jsonify(tokens)

# 🔄 Update Status (✔ Added)
@app.route("/api/update_status", methods=["POST"])
def update_status():
    data = request.json
    records = tokens_sheet.get_all_records()

    for i, row in enumerate(records, start=2):  # start=2 skips header
        if str(row["Token"]) == str(data["token"]):
            tokens_sheet.update_cell(i, 6, data["status"])  # column 6 = Status
            return jsonify({"message": "Status Updated"})

    return jsonify({"message": "Token Not Found"})

# 📦 Move Completed Tokens → History
@app.route("/api/move_history", methods=["POST"])
def move_history():
    try:
        history_sheet = sheet.worksheet("History")
        records = tokens_sheet.get_all_records()

        rows_to_delete = []
        moved = 0

        for i, row in enumerate(records, start=2):  # start=2 skip header
            if row["Status"] == "Completed":
                history_sheet.append_row([
                    row["Token"],
                    row["Name"],
                    row["Mobile"],
                    row["Department"],
                    row["Doctor"],
                    row["Status"],
                    row["Time"]
                ])
                rows_to_delete.append(i)
                moved += 1

        # delete from bottom → avoids shifting issue
        for row_index in reversed(rows_to_delete):
            tokens_sheet.delete_rows(row_index)

        return jsonify({"message": f"{moved} tokens moved to History"})

    except Exception as e:
        print("MOVE HISTORY ERROR:", e)
        return jsonify({"error": str(e)}), 500

# 📜 Get History
@app.route("/api/history")
def get_history():
    history_sheet = sheet.worksheet("History")
    records = history_sheet.get_all_records()
    return jsonify(records)

@app.route("/history")
def history():
    return render_template("history.html")


# ⚙️ Save Config
@app.route("/api/save_config", methods=["POST"])
def save_config():
    with open("config.json", "w") as f:
        json.dump(request.json, f, indent=4)
    return jsonify({"message": "Config Saved"})

if __name__ == "__main__":
    app.run()
