from yt_dlp import YoutubeDL

video_links = [
    "https://www.youtube.com/watch?v=1qAeT86dgtc",
    "https://www.youtube.com/watch?v=bCbu-N2hpAc"
]

ydl_opts = {
    'outtmpl': '5.DERS/downloads/%(title)s.%(ext)s', #Kaydedilecek dosyanın adını belirtir
    'format': 'best', #En yüksek çözünürlükteki video ve audio stream'i seçer (birleştirilmiş format)
}

with YoutubeDL(ydl_opts) as ydl:
    for link in video_links:
        print(f"İndiriliyor : {link}")
        ydl.download([link])
        print("İndirme Tamamlandı")
    
print("Tüm İndirme Tamamlandı")