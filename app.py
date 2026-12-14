
import sqlite3
from pathlib import Path

from flask import Flask, request, jsonify, render_template

app = Flask(__name__)

# 資料庫放在 app.py 同一層
DB_NAME = Path(__file__).parent / "leftover_food.db"


# 連接資料庫
def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


# 初始化資料庫
def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS stores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                food_info TEXT NOT NULL,
                address TEXT NOT NULL,
                lat REAL NOT NULL,
                lng REAL NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 如果沒有資料，加入測試資料
        count = conn.execute(
            "SELECT COUNT(*) FROM stores"
        ).fetchone()[0]

        if count == 0:
            conn.execute("""
                INSERT INTO stores
                (name, food_info, address, lat, lng)
                VALUES (?, ?, ?, ?, ?)
            """, (
                "範例麵包店",
                "晚間8點後吐司與波蘿麵包半價",
                "苗栗縣苗栗市中正路",
                24.5601,
                120.8214
            ))


# 首頁
@app.route("/")
def index():
    return render_template("index.html")


# API：取得所有店家
@app.route("/api/stores", methods=["GET"])
def get_stores():
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM stores ORDER BY id DESC"
        ).fetchall()

    return jsonify([dict(row) for row in rows])


# API：新增店家
@app.route("/api/stores", methods=["POST"])
def add_store():
    data = request.get_json(silent=True)

    if not data:
        return jsonify({"error": "沒有收到有效資料"}), 400

    try:
        name = str(data.get("name", "")).strip()
        food_info = str(data.get("food_info", "")).strip()
        address = str(data.get("address", "")).strip()
        lat = float(data.get("lat"))
        lng = float(data.get("lng"))

        if not name or not food_info or not address:
            return jsonify({"error": "欄位不可空白"}), 400

        if not (-90 <= lat <= 90 and -180 <= lng <= 180):
            return jsonify({"error": "經緯度不合法"}), 400

    except (TypeError, ValueError):
        return jsonify({"error": "資料格式錯誤"}), 400

    with get_db() as conn:
        conn.execute("""
            INSERT INTO stores
            (name, food_info, address, lat, lng)
            VALUES (?, ?, ?, ?, ?)
        """, (name, food_info, address, lat, lng))

    return jsonify({"status": "success"}), 201


if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=5000, debug=True)
