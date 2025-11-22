import cv2
import threading
import time

video_stream = None
video_running = False

def start_video(camera_index=0):
    """Kameradan video başlat"""
    global video_stream, video_running
    if video_running:
        print("Video zaten çalışıyor.")
        return

    video_stream = cv2.VideoCapture(camera_index)
    video_running = True
    threading.Thread(target=_video_loop, daemon=True).start()
    print("Video başlatıldı.")

def _video_loop():
    global video_stream, video_running
    while video_running and video_stream.isOpened():
        ret, frame = video_stream.read()
        if not ret:
            continue
        # Video üzerinde işlem yapmak veya MCP server’a stream etmek için buraya ekleme yapabilirsiniz
        cv2.imshow("Drone Camera", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    video_stream.release()
    cv2.destroyAllWindows()

def stop_video():
    """Video durdur"""
    global video_running
    if video_running:
        video_running = False
        print("Video durduruldu.")

def take_photo(camera_index=0, filename=None):
    """Fotoğraf çek"""
    cap = cv2.VideoCapture(camera_index)
    ret, frame = cap.read()
    if ret:
        if not filename:
            filename = f"photo_{int(time.time())}.jpg"
        cv2.imwrite(filename, frame)
        print(f"Fotoğraf kaydedildi: {filename}")
    else:
        print("Fotoğraf çekilemedi.")
    cap.release()
