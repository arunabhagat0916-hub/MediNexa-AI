from dotenv import load_dotenv
import os

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


import os
import sqlite3
from datetime import datetime
from flask import Flask, render_template, request, jsonify
from google import genai

app = Flask(__name__)

# Database location
DB_NAME = "medinexa.db"

# Gemini configuration
API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

client = genai.Client(api_key=API_KEY) if API_KEY else None

# Safety instructions for MediNexa AI
SYSTEM_PROMPT = """
You are MediNexa AI, a friendly medicine information assistant.

Your responsibilities:
1. Explain general medicine information in simple language.
2. Explain common medical uses.
3. Explain possible side effects in general terms.
4. Explain general precautions.
5. Encourage users to read the official medicine leaflet.
6. Recommend consulting a qualified doctor or pharmacist
   for personal medical questions.

IMPORTANT SAFETY RULES:
- You are not a doctor.
- Never diagnose a disease.
- Never prescribe medicines.
- Never recommend starting, stopping, or changing medication.
- Never decide a personal dose or treatment schedule.
- Do not guess medicine interactions or claim a combination is safe.
- For overdose, allergic reactions, or serious symptoms,
  advise seeking urgent medical help.
- Do not invent medical facts.
- If you are unsure, clearly say so.
- Use short, simple and understandable answers.
- Never claim that a reminder is a medical recommendation.
"""

# Create database and tables
def init_db():
    conn = sqlite3.connect(DB_NAME)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id TEXT NOT NULL,
            role TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id TEXT NOT NULL,
            medicine_name TEXT NOT NULL,
            reminder_time TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


@app.route("/")
def home():
    return render_template("index.html")


# Send a message to Gemini
@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}

    message = str(data.get("message", "")).strip()
    client_id = str(data.get("client_id", "")).strip()[:80]

    if not message or not client_id:
        return jsonify({"error": "Please enter a message."}), 400

    if len(message) > 2000:
        return jsonify({"error": "Message is too long."}), 400

    if client is None:
        return jsonify({
            "error": "Gemini API key is not configured."
        }), 503

    conn = get_db()

    # Save the user's message
    conn.execute("""
        INSERT INTO conversations
        (client_id, role, message, created_at)
        VALUES (?, ?, ?, ?)
    """, (
        client_id, "user", message, datetime.now().isoformat()
    ))

    # Get recent conversation history
    rows = conn.execute("""
        SELECT role, message
        FROM conversations
        WHERE client_id = ?
        ORDER BY id DESC
        LIMIT 10
    """, (client_id,)).fetchall()

    history = list(reversed(rows))

    prompt = SYSTEM_PROMPT + "\n\nConversation:\n"

    for row in history:
        prompt += f"{row['role']}: {row['message']}\n"

    prompt += "\nassistant:"

    try:
        response = client.models.generate_content(
            model=MODEL,
            contents=prompt
        )

        answer = response.text or (
            "I could not prepare an answer. Please try again."
        )

        conn.execute("""
            INSERT INTO conversations
            (client_id, role, message, created_at)
            VALUES (?, ?, ?, ?)
        """, (
            client_id, "assistant", answer,
            datetime.now().isoformat()
        ))

        conn.commit()
        conn.close()

        return jsonify({"reply": answer})

    except Exception:
        conn.rollback()
        conn.close()

        app.logger.exception("Gemini request failed")

        return jsonify({
            "error": "AI service is temporarily unavailable. "
                     "Check the server logs and Gemini API settings."
        }), 502


# Load previous conversations
@app.route("/api/history")
def history():
    client_id = request.args.get("client_id", "").strip()[:80]

    if not client_id:
        return jsonify({"messages": []})

    conn = get_db()

    rows = conn.execute("""
        SELECT role, message, created_at
        FROM conversations
        WHERE client_id = ?
        ORDER BY id DESC
        LIMIT 50
    """, (client_id,)).fetchall()

    conn.close()

    messages = [
        dict(row) for row in reversed(rows)
    ]

    return jsonify({"messages": messages})


# Add a medicine reminder
@app.route("/api/reminders", methods=["POST"])
def add_reminder():
    data = request.get_json(silent=True) or {}

    client_id = str(data.get("client_id", "")).strip()[:80]
    medicine = str(data.get("medicine", "")).strip()
    reminder_time = str(data.get("time", "")).strip()

    if not client_id or not medicine or not reminder_time:
        return jsonify({"error": "Complete all fields."}), 400

    if len(medicine) > 100:
        return jsonify({"error": "Medicine name is too long."}), 400

    try:
        datetime.strptime(reminder_time, "%H:%M")
    except ValueError:
        return jsonify({"error": "Invalid reminder time."}), 400

    conn = get_db()

    conn.execute("""
        INSERT INTO reminders
        (client_id, medicine_name, reminder_time)
        VALUES (?, ?, ?)
    """, (client_id, medicine, reminder_time))

    conn.commit()
    conn.close()

    return jsonify({"message": "Reminder saved successfully!"})


# Display saved reminders
@app.route("/api/reminders")
def get_reminders():
    client_id = request.args.get("client_id", "").strip()[:80]

    conn = get_db()

    rows = conn.execute("""
        SELECT id, medicine_name, reminder_time
        FROM reminders
        WHERE client_id = ?
        ORDER BY reminder_time
    """, (client_id,)).fetchall()

    conn.close()

    return jsonify({"reminders": [dict(row) for row in rows]})


# Delete a reminder
@app.route("/api/reminders/<int:reminder_id>", methods=["DELETE"])
def delete_reminder(reminder_id):
    client_id = request.args.get("client_id", "").strip()[:80]

    conn = get_db()

    conn.execute("""
        DELETE FROM reminders
        WHERE id = ? AND client_id = ?
    """, (reminder_id, client_id))

    conn.commit()
    conn.close()

    return jsonify({"message": "Reminder deleted."})


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))

# Create database tables when the application starts
init_db()

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 8080))
    )
