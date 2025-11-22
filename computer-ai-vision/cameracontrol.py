import serial
import time
import keyboard

# Seri port ayarları
SERIAL_PORT = "COM18"
BAUDRATE = 9600
DEFAULT_DURATION_MS = 100  # Varsayılan hareket süresi (ms)

def send_command(ser, direction, duration_ms):
    """
    Seri porta yön komutu gönderir ve belirtilen süre bekler.
    
    Args:
        ser: Seri port nesnesi
        direction: Yön (1=sol, 2=sağ, 3=yukarı, 4=aşağı)
        duration_ms: Bekleme süresi (milisaniye)
    """
    if ser is None or not ser.is_open:
        print("Seri port açık değil!")
        return False
    
    try:
        # Yön değerini string olarak gönder
        command = str(direction)
        ser.write(command.encode())
        print(f"Komut gönderildi: {command} (Yön: {get_direction_name(direction)})")
        
        # Belirtilen süre kadar bekle
        time.sleep(duration_ms / 1000.0)
        print(f"Bekleme tamamlandı: {duration_ms} ms")
        return True
    except Exception as e:
        print(f"Hata: {e}")
        return False

def get_direction_name(direction):
    """Yön numarasını isme çevirir"""
    directions = {
        1: "Sol",
        2: "Sağ",
        3: "Yukarı",
        4: "Aşağı"
    }
    return directions.get(direction, "Bilinmeyen")

def test_serial_connection():
    """Seri port bağlantısını test eder"""
    try:
        ser = serial.Serial(SERIAL_PORT, BAUDRATE, timeout=1)
        print(f"Seri port bağlantısı başarılı: {SERIAL_PORT} @ {BAUDRATE} baud")
        return ser
    except serial.SerialException as e:
        print(f"Seri port açılamadı: {e}")
        print(f"Lütfen {SERIAL_PORT} portunun bağlı olduğundan emin olun.")
        return None
    except Exception as e:
        print(f"Beklenmeyen hata: {e}")
        return None

def main():
    """Ana test fonksiyonu"""
    print("=" * 50)
    print("Kamera Kontrol Mekanizması Test Programı")
    print("=" * 50)
    print(f"Seri Port: {SERIAL_PORT}")
    print(f"Baudrate: {BAUDRATE}")
    print()
    
    # Seri port bağlantısını aç
    ser = test_serial_connection()
    if ser is None:
        return
    
    print("\nKlavye kontrolleri aktif:")
    print("  Sol Ok / A -> Sol")
    print("  Sağ Ok / D -> Sağ")
    print("  Yukarı Ok / W -> Yukarı")
    print("  Aşağı Ok / S -> Aşağı")
    print("  ESC / Q -> Çıkış")
    print("  T -> Otomatik test")
    print("\nKlavye kontrollerini kullanabilirsiniz...")
    print("-" * 50)
    
    running = True
    
    def move_left(_):
        """Sol hareket"""
        send_command(ser, 1, DEFAULT_DURATION_MS)
    
    def move_right(_):
        """Sağ hareket"""
        send_command(ser, 2, DEFAULT_DURATION_MS)
    
    def move_up(_):
        """Yukarı hareket"""
        send_command(ser, 3, DEFAULT_DURATION_MS)
    
    def move_down(_):
        """Aşağı hareket"""
        send_command(ser, 4, DEFAULT_DURATION_MS)
    
    def exit_program(_):
        """Programı kapat"""
        nonlocal running
        running = False
        print("\nÇıkılıyor...")
    
    def run_test(_):
        """Otomatik test fonksiyonu"""
        print("\nOtomatik test başlıyor...")
        test_sequence = [
            (1, 100),  # Sol
            (2, 100),  # Sağ
            (3, 100),  # Yukarı
            (4, 100),  # Aşağı
        ]
        
        for direction, duration in test_sequence:
            print(f"\nTest: {get_direction_name(direction)} ({duration}ms)")
            send_command(ser, direction, duration)
            time.sleep(0.5)  # Komutlar arası bekleme
        
        print("\nOtomatik test tamamlandı!")
    
    # Klavye event handler'ları
    keyboard.on_press_key('left', move_left)
    keyboard.on_press_key('a', move_left)
    keyboard.on_press_key('right', move_right)
    keyboard.on_press_key('d', move_right)
    keyboard.on_press_key('up', move_up)
    keyboard.on_press_key('w', move_up)
    keyboard.on_press_key('down', move_down)
    keyboard.on_press_key('s', move_down)
    keyboard.on_press_key('esc', exit_program)
    keyboard.on_press_key('q', exit_program)
    keyboard.on_press_key('t', run_test)
    
    try:
        print("\nProgram çalışıyor... (ESC veya Q ile çıkış)")
        while running:
            time.sleep(0.1)  # CPU kullanımını azalt
    
    except KeyboardInterrupt:
        print("\n\nProgram kullanıcı tarafından durduruldu.")
    finally:
        keyboard.unhook_all()
        if ser and ser.is_open:
            ser.close()
            print("Seri port kapatıldı.")
        print("Program sonlandı.")

if __name__ == "__main__":
    main()
