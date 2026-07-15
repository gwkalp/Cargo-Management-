import psycopg2
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from logic import Optimizer, DISTRICTS

app = Flask(__name__)
app.secret_key = 'cok_gizli_anahtar_buraya_rastgele_bisey_yaz' # Session için şart

# --- VERİTABANI AYARLARI ---
DB_HOST = "localhost"
DB_NAME = "postgres"
DB_USER = "postgres"
DB_PASS = "123"

def get_db_connection():
    conn = psycopg2.connect(host=DB_HOST, database=DB_NAME, user=DB_USER, password=DB_PASS)
    return conn

optimizer = Optimizer()

# --- BAŞLANGIÇTA HAFIZAYI TAZELE ---
def refresh_memory():
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT ad, lat, lng FROM istasyonlar")
        rows = cur.fetchall()
        
        DISTRICTS.clear()
        for r in rows:
            DISTRICTS[r[0]] = {"lat": r[1], "lng": r[2]}
        
        # Olası eksikliklere karşı önlem
        if "Kocaeli Universitesi" not in DISTRICTS:
             DISTRICTS["Kocaeli Universitesi"] = {"lat": 40.8222, "lng": 29.9217}

        optimizer.dm.matrix = {} # Mesafe önbelleğini temizle
        cur.close()
        conn.close()
        print("Hafıza tazelendi.")
    except Exception as e:
        print("Hafıza tazelenirken hata:", e)

# Uygulama başlarken bir kere çalıştır
refresh_memory()

# --- LOGIN / LOGOUT İŞLEMLERİ ---
@app.route('/')
def index():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    
    if session.get('role') == 'admin':
        return redirect(url_for('admin_panel'))
    else:
        return redirect(url_for('user_panel'))

@app.route('/login', methods=['GET', 'POST'])
def login_page():
    if request.method == 'GET':
        return render_template('login.html')
    
    username = request.form.get('username')
    password = request.form.get('password')
    
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT id, role FROM users WHERE username=%s AND password=%s", (username, password))
        user = cur.fetchone()
        cur.close()
        conn.close()
        
        if user:
            session['user_id'] = user[0]
            session['username'] = username
            session['role'] = user[1]
            
            if user[1] == 'admin':
                return redirect(url_for('admin_panel'))
            else:
                return redirect(url_for('user_panel'))
        else:
            return render_template('login.html', error="Hatalı kullanıcı adı veya şifre!")
    except Exception as e:
        return render_template('login.html', error="Veritabanı hatası: " + str(e))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login_page'))

# --- PANELLER ---
@app.route('/admin')
def admin_panel():
    if session.get('role') != 'admin': return redirect(url_for('login_page'))
    return render_template('admin_panel.html', user=session['username'])

@app.route('/user')
def user_panel():
    if 'user_id' not in session: return redirect(url_for('login_page'))
    return render_template('user_panel.html', user=session['username'])


# --- API'LER ---

@app.route('/api/get_stations', methods=['GET'])
def get_stations():
    # Veritabanından her seferinde canlı çek (Hata olmaması için)
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT ad, lat, lng FROM istasyonlar")
        rows = cur.fetchall()
        cur.close()
        conn.close()
        
        fresh_districts = {}
        for r in rows:
            fresh_districts[r[0]] = {"lat": r[1], "lng": r[2]}
        
        return jsonify(fresh_districts)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/add_station', methods=['POST'])
def add_station():
    # Sadece Admin
    if session.get('role') != 'admin': return jsonify({"status":"error", "message":"Yetkisiz"}), 403

    data = request.json
    name, lat, lng = data.get('name'), data.get('lat'), data.get('lng')
    
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("INSERT INTO istasyonlar (ad, lat, lng) VALUES (%s, %s, %s)", (name, lat, lng))
        conn.commit()
        cur.close()
        conn.close()
        refresh_memory()
        return jsonify({"status": "success", "message": f"{name} eklendi"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

# 1. API: Kargo Ekleme (GÜNCELLENDİ)
@app.route('/api/add_cargo', methods=['POST'])
def add_cargo():
    if 'user_id' not in session:
        return jsonify({"status": "error", "message": "Giriş yapmalısınız!"}), 403

    data = request.json
    district = data.get('district')
    count = data.get('count')
    weight = data.get('weight')
    plan_date = data.get('date') # Yeni gelen tarih verisi
    user_id = session['user_id']

    try:
        conn = get_db_connection()
        cur = conn.cursor()
        # planlanan_tarih alanını da ekliyoruz
        cur.execute(
            "INSERT INTO kargo_talepleri (district, cargo_count, weight, user_id, planlanan_tarih) VALUES (%s, %s, %s, %s, %s)",
            (district, count, weight, user_id, plan_date)
        )
        conn.commit()
        cur.close()
        conn.close()
        return jsonify({"status": "success", "message": "Talep tarihli olarak alındı."})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/get_requests_by_date', methods=['GET'])
def get_requests_by_date():
    if session.get('role') != 'admin': return jsonify({"error": "Yetkisiz"}), 403
    
    date_query = request.args.get('date') # Örn: 2025-12-27
    
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        # Kullanıcı adını da çekiyoruz (u.username)
        sql = """
            SELECT k.id, k.district, k.cargo_count, k.weight, u.username 
            FROM kargo_talepleri k
            LEFT JOIN users u ON k.user_id = u.id
            WHERE k.planlanan_tarih = %s
        """
        cur.execute(sql, (date_query,))
        rows = cur.fetchall()
        cur.close()
        conn.close()
        
        data = [{"id": r[0], "district": r[1], "count": r[2], "weight": r[3], "user": r[4]} for r in rows]
        return jsonify({"status": "success", "data": data})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route('/api/calculate', methods=['POST'])
def calculate():
    if session.get('role') != 'admin': return jsonify({"error": "Yetkisiz işlem"}), 403
    
    data = request.json
    unlimited = data.get('unlimited', False)
    
    # Yeni Parametreleri Alıyoruz (Varsayılan değerler projedeki isterler)
    fuel_cost = data.get('fuel_cost', 1)
    rental_small = data.get('rental_small', 200)
    rental_large = data.get('rental_large', 350)
    
    conn = get_db_connection()
    cur = conn.cursor()

    # (Hafıza tazeleme kodları aynı...)
    try:
        cur.execute("SELECT ad, lat, lng FROM istasyonlar")
        rows = cur.fetchall()
        DISTRICTS.clear()
        for r in rows:
            DISTRICTS[r[0]] = {"lat": r[1], "lng": r[2]}
        if "Kocaeli Universitesi" not in DISTRICTS:
            DISTRICTS["Kocaeli Universitesi"] = {"lat": 40.8222, "lng": 29.9217}
        optimizer.dm.matrix = {} 
    except Exception as e:
        print("Hafıza hatası:", e)

    # Kargoları Çek
    cur.execute("SELECT district, cargo_count, weight FROM kargolar")
    rows = cur.fetchall()
    shipments = [{"district": r[0], "count": r[1], "weight": r[2]} for r in rows]
    
    if not shipments: 
        cur.close(); conn.close()
        return jsonify({"error": "Veritabanında taşınacak kargo yok!"}), 400
    
    # 2. Algoritmayı Çalıştır (Parametreleri Gönderiyoruz)
    try:
        # BURASI GÜNCELLENDİ
        result = optimizer.solve_scenario(
            shipments, 
            unlimited_mode=unlimited,
            fuel_cost=fuel_cost,
            rental_cost_small=rental_small,
            rental_cost_large=rental_large
        )
    except Exception as e:
        cur.close(); conn.close()
        print("Algoritma hatası:", e)
        return jsonify({"error": "Algoritma Hatası: " + str(e)}), 500
    
    # (Sonuçları kaydetme kısmı aynı...)
    try:
        cur.execute("TRUNCATE TABLE seferler RESTART IDENTITY;")
        for v in result['vehicles']:
            rota_str = " -> ".join(v['route_path'])
            icerik_str = ",".join(v['route_path']) 
            cur.execute(
                "INSERT INTO seferler (arac_id, rota, toplam_km, maliyet, icerik) VALUES (%s, %s, %s, %s, %s)",
                (v['vehicle_id'], rota_str, v['total_km'], v['cost'], icerik_str)
            )
        conn.commit()
    except Exception as e:
        print("Sefer kaydetme hatası:", e)
    finally:
        cur.close()
        conn.close()

    return jsonify({"status": "success", "data": result})

@app.route('/api/get_my_cargo_route', methods=['GET'])
def get_my_cargo_route():
    if 'user_id' not in session: return jsonify({"status":"error", "message":"Giriş yapın"}), 403
    
    user_id = session['user_id']
    conn = get_db_connection()
    cur = conn.cursor()
    
    # ADIM 1: Kullanıcının BUGÜNE (veya genel) ait tüm talep ilçelerini çek
    cur.execute("SELECT DISTINCT district FROM kargo_talepleri WHERE user_id = %s", (user_id,))
    rows = cur.fetchall()
    
    if not rows:
        cur.close(); conn.close()
        return jsonify({"status": "error", "message": "Henüz kargo talebiniz yok."})
    
    user_districts = [r[0] for r in rows] # Örn: ['Gebze', 'Izmit']
    
    # ADIM 2: Seferler tablosunda bu ilçelerin geçtiği TÜM araçları bul
    # (Seferler tablosundaki 'icerik' sütununda ilçe adı geçiyor mu diye bakarız)
    cur.execute("SELECT arac_id, rota, icerik FROM seferler")
    all_seferler = cur.fetchall()
    
    my_routes = []
    
    for arac_id, rota, icerik in all_seferler:
        # Eğer kullanıcının herhangi bir ilçesi bu aracın içeriğinde varsa, bu aracı listeye ekle
        if any(district in icerik for district in user_districts):
            
            # Rotanın çizim verisini (geometry) hazırla
            rota_duraklari = rota.split(" -> ")
            segments = []
            for i in range(len(rota_duraklari)-1):
                geo = optimizer.get_route_geometry(rota_duraklari[i], rota_duraklari[i+1])
                if geo: segments.append(geo['geometry'])
            
            my_routes.append({
                "vehicle_id": arac_id,
                "route_text": rota,
                "geometry": segments
            })
    
    cur.close()
    conn.close()
    
    if my_routes:
        return jsonify({
            "status": "success",
            "routes": my_routes # Artık tek obje değil, liste dönüyor
        })
    else:
        return jsonify({"status": "wait", "message": "Talepleriniz henüz planlanmadı."})

@app.route('/api/import_requests', methods=['POST'])
def import_requests():
    date_filter = request.json.get('date') # Hangi tarihi aktaralım?
    
    if not date_filter:
        return jsonify({"status": "error", "message": "Tarih seçilmedi!"}), 400

    try:
        conn = get_db_connection()
        cur = conn.cursor()
        
        # Önce havuzu temizle (Yeni bir gün planlıyoruz)
        cur.execute("TRUNCATE TABLE kargolar RESTART IDENTITY;")
        
        # Sadece o tarihe ait talepleri havuza kopyala
        cur.execute("""
            INSERT INTO kargolar (district, cargo_count, weight) 
            SELECT district, cargo_count, weight 
            FROM kargo_talepleri 
            WHERE planlanan_tarih = %s
        """, (date_filter,))
        
        count = cur.rowcount
        conn.commit()
        cur.close()
        conn.close()
        
        if count == 0:
            return jsonify({"status": "error", "message": "Bu tarihte hiç talep yok."})
            
        return jsonify({"status": "success", "message": f"{count} adet talep işleme alındı."})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

# Diğer yardımcı endpointler
@app.route('/api/get_route_shape', methods=['GET'])
def get_route_shape():
    start, end = request.args.get('start'), request.args.get('end')
    res = optimizer.get_route_geometry(start, end)
    return jsonify({"status": "success", "data": res}) if res else (jsonify({"status":"error"}), 404)

@app.route('/api/compare_scenarios', methods=['GET'])
def compare_scenarios():
    summary = []
    
    # SCENARIOS_DATA sözlüğündeki (1, 2, 3, 4) her senaryoyu döngüye al
    for sc_id, data in SCENARIOS_DATA.items():
        # 1. Senaryodaki kargoları algoritmanın anlayacağı formata çevir
        shipments = []
        for item in data:
            shipments.append({
                "district": item['district'], 
                "count": item['count'], 
                "weight": item['weight']
            })
            
        # 2. Algoritmayı çalıştır
        # Karşılaştırma tablosunda "gerçek maliyeti" görmek için unlimited_mode=True yapıyoruz.
        # Böylece araç yetmezse kiralık araç ekleyip toplam maliyeti çıkarır.
        try:
            result = optimizer.solve_scenario(shipments, unlimited_mode=True)
            
            # 3. İstatistikleri Hesapla
            total_cargo = sum(item['count'] for item in data)
            total_weight = sum(item['weight'] for item in data)
            vehicle_count = len(result['vehicles'])
            total_cost = result['total_cost']
            
            summary.append({
                "id": sc_id,
                "total_cargo": total_cargo,
                "total_weight": total_weight,
                "vehicle_count": vehicle_count,
                "total_cost": total_cost
            })
        except Exception as e:
            print(f"Senaryo {sc_id} hesaplanırken hata: {e}")

    # Listeyi Senaryo ID'sine göre sırala (1, 2, 3...)
    summary.sort(key=lambda x: str(x['id']))
    
    return jsonify({"status": "success", "data": summary})

@app.route('/api/reset_pool', methods=['POST'])
def reset_pool():
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("TRUNCATE TABLE kargolar RESTART IDENTITY;")
        cur.execute("TRUNCATE TABLE kargo_talepleri RESTART IDENTITY;")
        cur.execute("TRUNCATE TABLE seferler RESTART IDENTITY;")
        conn.commit()
        cur.close(); conn.close()
        return jsonify({"status": "success", "message": "Sistem sıfırlandı."})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/load_scenario/<id>', methods=['POST'])
def load_scenario(id):
    from app import SCENARIOS_DATA 
    if id not in SCENARIOS_DATA: return jsonify({"status":"error"}), 400
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("TRUNCATE TABLE kargolar RESTART IDENTITY;")
        for item in SCENARIOS_DATA[id]:
            cur.execute("INSERT INTO kargolar (district, cargo_count, weight) VALUES (%s, %s, %s)",
                        (item['district'], item['count'], item['weight']))
        conn.commit()
        cur.close(); conn.close()
        return jsonify({"status":"success", "message": f"Senaryo {id} yüklendi."})
    except Exception as e:
        return jsonify({"status":"error", "message": str(e)}), 500

SCENARIOS_DATA = {
    "1": [
        {"district": "Basiskele", "count": 10, "weight": 120},
        {"district": "Cayirova", "count": 8, "weight": 80},
        {"district": "Darica", "count": 15, "weight": 200},
        {"district": "Derince", "count": 10, "weight": 150},
        {"district": "Dilovasi", "count": 12, "weight": 180},
        {"district": "Gebze", "count": 5, "weight": 70},
        {"district": "Golcuk", "count": 7, "weight": 90},
        {"district": "Kandira", "count": 6, "weight": 60},
        {"district": "Karamursel", "count": 9, "weight": 110},
        {"district": "Kartepe", "count": 11, "weight": 130},
        {"district": "Korfez", "count": 6, "weight": 75},
        {"district": "Izmit", "count": 14, "weight": 160}
    ],
    "2": [
        {"district": "Basiskele", "count": 40, "weight": 200},
        {"district": "Cayirova", "count": 35, "weight": 175},
        {"district": "Darica", "count": 10, "weight": 150},
        {"district": "Derince", "count": 5, "weight": 100},
        {"district": "Gebze", "count": 8, "weight": 120},
        {"district": "Izmit", "count": 20, "weight": 160}
    ],
    "3": [
        {"district": "Cayirova", "count": 3, "weight": 700},
        {"district": "Dilovasi", "count": 4, "weight": 800},
        {"district": "Gebze", "count": 5, "weight": 900},
        {"district": "Izmit", "count": 5, "weight": 300}
    ],
    "4": [
        {"district": "Basiskele", "count": 30, "weight": 300},
        {"district": "Golcuk", "count": 15, "weight": 220},
        {"district": "Kandira", "count": 5, "weight": 250},
        {"district": "Karamursel", "count": 20, "weight": 180},
        {"district": "Kartepe", "count": 10, "weight": 200},
        {"district": "Korfez", "count": 8, "weight": 400}
    ]
}

if __name__ == '__main__':
    # PORT 5001 - OSRM ile ÇAKIŞMAMASI İÇİN
    app.run(debug=True, port=5001)