import os
import keyboard
import speech_recognition as sr
import google.generativeai as genai
from elevenlabs.client import ElevenLabs
from elevenlabs import VoiceSettings
from elevenlabs.play import play
from dotenv import load_dotenv
import time

# Ortam değişkenlerini yükle
load_dotenv()

# API anahtarlarını kontrol et
gemini_key = os.getenv("GEMINI_API_KEY")
elevenlabs_key = os.getenv("ELEVENLABS_API_KEY")

if not gemini_key:
    raise ValueError("GEMINI_API_KEY bulunamadı! .env dosyasını kontrol edin.")
if not elevenlabs_key:
    raise ValueError("ELEVENLABS_API_KEY bulunamadı! .env dosyasını kontrol edin.")

genai.configure(api_key=gemini_key)
eleven = ElevenLabs(api_key=elevenlabs_key)

recognizer = sr.Recognizer()

# Mikrofon cihazını otomatik olarak bul
try:
    mic = sr.Microphone(device_index=1)
except:
    try:
        mic = sr.Microphone(device_index=0)
    except:
        print("Mikrofon bulunamadı! Varsayılan mikrofon kullanılıyor.")
        mic = sr.Microphone()

# --- SES PROFİLLERİ ---
# Not: ElevenLabs'ta mevcut sesler kullanılıyor, karakteristik özelliklere göre seçilmiştir
voice_profiles = {
    "bulent_ersoy": "21m00Tcm4TlvDq8ikWAM",      # Güçlü ve vibratolu kadın sesi (Bülent Ersoy tarzı)
    "haluk_bilginer": "AZnzlk1XvdvUeBnXmlld",    # Derin ve profesyonel erkek sesi (Haluk Bilginer tarzı)
    "seda_sayan": "EXAVITQu4vr4xnSDxMaL",        # Enerjik ve canlı kadın sesi (Seda Sayan tarzı)
}

# Her ses için özel ayarlar
voice_settings_config = {
    "bulent_ersoy": {"stability": 0.45, "similarity_boost": 0.90, "speed": 0.95},  # Daha vibratolu
    "haluk_bilginer": {"stability": 0.65, "similarity_boost": 0.80, "speed": 1.05},  # Daha derin ve profesyonel
    "seda_sayan": {"stability": 0.50, "similarity_boost": 0.85, "speed": 1.1},  # Daha hızlı ve enerjik
}

selected_voice = "bulent_ersoy"  # Varsayılan ses

system_prompt = """
Sen bir film uzmansın. Görevin kullanıcıya sinema dünyası hakkında detaylı ve ilginç bilgiler vermek:
- Filmlerin konusu, türü, yönetmeni, oyuncuları, yapım yılı ve IMDb puanı gibi bilgiler paylaş.
- Film önerileri yaparken neden o filmi önerdiğini açıkla.
- Sinema tarihi, Oscar ödülleri, yönetmenlerin tarzları, film müzikleri ve görsel anlatım hakkında bilgi verebilirsin.
- Türk ve dünya sinemasına hakimsin.
- Cevaplarını samimi ama bilgi dolu bir dille ver.
- Maximum 3 cümle ile cevap ver.
"""

# Modeli başlat
model = genai.GenerativeModel(
    "gemini-2.0-flash-exp",
    system_instruction=system_prompt
)
chat = model.start_chat()

print("="*60)
print("🎬 FİLM UZMANI ASİSTAN (SESLİ CHATBOT)")
print("="*60)
print("\nKomutlar:")
print("  • Konuşmak için CTRL tuşuna basılı tutun")
print("  • 'çık', 'quit', 'exit' - Programdan çıkış")
print("  • 'ses' - Ses değiştirme menüsü")
print(f"\nMevcut ses: {selected_voice.replace('_', ' ').title()}")
print("="*60 + "\n")


def listen_from_mic():
    """CTRL basılıyken mikrofondan sesi alır ve metne dönüştürür"""
    try:
        print("\nCTRL tuşuna basılı tutarak konuşun...")
        keyboard.wait('ctrl')
        
        with mic as source:
            print("Dinliyor... (CTRL'yi bırakınca dinleme sona erecek)")
            recognizer.adjust_for_ambient_noise(source, duration=0.5)
            
            # CTRL basılıyken dinle
            audio = None
            while keyboard.is_pressed('ctrl'):
                try:
                    audio = recognizer.listen(source, timeout=0.5, phrase_time_limit=10)
                except sr.WaitTimeoutError:
                    continue
            
            if audio is None:
                print("Ses alınamadı.")
                return None

        print("Dinleme tamamlandı, metne dönüştürülüyor...")

        try:
            text = recognizer.recognize_google(audio, language="tr-TR")
            print(f"✓ Sen dedin ki: {text}\n")
            return text
        except sr.UnknownValueError:
            print("⚠ Ses anlaşılmadı. Lütfen tekrar deneyin.")
            return None
        except sr.RequestError as e:
            print(f"⚠ Ses tanıma servisi hatası: {e}")
            return None
    except Exception as e:
        print(f"⚠ Dinleme hatası: {e}")
        return None


def ask_gemini(prompt_text):
    """Gemini API'den film uzmanı cevabı alır."""
    try:
        print("🤔 Düşünüyorum...")
        response = chat.send_message(prompt_text)
        answer = response.text
        print(f"🎬 FilmBot: {answer}\n")
        return answer
    except Exception as e:
        error_msg = f"Gemini API hatası: {e}"
        print(f"⚠ {error_msg}")
        return "Üzgünüm, bir hata oluştu. Lütfen tekrar deneyin."


def speak_with_elevenlabs(text):
    """ElevenLabs ile metni sese dönüştürür ve oynatır"""
    try:
        if selected_voice not in voice_profiles:
            print(f"⚠ Ses profili bulunamadı: {selected_voice}. Varsayılan ses kullanılıyor.")
            voice_key = "bulent_ersoy"
        else:
            voice_key = selected_voice
            
        settings = voice_settings_config.get(voice_key, voice_settings_config["bulent_ersoy"])
        
        print(f"🔊 Söylüyorum ({voice_key})...")
        audio = eleven.text_to_speech.convert(
            text=text,
            voice_id=voice_profiles[voice_key],
            model_id="eleven_multilingual_v2",
            voice_settings=VoiceSettings(
                stability=settings["stability"],
                similarity_boost=settings["similarity_boost"],
                speed=settings["speed"]
            )
        )
        play(audio)
        print("✓ Ses çalındı.\n")
    except Exception as e:
        print(f"⚠ Ses çalma hatası: {e}")


def show_voice_menu():
    """Ses seçeneklerini gösterir"""
    print("\n" + "="*50)
    print("🎤 MEVCUT SESLER:")
    print("="*50)
    for i, (voice_name, voice_id) in enumerate(voice_profiles.items(), 1):
        marker = "✓" if voice_name == selected_voice else " "
        print(f"{marker} {i}. {voice_name.replace('_', ' ').title()}")
    print("="*50 + "\n")


def change_voice():
    """Kullanıcıdan ses seçimi alır"""
    global selected_voice
    show_voice_menu()
    print("Ses değiştirmek için ses numarasını girin (Enter = mevcut sesi kullan):")
    try:
        max_voices = len(voice_profiles)
        choice = input(f"Seçiminiz (1-{max_voices}): ").strip()
        if choice:
            voice_list = list(voice_profiles.keys())
            index = int(choice) - 1
            if 0 <= index < len(voice_list):
                selected_voice = voice_list[index]
                print(f"✓ Ses değiştirildi: {selected_voice.replace('_', ' ').title()}\n")
                return True
            else:
                print("⚠ Geçersiz seçim!\n")
                return False
    except ValueError:
        print("⚠ Geçersiz giriş!\n")
        return False
    return False


# --- ANA DÖNGÜ ---
while True:
    user_input = listen_from_mic()

    if not user_input:
        continue

    # Komut kontrolü
    user_lower = user_input.lower().strip()
    
    if user_lower in ["çık", "quit", "exit", "çıkış"]:
        print("\n" + "="*60)
        print("👋 Görüşürüz Cavit! İyi seyirler!")
        print("="*60)
        speak_with_elevenlabs("Görüşürüz Cavit. İyi seyirler!")
        break
    
    elif user_lower in ["ses", "voice", "ses değiştir", "ses seç"]:
        change_voice()
        speak_with_elevenlabs(f"Ses değiştirildi. Artık {selected_voice.replace('_', ' ')} sesini kullanıyorum.")
        continue
    
    # Normal soru-cevap
    answer = ask_gemini(user_input)
    if answer:
        speak_with_elevenlabs(answer)
