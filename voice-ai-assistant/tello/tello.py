import socket
import time

# Tello'nun IP ve port bilgileri
TELLO_IP = "172.20.10.2"
TELLO_PORT = 8889
LOCAL_PORT = 9000

#UDP soketi oluştur
sock = socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
sock.bind(('',LOCAL_PORT))
tello_address = ("TELLO_IP,TELLO_PORT")

def send(cmd, delay=3):
    """Tello'ya komut gönderir"""
    print("Gönderiliyor: ", cmd)
    sock.sendto(cmd.encode('utf-8'), tello_address)
    time.sleep(delay)

#=======KOMUTLAR=========
send('command') #SDK modunu aktif et
send('takeoff') #Kalk
send('up 20') # 50 cm yukarı çık
send('forward 30') #1 metre ileri git
send('cw 90') # Saat yönünde 90 derece dön
send('forward 30') #1 metre ileri git
send('land') # İniş yap

#Soketi kapat
sock.close()