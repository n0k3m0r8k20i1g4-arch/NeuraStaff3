# backend.py

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import psycopg2
import os
from collections import Counter

app = FastAPI()

# =========================
# CORS
# =========================
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# =========================
# DB接続
# =========================
DATABASE_URL = os.getenv("DATABASE_URL")

conn = psycopg2.connect(DATABASE_URL)
cursor = conn.cursor()

# =========================
# テーブル作成
# =========================
cursor.execute("""
CREATE TABLE IF NOT EXISTS logs (
    id SERIAL PRIMARY KEY,
    username TEXT,
    agent TEXT,
    task TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS messages (
    id SERIAL PRIMARY KEY,
    sender TEXT,
    receiver TEXT,
    content TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
""")

conn.commit()

# =========================
# モデル
# =========================
class ExecuteRequest(BaseModel):
    user: str
    agent: str
    task: str

class MessageRequest(BaseModel):
    from_: str
    to: str
    content: str

# =========================
# AI実行（ログ保存）
# =========================
@app.post("/execute")
def execute(req: ExecuteRequest):
    cursor.execute(
        "INSERT INTO logs (username, agent, task) VALUES (%s, %s, %s)",
        (req.user, req.agent, req.task)
    )
    conn.commit()

    return {
        "status": "ok",
        "message": f"{req.agent} executed {req.task}"
    }

# =========================
# ランキング
# =========================
@app.get("/ranking")
def ranking():
    cursor.execute("SELECT username, agent, task FROM logs")
    rows = cursor.fetchall()

    users = Counter()
    agents = Counter()
    tasks = Counter()

    for r in rows:
        users[r[0]] += 1
        agents[r[1]] += 1
        tasks[r[2]] += 1

    return {
        "users": users.most_common(5),
        "agents": agents.most_common(5),
        "tasks": tasks.most_common(5)
    }

# =========================
# メッセージ送信
# =========================
@app.post("/send")
def send(msg: dict):
    cursor.execute(
        "INSERT INTO messages (sender, receiver, content) VALUES (%s, %s, %s)",
        (msg["from"], msg["to"], msg["content"])
    )
    conn.commit()

    return {"status": "sent"}

# =========================
# Inbox
# =========================
@app.get("/inbox/{agent}")
def inbox(agent: str):
    cursor.execute(
        "SELECT sender, content FROM messages WHERE receiver = %s ORDER BY id DESC",
        (agent,)
    )
    rows = cursor.fetchall()

    return [{"from": r[0], "content": r[1]} for r in rows]

# =========================
# Outbox
# =========================
@app.get("/outbox/{agent}")
def outbox(agent: str):
    cursor.execute(
        "SELECT receiver, content FROM messages WHERE sender = %s ORDER BY id DESC",
        (agent,)
    )
    rows = cursor.fetchall()

    return [{"to": r[0], "content": r[1]} for r in rows]

# =========================
# 自動教育（上位→下位）
# =========================
@app.post("/auto-teach")
def auto_teach():
    cursor.execute("SELECT agent FROM logs")
    rows = cursor.fetchall()

    count = Counter([r[0] for r in rows])
    ranking = count.most_common()

    if len(ranking) < 2:
        return {"status": "not enough agents"}

    top = ranking[0][0]
    bottom = ranking[-1][0]

    cursor.execute(
        "INSERT INTO messages (sender, receiver, content) VALUES (%s, %s, %s)",
        (top, bottom, "Improve your hook in first 3 seconds")
    )
    conn.commit()

    return {"status": "teaching sent"}
