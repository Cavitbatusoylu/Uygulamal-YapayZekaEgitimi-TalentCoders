import cv2
import time
import serial
import keyboard

# Kamera ayarları
CAM_INDEX = 0  # 0 = varsayılan webcam
DETECT_EVERY_N_FRAMES = 5  # Her N frame'de yeniden tespit yapılacak
SCALE_FACTOR = 1.1
MIN_NEIGHBORS = 5
MIN_SIZE = (60, 60)  # minimum yüz boyutu

# Seri port ayarları
SERIAL_PORT = "COM18"
BAUDRATE = 9600
DEFAULT_DURATION_MS = 100  # Varsayılan hareket süresi (ms)

# Otomatik takip ayarları
CENTER_THRESHOLD = 50  # Piksel cinsinden merkez toleransı
MOVE_DELAY = 0.3  # Hareket komutları arası minimum bekleme süresi (saniye)
AUTO_TRACKING_ENABLED = True  # Otomatik takibi aç/kapa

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

def calculate_face_center(face_box):
    """Yüz kutusunun merkez noktasını hesaplar"""
    x, y, w, h = face_box
    center_x = x + w // 2
    center_y = y + h // 2
    return center_x, center_y

def should_move_camera(face_center, frame_center, threshold):
    """
    Kameranın hareket ettirilmesi gerekip gerekmediğini kontrol eder.
    
    Returns:
        (should_move, direction): (hareket gerekli mi, yön)
    """
    fx, fy = face_center
    cx, cy = frame_center
    
    dx = fx - cx  # X eksenindeki fark
    dy = fy - cy  # Y eksenindeki fark
    
    # Yatay hareket kontrolü
    if abs(dx) > threshold:
        if dx > 0:
            return True, 2  # Sağa git (yüz sağda)
        else:
            return True, 1  # Sola git (yüz solda)
    
    # Dikey hareket kontrolü
    if abs(dy) > threshold:
        if dy > 0:
            return True, 4  # Aşağı git (yüz aşağıda)
        else:
            return True, 3  # Yukarı git (yüz yukarıda)
    
    return False, 0  # Hareket gerekmiyor

def main():
    # Hazır cascade (OpenCV ile geliyor)
    face_cascade = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )
    if face_cascade.empty():
        print("Haar cascade yüklenmedi. OpenCV kurulumu kontrol edin.")
        return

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
    last_detection_time = 0
    last_move_time = 0
    auto_tracking = AUTO_TRACKING_ENABLED
    
    print("Kamera açıldı. Yüz tespiti bekleniyor...")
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
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            frame_h, frame_w = frame.shape[:2]
            frame_center = (frame_w // 2, frame_h // 2)
            
            # Frame merkezini çiz
            cv2.circle(frame, frame_center, 5, (255, 0, 255), -1)
            cv2.circle(frame, frame_center, CENTER_THRESHOLD, (255, 0, 255), 1)
            
            need_detection = False
            
            # Yüz tespiti gerekip gerekmediğini belirle
            if not tracking:
                need_detection = True
            elif frame_count % DETECT_EVERY_N_FRAMES == 0:
                need_detection = True
            else:
                need_detection = False
            
            # Yüz tespiti yap
            if need_detection:
                faces = face_cascade.detectMultiScale(
                    gray, scaleFactor=SCALE_FACTOR,
                    minNeighbors=MIN_NEIGHBORS, minSize=MIN_SIZE
                )
                
                if len(faces) > 0:
                    # En büyük yüzü seç (alan hesabına göre)
                    faces = sorted(faces, key=lambda f: f[2] * f[3], reverse=True)
                    (x, y, w, h) = faces[0]
                    tracker = create_tracker()
                    success_init = tracker.init(frame, (x, y, w, h))
                    
                    if success_init:
                        tracking = True
                        track_start_time = time.time()
                        last_detection_time = time.time()
                        cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
                        cv2.putText(frame, "Yuz bulundu - Takip basladi", (10, 30), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                    else:
                        tracking = False
                        cv2.putText(frame, "Tracker baslatilamadi", (10, 30), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                elif tracking:
                    # Yüz kayboldu ama tracking hala aktif
                    cv2.putText(frame, "Yuz kayboldu - Araniyor...", (10, 30), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 165, 255), 2)
                else:
                    # Hiç yüz yok ve tracking de yok
                    cv2.putText(frame, "Yuz araniyor...", (10, 30), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)
            
            # Tracking yapılıyorsa güncelle
            if tracking and tracker is not None:
                success, box = tracker.update(frame)
                
                if success:
                    (x2, y2, w2, h2) = [int(v) for v in box]
                    
                    # Çerçeve sınırlarını kontrol et
                    if x2 >= 0 and y2 >= 0 and (x2 + w2) <= frame_w and (y2 + h2) <= frame_h:
                        cv2.rectangle(frame, (x2, y2), (x2 + w2, y2 + h2), (0, 255, 0), 2)
                        
                        # Yüz merkezini hesapla ve çiz
                        face_center = calculate_face_center((x2, y2, w2, h2))
                        cv2.circle(frame, face_center, 5, (0, 255, 0), -1)
                        
                        # Otomatik kamera kontrolü
                        if auto_tracking and ser and ser.is_open:
                            current_time = time.time()
                            if current_time - last_move_time >= MOVE_DELAY:
                                should_move, direction = should_move_camera(
                                    face_center, frame_center, CENTER_THRESHOLD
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
                        cv2.putText(frame, "Yuz cerceve disina cikti", (10, 30), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                else:
                    # Tracking başarısız
                    tracking = False
                    cv2.putText(frame, "Takip kaybedildi - Yeniden tespit ediliyor", (10, 30), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
            
            # Frame sayısını göster
            cv2.putText(frame, f"Frame: {frame_count}", (10, frame.shape[0] - 20), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            
            cv2.imshow("Yuz Takibi + Otomatik Kamera Kontrolu", frame)
            
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                print("Cikis isteniyor...")
                break
            elif key == ord('r'):
                # Manuel reset - tracking'i sıfırla
                tracking = False
                tracker = None
                print("Tracking sifirlandi.")
            elif key == ord('s'):
                # Ekran görüntüsü kaydet
                filename = f"screenshot_{int(time.time())}.jpg"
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

import cv2
import time
import serial
import keyboard

# Kamera ayarları
CAM_INDEX = 0  # 0 = varsayılan webcam
DETECT_EVERY_N_FRAMES = 5  # Her N frame'de yeniden tespit yapılacak
SCALE_FACTOR = 1.1
MIN_NEIGHBORS = 5
MIN_SIZE = (60, 60)  # minimum yüz boyutu

# Seri port ayarları
SERIAL_PORT = "COM18"
BAUDRATE = 9600
DEFAULT_DURATION_MS = 100  # Varsayılan hareket süresi (ms)

# Otomatik takip ayarları
CENTER_THRESHOLD = 50  # Piksel cinsinden merkez toleransı
MOVE_DELAY = 0.3  # Hareket komutları arası minimum bekleme süresi (saniye)
AUTO_TRACKING_ENABLED = True  # Otomatik takibi aç/kapa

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

def calculate_face_center(face_box):
    """Yüz kutusunun merkez noktasını hesaplar"""
    x, y, w, h = face_box
    center_x = x + w // 2
    center_y = y + h // 2
    return center_x, center_y

def should_move_camera(face_center, frame_center, threshold):
    """
    Kameranın hareket ettirilmesi gerekip gerekmediğini kontrol eder.
    
    Returns:
        (should_move, direction): (hareket gerekli mi, yön)
    """
    fx, fy = face_center
    cx, cy = frame_center
    
    dx = fx - cx  # X eksenindeki fark
    dy = fy - cy  # Y eksenindeki fark
    
    # Yatay hareket kontrolü
    if abs(dx) > threshold:
        if dx > 0:
            return True, 2  # Sağa git (yüz sağda)
        else:
            return True, 1  # Sola git (yüz solda)
    
    # Dikey hareket kontrolü
    if abs(dy) > threshold:
        if dy > 0:
            return True, 4  # Aşağı git (yüz aşağıda)
        else:
            return True, 3  # Yukarı git (yüz yukarıda)
    
    return False, 0  # Hareket gerekmiyor

def main():
    # Hazır cascade (OpenCV ile geliyor)
    face_cascade = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )
    if face_cascade.empty():
        print("Haar cascade yüklenmedi. OpenCV kurulumu kontrol edin.")
        return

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
    last_detection_time = 0
    last_move_time = 0
    auto_tracking = AUTO_TRACKING_ENABLED
    
    print("Kamera açıldı. Yüz tespiti bekleniyor...")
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
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            frame_h, frame_w = frame.shape[:2]
            frame_center = (frame_w // 2, frame_h // 2)
            
            # Frame merkezini çiz
            cv2.circle(frame, frame_center, 5, (255, 0, 255), -1)
            cv2.circle(frame, frame_center, CENTER_THRESHOLD, (255, 0, 255), 1)
            
            need_detection = False
            
            # Yüz tespiti gerekip gerekmediğini belirle
            if not tracking:
                need_detection = True
            elif frame_count % DETECT_EVERY_N_FRAMES == 0:
                need_detection = True
            else:
                need_detection = False
            
            # Yüz tespiti yap
            if need_detection:
                faces = face_cascade.detectMultiScale(
                    gray, scaleFactor=SCALE_FACTOR,
                    minNeighbors=MIN_NEIGHBORS, minSize=MIN_SIZE
                )
                
                if len(faces) > 0:
                    # En büyük yüzü seç (alan hesabına göre)
                    faces = sorted(faces, key=lambda f: f[2] * f[3], reverse=True)
                    (x, y, w, h) = faces[0]
                    tracker = create_tracker()
                    success_init = tracker.init(frame, (x, y, w, h))
                    
                    if success_init:
                        tracking = True
                        track_start_time = time.time()
                        last_detection_time = time.time()
                        cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
                        cv2.putText(frame, "Yuz bulundu - Takip basladi", (10, 30), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                    else:
                        tracking = False
                        cv2.putText(frame, "Tracker baslatilamadi", (10, 30), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                elif tracking:
                    # Yüz kayboldu ama tracking hala aktif
                    cv2.putText(frame, "Yuz kayboldu - Araniyor...", (10, 30), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 165, 255), 2)
                else:
                    # Hiç yüz yok ve tracking de yok
                    cv2.putText(frame, "Yuz araniyor...", (10, 30), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)
            
            # Tracking yapılıyorsa güncelle
            if tracking and tracker is not None:
                success, box = tracker.update(frame)
                
                if success:
                    (x2, y2, w2, h2) = [int(v) for v in box]
                    
                    # Çerçeve sınırlarını kontrol et
                    if x2 >= 0 and y2 >= 0 and (x2 + w2) <= frame_w and (y2 + h2) <= frame_h:
                        cv2.rectangle(frame, (x2, y2), (x2 + w2, y2 + h2), (0, 255, 0), 2)
                        
                        # Yüz merkezini hesapla ve çiz
                        face_center = calculate_face_center((x2, y2, w2, h2))
                        cv2.circle(frame, face_center, 5, (0, 255, 0), -1)
                        
                        # Otomatik kamera kontrolü
                        if auto_tracking and ser and ser.is_open:
                            current_time = time.time()
                            if current_time - last_move_time >= MOVE_DELAY:
                                should_move, direction = should_move_camera(
                                    face_center, frame_center, CENTER_THRESHOLD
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
                        cv2.putText(frame, "Yuz cerceve disina cikti", (10, 30), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                else:
                    # Tracking başarısız
                    tracking = False
                    cv2.putText(frame, "Takip kaybedildi - Yeniden tespit ediliyor", (10, 30), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
            
            # Frame sayısını göster
            cv2.putText(frame, f"Frame: {frame_count}", (10, frame.shape[0] - 20), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            
            cv2.imshow("Yuz Takibi + Otomatik Kamera Kontrolu", frame)
            
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                print("Cikis isteniyor...")
                break
            elif key == ord('r'):
                # Manuel reset - tracking'i sıfırla
                tracking = False
                tracker = None
                print("Tracking sifirlandi.")
            elif key == ord('s'):
                # Ekran görüntüsü kaydet
                filename = f"screenshot_{int(time.time())}.jpg"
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

