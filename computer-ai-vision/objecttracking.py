import cv2
import time
import serial
import keyboard

# Kamera ayarları
CAM_INDEX = 0  # 0 = varsayılan webcam

# Seri port ayarları
SERIAL_PORT = "COM18"
BAUDRATE = 9600
DEFAULT_DURATION_MS = 100  # Varsayılan hareket süresi (ms)

# Otomatik takip ayarları
CENTER_THRESHOLD = 50  # Piksel cinsinden merkez toleransı
MOVE_DELAY = 0.3  # Hareket komutları arası minimum bekleme süresi (saniye)
AUTO_TRACKING_ENABLED = True  # Otomatik takibi aç/kapa

# Fare ile seçim için değişkenler
selecting = False
start_point = None
end_point = None
selection_box = None

def create_tracker():
    # OpenCV sürümüne göre farklı trackerlar olabilir
    # CSRT iyi doğruluk, biraz daha yavaş; KCF daha hızlı ama az daha hatalı olabilir
    return cv2.TrackerCSRT_create()

def send_command(ser, direction, duration_ms):
    """
    Seri porta yön komutu gönderir ve belirtilen süre bekler.
    
    Args:
        ser: Seri port nesnesi
        direction: Yön (1=sol, 2=sağ, 3=yukarı, 4=aşağı)
        duration_ms: Bekleme süresi (milisaniye)
    """
    if ser is None or not ser.is_open:
        return False
    
    try:
        command = str(direction)
        ser.write(command.encode())
        time.sleep(duration_ms / 1000.0)
        return True
    except Exception as e:
        print(f"Seri port hatası: {e}")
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

def calculate_object_center(object_box):
    """Nesne kutusunun merkez noktasını hesaplar"""
    x, y, w, h = object_box
    center_x = x + w // 2
    center_y = y + h // 2
    return center_x, center_y

def should_move_camera(object_center, frame_center, threshold):
    """
    Kameranın hareket ettirilmesi gerekip gerekmediğini kontrol eder.
    
    Returns:
        (should_move, direction): (hareket gerekli mi, yön)
    """
    ox, oy = object_center
    cx, cy = frame_center
    
    dx = ox - cx  # X eksenindeki fark
    dy = oy - cy  # Y eksenindeki fark
    
    # Yatay hareket kontrolü
    if abs(dx) > threshold:
        if dx > 0:
            return True, 2  # Sağa git (nesne sağda)
        else:
            return True, 1  # Sola git (nesne solda)
    
    # Dikey hareket kontrolü
    if abs(dy) > threshold:
        if dy > 0:
            return True, 4  # Aşağı git (nesne aşağıda)
        else:
            return True, 3  # Yukarı git (nesne yukarıda)
    
    return False, 0  # Hareket gerekmiyor

def mouse_callback(event, x, y, flags, param):
    """Fare olaylarını işler - nesne seçimi için"""
    global selecting, start_point, end_point, selection_box
    
    if event == cv2.EVENT_LBUTTONDOWN:
        selecting = True
        start_point = (x, y)
        end_point = (x, y)
    
    elif event == cv2.EVENT_MOUSEMOVE:
        if selecting:
            end_point = (x, y)
    
    elif event == cv2.EVENT_LBUTTONUP:
        selecting = False
        if start_point and end_point:
            # Seçim kutusunu düzelt (sol üst ve sağ alt köşeler)
            x1 = min(start_point[0], end_point[0])
            y1 = min(start_point[1], end_point[1])
            x2 = max(start_point[0], end_point[0])
            y2 = max(start_point[1], end_point[1])
            
            # Minimum boyut kontrolü
            if abs(x2 - x1) > 10 and abs(y2 - y1) > 10:
                selection_box = (x1, y1, x2 - x1, y2 - y1)
                print(f"Nesne seçildi: ({x1}, {y1}, {x2-x1}, {y2-y1})")

def main():
    # Seri port bağlantısını aç
    ser = test_serial_connection()
    if ser is None:
        print("Uyarı: Seri port bağlantısı yok. Otomatik takip çalışmayacak.")
        ser = None

    cap = cv2.VideoCapture(CAM_INDEX)
    if not cap.isOpened():
        print("Kameraya erişilemedi. CAM_INDEX kontrol edin.")
        if ser:
            ser.close()
        return
    
    tracker = None
    tracking = False
    track_start_time = 0
    frame_count = 0
    last_move_time = 0
    auto_tracking = AUTO_TRACKING_ENABLED
    
    # Pencere oluştur ve fare callback'i ayarla
    window_name = "Nesne Takibi + Otomatik Kamera Kontrolu"
    cv2.namedWindow(window_name)
    cv2.setMouseCallback(window_name, mouse_callback)
    
    print("Kamera açıldı.")
    print("Nesne seçmek için fare ile bir bölge seçin (sol tık + sürükle).")
    print("Çıkmak için 'q' tuşuna basın.")
    print("'r' tuşu ile tracking'i sıfırlayabilir, 's' tuşu ile ekran görüntüsü alabilirsiniz.")
    print("'a' tuşu ile otomatik takibi açıp/kapatabilirsiniz.")
    if ser:
        print("Klavye kontrolleri: Sol Ok/A, Sağ Ok/D, Yukarı Ok/W, Aşağı Ok/S")
    
    running = True
    
    def toggle_auto_tracking(_):
        """Otomatik takibi aç/kapa"""
        nonlocal auto_tracking
        auto_tracking = not auto_tracking
        status = "AÇIK" if auto_tracking else "KAPALI"
        print(f"Otomatik takip: {status}")
    
    def exit_program(_):
        """Programı kapat"""
        nonlocal running
        running = False
        print("\nÇıkılıyor...")
    
    # Klavye kontrolleri (sadece seri port varsa)
    if ser:
        keyboard.on_press_key('a', toggle_auto_tracking)
        keyboard.on_press_key('esc', exit_program)
        keyboard.on_press_key('q', exit_program)
    
    try:
        while running:
            ret, frame = cap.read()
            if not ret:
                print("Kamera görüntüsü alınamadı.")
                break
            
            frame_count += 1
            frame_h, frame_w = frame.shape[:2]
            frame_center = (frame_w // 2, frame_h // 2)
            
            # Frame merkezini çiz
            cv2.circle(frame, frame_center, 5, (255, 0, 255), -1)
            cv2.circle(frame, frame_center, CENTER_THRESHOLD, (255, 0, 255), 1)
            
            # Seçim kutusunu çiz (eğer seçim yapılıyorsa)
            if selecting and start_point and end_point:
                cv2.rectangle(frame, start_point, end_point, (0, 255, 255), 2)
                cv2.putText(frame, "Nesne seciliyor...", (10, 30), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            
            # Yeni nesne seçildi mi kontrol et
            if selection_box is not None and not tracking:
                x, y, w, h = selection_box
                tracker = create_tracker()
                success_init = tracker.init(frame, (x, y, w, h))
                
                if success_init:
                    tracking = True
                    track_start_time = time.time()
                    cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
                    cv2.putText(frame, "Nesne secildi - Takip basladi", (10, 30), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                    selection_box = None  # Seçimi temizle
                else:
                    cv2.putText(frame, "Tracker baslatilamadi", (10, 30), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                    selection_box = None
            
            # Tracking yapılıyorsa güncelle
            if tracking and tracker is not None:
                success, box = tracker.update(frame)
                
                if success:
                    (x2, y2, w2, h2) = [int(v) for v in box]
                    
                    # Çerçeve sınırlarını kontrol et
                    if x2 >= 0 and y2 >= 0 and (x2 + w2) <= frame_w and (y2 + h2) <= frame_h:
                        cv2.rectangle(frame, (x2, y2), (x2 + w2, y2 + h2), (0, 255, 0), 2)
                        
                        # Nesne merkezini hesapla ve çiz
                        object_center = calculate_object_center((x2, y2, w2, h2))
                        cv2.circle(frame, object_center, 5, (0, 255, 0), -1)
                        
                        # Merkez çizgisi çiz
                        cv2.line(frame, frame_center, object_center, (255, 255, 0), 1)
                        
                        # Otomatik kamera kontrolü
                        if auto_tracking and ser and ser.is_open:
                            current_time = time.time()
                            if current_time - last_move_time >= MOVE_DELAY:
                                should_move, direction = should_move_camera(
                                    object_center, frame_center, CENTER_THRESHOLD
                                )
                                
                                if should_move:
                                    send_command(ser, direction, DEFAULT_DURATION_MS)
                                    last_move_time = current_time
                                    cv2.putText(frame, f"Kamera: {get_direction_name(direction)}", 
                                               (10, 90), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
                        
                        cv2.putText(frame, "Tracking Aktif", (10, 30), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                        elapsed = time.time() - track_start_time
                        cv2.putText(frame, f"Takip suresi: {elapsed:.1f} sn", (10, 60), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                        
                        # Otomatik takip durumu
                        if ser:
                            auto_status = "AÇIK" if auto_tracking else "KAPALI"
                            cv2.putText(frame, f"Otomatik Takip: {auto_status}", 
                                       (10, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
                    else:
                        # Çerçeve dışına çıktı
                        tracking = False
                        tracker = None
                        cv2.putText(frame, "Nesne cerceve disina cikti", (10, 30), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                else:
                    # Tracking başarısız
                    tracking = False
                    tracker = None
                    cv2.putText(frame, "Takip kaybedildi - Yeni nesne secin", (10, 30), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
            else:
                # Nesne seçilmemiş
                if not selecting:
                    cv2.putText(frame, "Fare ile nesne secin (sol tik + surukle)", (10, 30), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)
            
            # Frame sayısını göster
            cv2.putText(frame, f"Frame: {frame_count}", (10, frame.shape[0] - 20), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            
            cv2.imshow(window_name, frame)
            
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                print("Cikis isteniyor...")
                break
            elif key == ord('r'):
                # Manuel reset - tracking'i sıfırla
                tracking = False
                tracker = None
                selection_box = None
                print("Tracking sifirlandi. Yeni nesne secin.")
            elif key == ord('s'):
                # Ekran görüntüsü kaydet
                filename = f"object_screenshot_{int(time.time())}.jpg"
                cv2.imwrite(filename, frame)
                print(f"Ekran goruntusu kaydedildi: {filename}")
            elif key == ord('a'):
                toggle_auto_tracking(None)
    
    except KeyboardInterrupt:
        print("\n\nProgram kullanıcı tarafından durduruldu.")
    finally:
        keyboard.unhook_all()
        cap.release()
        cv2.destroyAllWindows()
        if ser and ser.is_open:
            ser.close()
            print("Seri port kapatıldı.")
        print("Program kapatildi.")

if __name__ == "__main__":
    main()

