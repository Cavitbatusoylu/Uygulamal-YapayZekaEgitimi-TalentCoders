import os
from dotenv import load_dotenv
from elevenlabs import ElevenLabs, VoiceSettings
from elevenlabs.play import play

load_dotenv()
api_key = os.getenv("ELEVENLABS_API_KEY")

elevenlabs = ElevenLabs(api_key=api_key)

def text_to_speech(text:str,
        voice_id:str = "JBFqnCBsd6RMkjVDRZzb", #nPczCjzI2devNBz1zQrb (Brian)
        model_id:str = "eleven_multilingual_v2",
        speed:float = 1.0):
    """
    Metni ElevenLabs ile sese dönüştürür.
    voice_id: Kullanılacak sesin kimliği
    speed: Konuşma hızı (1.0 normal, <1.0 yavaş, >1.0 hızlı)
    """
    voice_settings = VoiceSettings(
        speed=speed,
        #stability, similarity_boost gibi diğer ayarlar da yapılabilir
    )

    audio = elevenlabs.text_to_speech.convert(
        text=text,
        voice_id=voice_id,
        model_id=model_id,
        output_format="mp3_44100_128",
        voice_settings=voice_settings
    )
    play(audio) #sesi çal
    #istersen kaydet de:
    # with open("output.mp3", "wb") as f:
    #    f.write(audio)

if __name__ == "__main__":
    while True:
        text = input("Konuşmak istediğiniz metni giriniz (Çıkmak için q): ")
        if text.lower() == "q":
            print("Çıkış yapılıyor...")
            break
        speed_input = input("Hızı (örnek: 1.0 normal, 0.8 yavaş)")
        try:
            speed_val = float(speed_input)
        except ValueError:
            speed_val = 1.0
        text_to_speech(text, speed=speed_val)