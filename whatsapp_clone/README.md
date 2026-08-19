# WhatsApp Clone (Python Flask + Socket.IO)

Ek full-stack real-time WhatsApp clone — Python backend (Flask + Flask-SocketIO)
aur HTML/CSS/JS frontend, WhatsApp jaisa hi design ke saath.

## Features
- Register / Login (session-based auth, password hashing)
- Real-time messaging (Socket.IO)
- Online / offline status with green dot
- Typing indicator ("typing...")
- Message ticks: sent (✓), delivered (✓✓), read (✓✓ blue)
- Unread message badge + last message preview in sidebar
- Toast + sound notification jab dusra tab/chat khula ho
- SQLite database (proper persistent data — koi data loss nahi)
- WhatsApp jaisa exact green theme UI, chat bubbles, date dividers

## Folder Structure
```
whatsapp_clone/
├── app.py                 # Flask + SocketIO backend server
├── database.py             # SQLite DB models & helper functions
├── requirements.txt
├── templates/
│   └── index.html          # Login/Register/Chat UI (single page)
└── static/
    ├── css/style.css       # WhatsApp-style design
    └── js/app.js           # Real-time frontend logic
```

## Setup & Run

1. Python 3.9+ install hona chahiye.

2. Virtual environment banayein (recommended):
```bash
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
```

3. Dependencies install karein:
```bash
pip install -r requirements.txt
```

4. Server run karein:
```bash
python app.py
```

5. Browser mein kholein:
```
http://localhost:5000
```

## Multi-user Test Karne Ke Liye
Real-time chat test karne ke liye do alag browser windows (ya ek normal + ek
incognito window) mein `http://localhost:5000` kholein, do alag accounts se
register/login karein, aur ek dusre ko message bhejein — turant real-time
message, typing indicator, aur read ticks dikhenge.

## Database
`whatsapp.db` (SQLite) automatically first run par ban jaati hai isi folder
mein. Isme 3 tables hain: `users`, `messages`, `contacts`. Data permanently
save rehta hai — server restart karne par bhi purane messages/users nahi
delete honge.

## Production Notes
- `app.config["SECRET_KEY"]` ko production mein ek strong random key se
  replace karein.
- Production deployment ke liye `debug=False` rakhein aur gunicorn +
  eventlet worker use karein:
  ```bash
  gunicorn --worker-class eventlet -w 1 app:app
  ```
- SQLite chhote/medium scale ke liye theek hai; badi scale ke liye
  PostgreSQL/MySQL mein migrate kar sakte hain (database.py mein queries
  update karni hongi).
