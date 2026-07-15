import psycopg2

DB_HOST = "localhost"
DB_NAME = "postgres"
DB_USER = "postgres"
DB_PASS = "123"

def update_db():
    conn = psycopg2.connect(host=DB_HOST, database=DB_NAME, user=DB_USER, password=DB_PASS)
    conn.autocommit = True
    cur = conn.cursor()
    
    print("Veritabanı güncelleniyor...")

    # 1. Users tablosu oluştur
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id SERIAL PRIMARY KEY,
            username VARCHAR(50) UNIQUE NOT NULL,
            password VARCHAR(50) NOT NULL,
            role VARCHAR(20) DEFAULT 'user' 
        );
    """)

    # 2. Örnek Kullanıcılar Ekle (Test için)
    # Şifreleri düz metin tutuyoruz (Proje olduğu için karmaşıklığa gerek yok)
    users = [
        ('admin', '123', 'admin'),
        ('ahmet', '123', 'user'),
        ('mehmet', '123', 'user')
    ]
    
    for u, p, r in users:
        cur.execute("INSERT INTO users (username, password, role) VALUES (%s, %s, %s) ON CONFLICT (username) DO NOTHING", (u, p, r))

    # 3. Kargo Talepleri tablosuna user_id sütunu ekle
    # Eğer daha önce oluşturduysan hata vermemesi için kontrol ediyoruz
    try:
        cur.execute("ALTER TABLE kargo_talepleri ADD COLUMN user_id INT;")
    except:
        print("user_id sütunu zaten var, geçiliyor.")

    # 4. Seferler tablosuna 'arac_icerigi' ekleyelim ki hangi ilçeler var kolay bulalım
    try:
        cur.execute("ALTER TABLE seferler ADD COLUMN icerik TEXT;")
    except:
        print("icerik sütunu zaten var.")

    print("Güncelleme bitti! Kullanıcılar: admin/123, ahmet/123, mehmet/123")
    conn.close()

if __name__ == "__main__":
    update_db()