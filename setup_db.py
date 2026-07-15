import psycopg2

# app.py'deki ayarların aynısı
DB_HOST = "localhost"
DB_NAME = "postgres"
DB_USER = "postgres"
DB_PASS = "123"

# Varsayılan Kocaeli İlçeleri
INITIAL_DISTRICTS = [
    ("Basiskele", 40.7123, 29.9326),
    ("Cayirova", 40.8175, 29.3739),
    ("Darica", 40.7739, 29.4003),
    ("Derince", 40.7561, 29.8306),
    ("Dilovasi", 40.7875, 29.5461),
    ("Gebze", 40.8028, 29.4307),
    ("Golcuk", 40.7169, 29.8214),
    ("Izmit", 40.7654, 29.9408),
    ("Kandira", 41.0700, 30.1506),
    ("Karamursel", 40.6919, 29.6167),
    ("Kartepe", 40.7533, 30.0211),
    ("Korfez", 40.7719, 29.7369)
]

def create_tables():
    try:
        conn = psycopg2.connect(host=DB_HOST, database=DB_NAME, user=DB_USER, password=DB_PASS)
        conn.autocommit = True
        cur = conn.cursor()
        
        print("Veritabanına bağlanıldı.")
        
        # --- HATA ÇÖZÜMÜ: ŞEMA OLUŞTURMA VE SEÇME ---
        # "no schema has been selected" hatası için public şemasını garantiye alıyoruz
        print("Şema (Schema) kontrol ediliyor...")
        cur.execute("CREATE SCHEMA IF NOT EXISTS public;")
        cur.execute("SET search_path TO public;")
        cur.execute("GRANT ALL ON SCHEMA public TO postgres;")
        cur.execute("GRANT ALL ON SCHEMA public TO public;")
        # -----------------------------------------------

        print("Tablolar oluşturuluyor...")

        # 1. İstasyonlar Tablosu
        cur.execute("""
            CREATE TABLE IF NOT EXISTS istasyonlar (
                id SERIAL PRIMARY KEY,
                ad VARCHAR(50) UNIQUE NOT NULL,
                lat FLOAT NOT NULL,
                lng FLOAT NOT NULL
            );
        """)

        # 2. Kargo Talepleri (Kullanıcıdan gelen ham veri)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS kargo_talepleri (
                id SERIAL PRIMARY KEY,
                district VARCHAR(50) NOT NULL,
                cargo_count INT NOT NULL,
                weight FLOAT NOT NULL,
                tarih TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # 3. Kargolar (O gün işlenecek havuz)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS kargolar (
                id SERIAL PRIMARY KEY,
                district VARCHAR(50) NOT NULL,
                cargo_count INT NOT NULL,
                weight FLOAT NOT NULL
            );
        """)

        # 4. Seferler (Raporlama için geçmiş seferler)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS seferler (
                id SERIAL PRIMARY KEY,
                arac_id VARCHAR(50),
                rota TEXT,
                toplam_km FLOAT,
                maliyet FLOAT,
                tarih TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        
        print("Tablolar başarıyla oluşturuldu.")

        # İlçeleri Ekle (Eğer yoksa)
        print("Varsayılan ilçeler kontrol ediliyor...")
        for name, lat, lng in INITIAL_DISTRICTS:
            try:
                cur.execute(
                    "INSERT INTO istasyonlar (ad, lat, lng) VALUES (%s, %s, %s) ON CONFLICT (ad) DO NOTHING",
                    (name, lat, lng)
                )
            except Exception as e:
                print(f"Hata ({name}): {e}")
        
        print("İşlem tamamlandı! Artık app.py dosyasını çalıştırabilirsin.")
        
        cur.close()
        conn.close()

    except Exception as e:
        print("\n--- HATA ---")
        print(f"PostgreSQL Hatası: {e}")
        print("Detay: Hâlâ hata alıyorsan pgAdmin'den 'postgres' veritabanına sağ tıkla -> Query Tool aç -> 'CREATE SCHEMA public;' yazıp çalıştır.")

if __name__ == "__main__":
    create_tables()