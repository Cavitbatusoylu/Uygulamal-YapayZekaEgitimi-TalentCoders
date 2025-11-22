import cv2
import time

CAM_INDEX = 0 # 0 = varsayılan webcam, değiştirin isterseniz 
DETECT_EVERY_N_FRAMES = 5 # Her N frame2de yeniden tespit yapılacak (tracker başarısızsa anında tespit edilir)
SCALE_FACTOR = 1.1
MIN_NEIGHBORS = 5
MIN_SIZE = (60,60) # minimum yüz boyutu

def create_tracker():
    # OpenCV sürümüne göre farklı trackerlar olabilir
    #CSRT iyi doğruluk, biraz aha yavaş; KCF daha hızlı ama az daha hatalı olabilir
    return cv2.TrackerCSRT_create()

def main():
    # Hazır cascade (OpenCV ile geliyor)
    face_cascade = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )
    if face_cascade.empty():
        print("Haar cascade yüklenmedi. OpenCV kurulumu kontrol edin.")
        return

    cap = cv2.VideoCapture(CAM_INDEX)
    if not cap.isOpened():
        print("Kameraya erişilemedi. CAM_INDEX kontrol edin.")
        return
    
    tracker = None
    tracking = False
    track_start_time = 0
    frame_count = 0
    last_detection_time = 0
    
    print("Kamera açıldı. Yüz tespiti bekleniyor...")
    print("Çıkmak için 'q' tuşuna basın.")
    print("'r' tuşu ile tracking'i sıfırlayabilir, 's' tuşu ile ekran görüntüsü alabilirsiniz.")
    while True:
        ret, frame = cap.read()
        if not ret:
            print("Kamera görüntüsü alınamadı.")
            break
        
        frame_count += 1
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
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
                    cv2.putText(frame, "Yuz bulundu - Takip basladi", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                else:
                    tracking = False
                    cv2.putText(frame, "Tracker baslatilamadi", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
            elif tracking:
                # Yüz kayboldu ama tracking hala aktif
                cv2.putText(frame, "Yuz kayboldu - Araniyor...", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 165, 255), 2)
            else:
                # Hiç yüz yok ve tracking de yok
                cv2.putText(frame, "Yuz araniyor...", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)
        
        # Tracking yapılıyorsa güncelle
        if tracking and tracker is not None:
            success, box = tracker.update(frame)
            
            if success:
                (x2, y2, w2, h2) = [int(v) for v in box]
                frame_h, frame_w = frame.shape[:2]
                # Çerçeve sınırlarını kontrol et
                if x2 >= 0 and y2 >= 0 and (x2 + w2) <= frame_w and (y2 + h2) <= frame_h:
                    cv2.rectangle(frame, (x2, y2), (x2 + w2, y2 + h2), (0, 255, 0), 2)
                    cv2.putText(frame, "Tracking Aktif", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                    elapsed = time.time() - track_start_time
                    cv2.putText(frame, f"Takip suresi: {elapsed:.1f} sn", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                else:
                    # Çerçeve dışına çıktı
                    tracking = False
                    cv2.putText(frame, "Yuz cerceve disina cikti", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
            else:
                # Tracking başarısız
                tracking = False
                cv2.putText(frame, "Takip kaybedildi - Yeniden tespit ediliyor", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
        
        # Frame sayısını göster
        cv2.putText(frame, f"Frame: {frame_count}", (10, frame.shape[0] - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        cv2.imshow("Kamera - Yuz Tespiti + CSRT Takip", frame)
        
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
    
    cap.release()
    cv2.destroyAllWindows()
    print("Program kapatildi.")

if __name__ == "__main__":
    main()
