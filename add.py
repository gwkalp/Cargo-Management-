import psycopg2

# Veritabanı Bilgileri
DB_HOST = "localhost"
DB_NAME = "postgres"
DB_USER = "postgres"
DB_PASS = "123"

def fix_db():
    try:
        conn = psycopg2.connect(host=DB_HOST, database=DB_NAME, user=DB_USER, password=DB_PASS)
        conn.autocommit = True
        cur = conn.cursor()
        
        print("Veritabanı kontrol ediliyor...")

        # Kocaeli Üniversitesi (Umuttepe) Koordinatları
        uni_name = "Kocaeli Universitesi"
        uni_lat = 40.8222
        uni_lng = 29.9217

        # Varsa hiçbir şey yapma, yoksa ekle (ON CONFLICT DO NOTHING)
        cur.execute("""
            INSERT INTO istasyonlar (ad, lat, lng) 
            VALUES (%s, %s, %s)
            ON CONFLICT (ad) DO NOTHING;
        """, (uni_name, uni_lat, uni_lng))
        
        print(f"✅ BAŞARILI: '{uni_name}' istasyonu veritabanına eklendi.")
        
        cur.close()
        conn.close()
    except Exception as e:
        print("❌ HATA:", e)

if __name__ == "__main__":
    fix_db()