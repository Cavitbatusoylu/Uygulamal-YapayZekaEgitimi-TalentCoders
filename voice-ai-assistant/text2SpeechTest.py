from gtts import gTTS
from playsound import playsound
import os

while True:
    text = input("Ne söylememi istiyorsunuz? (q ile çıkış yapınız)")
    if text.lower() == "q":
        print("Program sonlandırıldı")
        break

#TTS oluştur
tts = gTTS(text=text, lang="tr")
filename = "output.mp3"
tts.save(filename)

#Ses dosyasını oynat
playsound(filename)

#(İsteğe bağlı) Dosyayı sil
os.remove(filename)
