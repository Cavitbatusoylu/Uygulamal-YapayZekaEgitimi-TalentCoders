import os
import socket
import time
import speech_recognition as sr

from google import genai  # Gemini için
from google.genai.types import GenerateContentConfig, Content, Part

from elevenlabs.client import ElevenLabs
from elevenlabs import VoiceSettings, play

# --- Ayarlar ---

# Tello ayarları
TELLO_IP = "172.20.10.2"
TELLO_PORT = 8889
LOCAL_PORT = 9000

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(('', LOCAL_PORT))
tello_address = (TELLO_IP, TELLO_PORT)

def send_tello(cmd, delay=3):
    print("Tello'ya gönderiliyor:", cmd)
    sock.sendto(cmd.encode('utf-8'), tello_address)
    time.sleep(delay)

# Gemini API ayarları
GENIE_API_KEY = os.getenv("GEMINI_API_KEY")  # ortam değişkeninden al
genai.configure(api_key=GENIE_API_KEY)
model = genai.GenerativeModel("gemini-2.5-pro-exp-03-25")  # modeli ihtiyacınıza göre seçin :contentReference[oaicite:0]{index=0}

# ElevenLabs API ayarları
ELEVEN_API_KEY = os.getenv("ELEVENLABS_API_KEY")
eleven = ElevenLabs(api_key=ELEVEN_API_KEY)
VOICE_ID = "21m00Tcm4TlvDq8ikWAM"  # örnek voice ID; kendi ElevenLabs hesabınızdan alın :contentReference[oaicite:1]{index=1}
VOICE_SETTINGS = VoiceSettings(stability=0.5, similarity_boost=0.5)

# --- Fonksiyonlar ---

def dinle():
    r = sr.Recognizer()
    with sr.Microphone() as source:
        print("Komutunuzu söyleyin...")
        audio = r.listen(source)
    try:
        komut = r.recognize_google(audio, language="tr-TR").lower()
        print("Anlaşılan komut:", komut)
        return komut
    except sr.UnknownValueError:
        print("Ses anlaşılamadı.")
        return None
    except sr.RequestError as e:
        print("Speech API hatası:", e)
        return None

def gemini_sor(komut):
    """Gemini ile komutu işleyip drone için ne yapılacağına karar veren LLM."""
    # Burada sistem + kullanıcı role tanımlayarak bir prompt yapısı kuruyoruz
    contents = [
        Content(role="system", parts=[Part(text="You are an intelligent assistant that controls a Tello drone.")]),
        Content(role="user", parts=[Part(text=f"Kullanıcı komutu: {komut}. Ne yapmalıyız? Uçuş komutu ver.")])
    ]

    config = GenerateContentConfig()
    response = model.generate_content(
        contents=contents,
        config=config
    )

    yanit = response.text
    print("Gemini yanıtı:", yanit)
    return yanit

def uygulama_komut(yanit):
    """LLM yanıtına göre Tello komutlarını ayıkla ve uygula."""
    # Çok basit bir parser; daha gelişmiş prompt + parsing ile daha iyi yapılabilir
    if "kalk" in yanit or "takeoff" in yanit:
        send_tello("takeoff")
    elif "iniş" in yanit or "land" in yanit:
        send_tello("land")
    elif "ileri" in yanit:
        send_tello("forward 50")
    elif "geri" in yanit:
        send_tello("back 50")
    elif "sağa" in yanit:
        send_tello("right 50")
    elif "sola" in yanit:
        send_tello("left 50")
    elif "yukarı" in yanit:
        send_tello("up 50")
    elif "aşağı" in yanit:
        send_tello("down 50")
    elif "dön" in yanit:
        if "saat" in yanit:
            send_tello("cw 90")
        elif "ters" in yanit or "saatin tersi" in yanit:
            send_tello("ccw 90")
    else:
        print("Komut tanınmadı:", yanit)

def metni_sese_cevir(yanit):
    """Gemini’nin yanıtını ElevenLabs ile sese çevir ve oynat."""
    audio_stream = eleven.text_to_speech.convert(
        text=yanit,
        voice_id=VOICE_ID,
        model_id="eleven_multilingual_v2",  # model tercihi
        voice_settings=VOICE_SETTINGS,
        output_format="mp3_44100_128"
    )
    # Ses akışını oynat
    play(audio_stream)

# --- Ana Döngü ---

def main():
    # Önce komut moduna geç
    send_tello("command")

    try:
        while True:
            komut = dinle()
            if komut is None:
                continue

            yanit = gemini_sor(komut)
            uygulama_komut(yanit)
            metni_sese_cevir(yanit)

    except KeyboardInterrupt:
        print("Program kapatılıyor...")
    finally:
        sock.close()

if __name__ == "__main__":
    main()
