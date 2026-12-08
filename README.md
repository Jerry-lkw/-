import sqlite3
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)
DB_NAME = "leftover_food.db"

# 初始化 SQLite 資料庫
def init_db():
    with sqlite3.connect(DB_NAME) as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS stores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                food_info TEXT NOT NULL,
                address TEXT NOT NULL,
                lat REAL NOT NULL,
                lng REAL NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        # 若資料庫是空的，預先塞入一筆測試資料
        cursor = conn.execute('SELECT COUNT(*) FROM stores')
        if cursor.fetchone()[0] == 0:
            conn.execute('''
                INSERT INTO stores (name, food_info, address, lat, lng)
                VALUES (?, ?, ?, ?, ?)
            ''', ('範例麵包店', '晚間8點後吐司與波蘿麵包半價', '苗栗縣苗栗市中正路', 24.5601, 120.8214))

# 前端網頁與地圖介面 (使用 Leaflet + OpenStreetMap)
HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="zh-TW">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>剩食店家地圖分享平台</title>
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 0; display: flex; flex-direction: column; height: 100vh; }
        header { background: #2e7d32; color: white; padding: 12px 20px; font-size: 1.2em; font-weight: bold; }
        .container { display: flex; flex: 1; overflow: hidden; }
        #sidebar { width: 320px; padding: 15px; background: #f9f9f9; border-right: 1px solid #ddd; overflow-y: auto; }
        #map { flex: 1; }
        .form-group { margin-bottom: 12px; }
        label { display: block; font-size: 0.9em; margin-bottom: 4px; font-weight: bold; }
        input, textarea { width: 100%; padding: 8px; box-sizing: border-box; border: 1px solid #ccc; border-radius: 4px; }
        button { width: 100%; padding: 10px; background: #2e7d32; color: white; border: none; border-radius: 4px; cursor: pointer; font-size: 1em; }
        button:hover { background: #1b5e20; }
        .hint { font-size: 0.85em; color: #666; margin-bottom: 15px; background: #e8f5e9; padding: 8px; border-radius: 4px; }
        .store-item { background: white; padding: 10px; margin-bottom: 10px; border-radius: 4px; border: 1px solid #e0e0e0; }
        .store-item h4 { margin: 0 0 5px 0; color: #2e7d32; }
        .store-item p { margin: 3px 0; font-size: 0.9em; }
        @media (max-width: 768px) {
            .container { flex-direction: column; }
            #sidebar { width: 100%; height: 45%; border-right: none; border-bottom: 1px solid #ddd; }
            #map { height: 55%; }
        }
    </style>
</head>
<body>
    <header>🍱 剩食店家共享地圖</header>
    <div class="container">
        <div id="sidebar">
            <div class="hint">💡 <b>操作提示：</b>直接點擊右側地圖上的位置，系統會自動填入經緯度！</div>
            <form id="storeForm">
                <div class="form-group">
                    <label>店家名稱</label>
                    <input type="text" id="name" placeholder="例如：幸福便當店" required>
                </div>
                <div class="form-group">
                    <label>剩食內容與優惠時間</label>
                    <textarea id="food_info" rows="2" placeholder="例如：20:30後便當一律50元，約剩5個" required></textarea>
                </div>
                <div class="form-group">
                    <label>地址或地標說明</label>
                    <input type="text" id="address" placeholder="例如：XX路123號" required>
                </div>
                <div class="form-group">
                    <label>緯度 (Latitude)</label>
                    <input type="number" step="any" id="lat" placeholder="點擊地圖自動取得" required>
                </div>
                <div class="form-group">
                    <label>經度 (Longitude)</label>
                    <input type="number" step="any" id="lng" placeholder="點擊地圖自動取得" required>
                </div>
                <button type="submit">新增並分享店家</button>
            </form>
            <hr style="margin: 20px 0;">
            <h3>📍 最新回報列表</h3>
            <div id="storeList"></div>
        </div>
        <div id="map"></div>
    </div>

    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <script>
        // 初始化地圖 (預設座標：苗栗市)
        const map = L.map('map').setView([24.5601, 120.8214], 14);
        L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
            attribution: '&copy; OpenStreetMap contributors'
        }).addTo(map);

        let markersLayer = L.layerGroup().addTo(map);
        let tempMarker = null;

        // 點擊地圖取得座標
        map.on('click', function(e) {
            const lat = e.latlng.lat.toFixed(6);
            const lng = e.latlng.lng.toFixed(6);
            document.getElementById('lat').value = lat;
            document.getElementById('lng').value = lng;

            if (tempMarker) map.removeLayer(tempMarker);
            tempMarker = L.marker([lat, lng]).addTo(map).bindPopup("新店家預定位置").openPopup();
        });

        // 載入所有店家資料並顯示於地圖與側邊欄
        async function loadStores() {
            const res = await fetch('/api/stores');
            const stores = await res.json();
            
            markersLayer.clearLayers();
            const listDiv = document.getElementById('storeList');
            listDiv.innerHTML = '';

            stores.forEach(store => {
                // 地圖標記
                const marker = L.marker([store.lat, store.lng]).addTo(markersLayer);
                marker.bindPopup(`
                    <b>${store.name}</b><br>
                    🍱 ${store.food_info}<br>
                    📍 ${store.address}<br>
                    <small style="color:gray;">更新時間: ${store.created_at}</small>
                `);

                // 側邊欄列表
                const item = document.createElement('div');
                item.className = 'store-item';
                item.innerHTML = `
                    <h4>${store.name}</h4>
                    <p>🍱 ${store.food_info}</p>
                    <p>📍 ${store.address}</p>
                    <small style="color:#888;">${store.created_at}</small>
                `;
                item.onclick = () => {
                    map.setView([store.lat, store.lng], 16);
                    marker.openPopup();
                };
                listDiv.appendChild(item);
            });
        }

        // 送出表單新增店家
        document.getElementById('storeForm').addEventListener('submit', async function(e) {
            e.preventDefault();
            const data = {
                name: document.getElementById('name').value,
                food_info: document.getElementById('food_info').value,
                address: document.getElementById('address').value,
                lat: parseFloat(document.getElementById('lat').value),
                lng: parseFloat(document.getElementById('lng').value)
            };

            const res = await fetch('/api/stores', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data)
            });

            if (res.ok) {
                alert('新增成功！');
                document.getElementById('storeForm').reset();
                if (tempMarker) map.removeLayer(tempMarker);
                loadStores();
            }
        });

        // 網頁載入時讀取資料
        loadStores();
    </script>
</body>
</html>
'''

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

# API: 取得所有剩食店家
@app.route('/api/stores', methods=['GET'])
def get_stores():
    with sqlite3.connect(DB_NAME) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute('SELECT * FROM stores ORDER BY id DESC').fetchall()
        return jsonify([dict(row) for row in rows])

# API: 新增剩食店家
@app.route('/api/stores', methods=['POST'])
def add_store():
    data = request.json
    with sqlite3.connect(DB_NAME) as conn:
        conn.execute('''
            INSERT INTO stores (name, food_info, address, lat, lng)
            VALUES (?, ?, ?, ?, ?)
        ''', (data['name'], data['food_info'], data['address'], data['lat'], data['lng']))
    return jsonify({'status': 'success'}), 201

if __name__ == '__main__':
    init_db()
    # host='0.0.0.0' 讓同一個 Wi-Fi 區網內的其他設備也能連線
    app.run(host='0.0.0.0', port=5000, debug=True)
