import psycopg2

# Veritabanı Bilgileri
DB_HOST = "localhost"
DB_NAME = "postgres"
DB_USER = "postgres"
DB_PASS = "123"

def add_date_column():
    try:
        conn = psycopg2.connect(host=DB_HOST, database=DB_NAME, user=DB_USER, password=DB_PASS)
        conn.autocommit = True
        cur = conn.cursor()
        
        print("Tablo güncelleniyor...")
        
        # Eğer sütun yoksa ekle
        try:
            cur.execute("ALTER TABLE kargo_talepleri ADD COLUMN planlanan_tarih DATE;")
            print("✅ 'planlanan_tarih' sütunu başarıyla eklendi.")
        except psycopg2.errors.DuplicateColumn:
            print("ℹ️ Sütun zaten var, işlem yapılmadı.")
            
        cur.close()
        conn.close()
    except Exception as e:
        print("❌ Hata:", e)

if __name__ == "__main__":
    add_date_column()