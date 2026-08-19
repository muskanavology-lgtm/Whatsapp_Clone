"""
app.py
------
WhatsApp Clone - Backend Server
Flask handles REST APIs (login/register/history) aur
Flask-SocketIO real-time messaging, typing indicator, online status,
aur delivery/read receipts handle karta hai.

Run:
    pip install -r requirements.txt
    python app.py

Server chalega: http://localhost:5000
"""

from flask import Flask, request, jsonify, session, render_template
from flask_socketio import SocketIO, emit, join_room, leave_room
from flask_cors import CORS
import database as db
import os

app = Flask(__name__)
app.config["SECRET_KEY"] = "whatsapp-clone-secret-key-change-in-production"
CORS(app, supports_credentials=True)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="eventlet")

# sid <-> user_id mapping for socket connections (in-memory, real-time only)
online_sids = {}   # user_id -> sid
sid_to_user = {}   # sid -> user_id
db.init_db()
# ============ PAGE ROUTES ============
@app.route("/")
def index():
    return render_template("index.html")
# ============ AUTH APIs ============
@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json()
    username = (data.get("username") or "").strip()
    phone = (data.get("phone") or "").strip()
    password = data.get("password") or ""
    if not username or not password:
        return jsonify({"success": False, "message": "Username aur password zaroori hai"}), 400
    if len(password) < 4:
        return jsonify({"success": False, "message": "Password kam se kam 4 characters ka ho"}), 400
    avatar_letter = username[0].upper()
    user = db.create_user(username, phone, password, avatar_letter)
    if not user:
        return jsonify({"success": False, "message": "Username ya phone pehle se registered hai"}), 409
    session["user_id"] = user["id"]
    session["username"] = user["username"]
    return jsonify({"success": True, "user": {
        "id": user["id"], "username": user["username"], "avatar": user["avatar"]
    }})
@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json()
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    user = db.verify_user(username, password)
    if not user:
        return jsonify({"success": False, "message": "Galat username ya password"}), 401
    session["user_id"] = user["id"]
    session["username"] = user["username"]
    return jsonify({"success": True, "user": {
        "id": user["id"], "username": user["username"], "avatar": user["avatar"],
        "status_msg": user["status_msg"]
    }})
@app.route("/api/logout", methods=["POST"])
def logout():
    user_id = session.get("user_id")
    if user_id:
        db.set_online_status(user_id, False)
        if user_id in online_sids:
            sid = online_sids.pop(user_id)
            sid_to_user.pop(sid, None)
        socketio.emit("user_status_changed", {"user_id": user_id, "is_online": False})
    session.clear()
    return jsonify({"success": True})
@app.route("/api/me", methods=["GET"])
def me():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"success": False}), 401
    user = db.get_user_by_id(user_id)
    if not user:
        return jsonify({"success": False}), 401
    return jsonify({"success": True, "user": {
        "id": user["id"], "username": user["username"], "avatar": user["avatar"],
        "status_msg": user["status_msg"]
    }})
# ============ CHAT / DATA APIs ============
@app.route("/api/users", methods=["GET"])
def get_users():
    """Sidebar ke liye saare available contacts (khud ko chhod kar)"""
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"success": False}), 401
    users = db.get_all_users(exclude_id=user_id)
    result = []
    for u in users:
        last_msg = db.get_last_message(user_id, u["id"])
        unread = db.get_unread_count(u["id"], user_id)  # unread FROM this user TO me
        result.append({
            **u,
            "last_message": last_msg["content"] if last_msg else "",
            "last_message_time": last_msg["timestamp"] if last_msg else "",
            "last_message_sender": last_msg["sender_id"] if last_msg else None,
            "unread_count": unread
        })
    # sabse recent chat sabse upar
    result.sort(key=lambda x: x["last_message_time"], reverse=True)
    return jsonify({"success": True, "users": result})
@app.route("/api/messages/<int:other_user_id>", methods=["GET"])
def get_messages(other_user_id):
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"success": False}), 401
    messages = db.get_conversation(user_id, other_user_id)
    db.mark_messages_read(other_user_id, user_id)  # maine unke messages padh liye
    # agar receiver online hai to sender ko "read" ka real-time update bhejo
    if other_user_id in online_sids:
        socketio.emit("messages_read", {"reader_id": user_id}, room=online_sids[other_user_id])
    return jsonify({"success": True, "messages": messages})

# ============ SOCKET.IO EVENTS ============
@socketio.on("connect")
def handle_connect():
    print("Client connected:", request.sid)
@socketio.on("join")
def handle_join(data):
    """User apna personal room join karta hai (uske user_id se) taaki
    unhe seedha real-time messages mil sakein."""
    user_id = data.get("user_id")
    if not user_id:
        return
    join_room(str(user_id))
    online_sids[user_id] = request.sid
    sid_to_user[request.sid] = user_id
    db.set_online_status(user_id, True)
    emit("user_status_changed", {"user_id": user_id, "is_online": True}, broadcast=True)
    print(f"User {user_id} joined & is online")


@socketio.on("disconnect")
def handle_disconnect():
    user_id = sid_to_user.pop(request.sid, None)
    if user_id:
        online_sids.pop(user_id, None)
        db.set_online_status(user_id, False)
        emit("user_status_changed", {"user_id": user_id, "is_online": False}, broadcast=True)
        print(f"User {user_id} disconnected")


@socketio.on("send_message")
def handle_send_message(data):
    """
    data = { sender_id, receiver_id, content, msg_type }
    Real WhatsApp jaisa flow:
    1. DB me save
    2. Sender ko turant 'message_sent' ack (single tick)
    3. Receiver agar online hai to turant 'receive_message' (double tick - delivered)
    """
    sender_id = data.get("sender_id")
    receiver_id = data.get("receiver_id")
    content = data.get("content", "").strip()
    msg_type = data.get("msg_type", "text")

    if not sender_id or not receiver_id or not content:
        return

    msg = db.save_message(sender_id, receiver_id, content, msg_type)

    # sender ko acknowledgement (uska apna chat window update ho)
    emit("message_sent", msg, room=str(sender_id))

    # receiver agar online hai to turant deliver karo
    if receiver_id in online_sids:
        db.mark_delivered(sender_id, receiver_id)
        msg["status"] = "delivered"
        emit("receive_message", msg, room=str(receiver_id))
        emit("message_status_update", {"id": msg["id"], "status": "delivered"}, room=str(sender_id))
    else:
        # offline hai -> jab login karega DB se already mil jayega (push notification style)
        emit("receive_message", msg, room=str(receiver_id))


@socketio.on("typing")
def handle_typing(data):
    receiver_id = data.get("receiver_id")
    sender_id = data.get("sender_id")
    if receiver_id in online_sids:
        emit("typing", {"sender_id": sender_id}, room=str(receiver_id))


@socketio.on("stop_typing")
def handle_stop_typing(data):
    receiver_id = data.get("receiver_id")
    sender_id = data.get("sender_id")
    if receiver_id in online_sids:
        emit("stop_typing", {"sender_id": sender_id}, room=str(receiver_id))


if __name__ == "__main__":
    print("🚀 WhatsApp Clone server chal raha hai: http://localhost:5000")
    socketio.run(app, host="0.0.0.0", port=5000, debug=True)
