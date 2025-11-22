import socket
import time
import speech_recognition as sr

# Tello'nun IP ve port bilgileri
TELLO_IP = "172.20.10.2"
TELLO_PORT = 8889
LOCAL_PORT = 9000

# UDP soketi oluştur
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(('', LOCAL_PORT))
tello_address = (TELLO_IP, TELLO_PORT)  # değişkenleri string olarak değil, değişken olarak yazdık

def send(cmd, delay=3):
    """Tello'ya komut gönderir"""
    print("Gönderiliyor: ", cmd)
    sock.sendto(cmd.encode('utf-8'), tello_address)
    time.sleep(delay)

# SDK modunu aktif et
send('command')

def dinle():
    r = sr.Recognizer()
    with sr.Microphone() as source:
        print("Komutunuzu söyleyin (örnek: 'Kalk', 'İleri Git', 'İniş Yap')")
        audio = r.listen(source)
    try:
        komut = r.recognize_google(audio, language="tr-TR").lower()
        print("Anlaşılan Komut: ", komut)
        return komut
    except sr.UnknownValueError:
        print("Anlaşılamadı")
        return None
    except sr.RequestError as e:
        print("Google Speech API Hatası; {0}".format(e))
        return None

def uygula(komut):
    if komut is None:
        return

    if "kalk" in komut:
        send("takeoff")
    elif "iniş" in komut or "in" in komut:
        send("land")
    elif "ileri" in komut:
        send("forward 50")
    elif "geri" in komut:
        send("back 50")
    elif "sağa" in komut:
        send("right 50")
    elif "sola" in komut:
        send("left 50")
    elif "yukarı" in komut:
        send("up 50")
    elif "aşağı" in komut:
        send("down 50")
    elif "saate" in komut and "dön" in komut:
        send("cw 90")
    elif "ters" in komut and "dön" in komut:
        send("ccw 90")
    else:
        print("Bilinmeyen komut:", komut)

# Sonsuz döngü ile komutları dinle ve uygula
try:
    while True:
        komut = dinle()
        uygula(komut)
except KeyboardInterrupt:
    print("Program sonlandırılıyor...")
    sock.close()
