import os
import keyboard
import speech_recognition as sr
from elevenlabs.client import ElevenLabs
from elevenlabs import VoiceSettings
from elevenlabs.play import play
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("ELEVENLABS_API_KEY")
client = ElevenLabs(api_key=api_key)

recognizer = sr.Recognizer()
mic = sr.Microphone(device_index=1)

print("Hazır! Konuşmak için CTRL tuşuna basılı tut...")

while True:
    try:
        #Ctrl tuşuna basılmasını bekle
        keyboard.wait('ctrl')
        print("Dinliyor... (Ctrl tuşunu bırakınca kaydı durduracak)")

        with mic as source:
            audio = recognizer.listen(source, phrase_time_limit=None, timeout=None)

        #Ctrl tuşu bırakılana kadar bekle
        while keyboard.is_pressed('ctrl'):
            pass
        print("Dinleme durdu, çözümleniyor...")

        try:
            text = recognizer.recognize_google(audio, language = "tr-TR")
            print(f"Tanınan  metin: {text}")

            audio_out = client.text_to_speech.convert(
                text=text,
                voice_id="JBFqnCBsd6RMkjVDRZzb", #nPczCjzI2devNBz1zQrb (Brian)
                model_id="eleven_multilingual_v2",
                voice_settings=VoiceSettings(stability=0.5, similarity_boost=0.8, speed=1.0)
            )

            print("Seslendiriliyor...")
            play(audio_out)

        except sr.UnknownValueError:
            print("Ses anlaşılmadı")
        except sr.RequestError as e:
            print("Speech API hatası: ", e )
    
    except KeyboardInterrupt:
        print("\n Görüşürüz Cavit!")
        break