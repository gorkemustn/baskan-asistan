# -*- coding: utf-8 -*-
"""
Başkan - Türkçe Sesli Asistan (Windows)
=========================================

Ne yapar?
- "Başkan" uyandırma kelimesini duyunca dinlemeye geçer.
- "Başkan, HBO Max aç" gibi komutlarla web servislerini veya masaüstü
  uygulamalarını açar/kapatır.
- "Başkan, YouTube'dan <şarkı adı> çal" dediğinde YouTube'da ilgili
  şarkının videosunu bulup açar.
- "Başkan, kendini kapat" dediğinde programın kendisini sonlandırır.

Tasarım notu (bilgisayarı az yorması için):
- Sürekli çalışan hiçbir yerel yapay zekâ modeli YOK. Ses tanıma işini
  ücretsiz Google Speech Recognition servisine gönderiyoruz; yerelde
  sadece mikrofonu dinleyip sessizlik/konuşma eşiğine bakıyoruz. Bu
  yüzden CPU kullanımı boşta neredeyse sıfıra yakındır.
- Uygulamalar/web servisleri Chrome'un "--app" modunda, kendi
  penceresinde açılır; Chrome'un normal (senin oturum açtığın) profili
  kullanılır, böylece Netflix/HBO/Spotify gibi servislere zaten giriş
  yapmış olarak açılırlar. "Kapat" dendiğinde önce başlattığımız süreci,
  bulamazsa pencere başlığından eşleşen Chrome penceresini kapatırız.

Gerekli kütüphaneler (kurulum talimatları README.md içinde):
    pip install SpeechRecognition pyttsx3 requests pywin32
    (PyAudio için README'deki notlara bakın)
"""

import difflib
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse

import requests
import speech_recognition as sr
import pyttsx3
import win32api
import win32con
import win32gui
import win32process

if sys.platform == "win32":
    # Windows konsolu varsayılan olarak UTF-8 kullanmayabilir; bu olmadan
    # Türkçe karakterler (ş, ı, ğ, ü, ö, ç) konsolda bozuk görünür.
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# --------------------------------------------------------------------------
# Ayarlar
# --------------------------------------------------------------------------

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(SCRIPT_DIR, "komutlar.json")
WAKE_WORD = "başkan"
DİL = "tr-TR"

# Programı kendini kapatmaya zorlayan ifadeler
EXIT_PHRASES = [
    "kendini kapat",
    "görevini bitir",
    "asistanı kapat",
    "seni kapatıyorum",
    "artık kapanabilirsin",
    "programı kapat",
    "çalışmayı durdur",
]

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files\Google Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
]

# Açtığımız pencerelerin/işlemlerin süreç referanslarını burada tutuyoruz
# ki "kapat" dendiğinde doğru pencereyi kapatabilelim.
running_processes = {}

# --------------------------------------------------------------------------
# Sesli yanıt (TTS)
# --------------------------------------------------------------------------

_engine = None


def get_engine():
    global _engine
    if _engine is None:
        _engine = pyttsx3.init()
        _engine.setProperty("rate", 175)
    return _engine


def konus(metin):
    print(f"[Başkan]: {metin}")
    try:
        eng = get_engine()
        eng.say(metin)
        eng.runAndWait()
    except Exception as e:
        print(f"(Sesli yanıt verilemedi: {e})")


# --------------------------------------------------------------------------
# Yardımcı fonksiyonlar
# --------------------------------------------------------------------------

def chrome_yolu():
    for p in CHROME_CANDIDATES:
        if p and os.path.exists(p):
            return p
    return None


def load_config():
    if not os.path.exists(CONFIG_PATH):
        print(f"UYARI: {CONFIG_PATH} bulunamadı, boş komut listesiyle başlıyorum.")
        return {}
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def find_app(text_l, config):
    """Metin içinde geçen uygulama adını (veya takma adını) bulur."""
    # 1) Doğrudan içerme kontrolü (en güvenilir yöntem)
    for key, entry in config.items():
        adaylar = [key.lower()] + [a.lower() for a in entry.get("takma_adlar", [])]
        for ad in adaylar:
            if ad and ad in text_l:
                return key, entry

    # 2) Bulanık eşleştirme (STT küçük hatalar yapabiliyor)
    name_to_key = {}
    all_names = []
    for key, entry in config.items():
        for ad in [key.lower()] + [a.lower() for a in entry.get("takma_adlar", [])]:
            all_names.append(ad)
            name_to_key[ad] = key

    for kelime in text_l.split():
        eslesme = difflib.get_close_matches(kelime, all_names, n=1, cutoff=0.75)
        if eslesme:
            key = name_to_key[eslesme[0]]
            return key, config[key]

    return None, None


def get_first_youtube_video_id(query):
    """Basit bir arama isteğiyle (tarayıcı otomasyonu olmadan) ilk video
    sonucunun ID'sini çeker."""
    url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(query)
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    try:
        r = requests.get(url, headers=headers, timeout=8)
        m = re.search(r'"videoId":"([a-zA-Z0-9_-]{11})"', r.text)
        if m:
            return m.group(1)
    except Exception as e:
        print(f"YouTube araması başarısız: {e}")
    return None


def open_web_app(key, url):
    chrome = chrome_yolu()
    if chrome:
        # Kasıtlı olarak --user-data-dir VERMİYORUZ: bu sayede Chrome kendi
        # normal (senin oturum açtığın) profilini kullanır, zaten hesabın
        # açık olan Netflix/HBO/Spotify gibi servislere giriş yapılmış
        # şekilde açılır. Bunun bedeli: eğer Chrome zaten çalışıyorsa,
        # işletim sistemi isteği mevcut Chrome'a devreder ve burada
        # başlattığımız süreç hemen sonlanır - bu yüzden "kapat" için
        # ayrıca pencere başlığına göre kapatma (close_window_by_hint)
        # kullanıyoruz.
        proc = subprocess.Popen(
            [chrome, f"--app={url}"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        running_processes[key] = proc
    else:
        # Chrome bulunamazsa varsayılan tarayıcıda aç (kapatma takibi yapılamaz)
        os.startfile(url)


def open_exe_app(key, entry):
    yol = entry.get("yol")
    try:
        proc = subprocess.Popen(yol, shell=True)
        running_processes[key] = proc
    except Exception as e:
        print(f"Uygulama açılamadı ({yol}): {e}")


def process_adi(pid):
    """Verilen PID'nin çalıştırılabilir dosya adını (örn. 'chrome.exe')
    döndürür; başarısız olursa boş string döner."""
    try:
        hproc = win32api.OpenProcess(
            win32con.PROCESS_QUERY_INFORMATION | win32con.PROCESS_VM_READ, False, pid
        )
        try:
            yol = win32process.GetModuleFileNameEx(hproc, 0)
            return os.path.basename(yol).lower()
        finally:
            win32api.CloseHandle(hproc)
    except Exception:
        return ""


def close_window_by_hint(hints, surec_adi="chrome.exe"):
    """Sadece `surec_adi` sürecine ait, görünür pencereler arasında
    başlığında verilen ipuçlarından biri geçenleri bulup kapatma isteği
    (WM_CLOSE) gönderir. Başka programlara (ör. Not Defteri) ait
    pencerelere DOKUNMAZ - bu güvenlik amacıyla kasıtlıdır."""
    hints = [h for h in hints if h]
    if not hints:
        return False

    bulunan = []

    def callback(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd):
            return
        baslik = win32gui.GetWindowText(hwnd)
        if not baslik:
            return
        baslik_l = baslik.lower()
        if not any(h in baslik_l for h in hints):
            return
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        if process_adi(pid) != surec_adi:
            return
        bulunan.append(hwnd)

    win32gui.EnumWindows(callback, None)
    for hwnd in bulunan:
        try:
            win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
        except Exception:
            pass
    return len(bulunan) > 0


def close_app(key, entry):
    proc = running_processes.get(key)
    if proc is not None and proc.poll() is None:
        try:
            proc.terminate()
        except Exception:
            pass
        del running_processes[key]
        return True

    if entry.get("tip") == "web":
        hints = [key.lower()] + [a.lower() for a in entry.get("takma_adlar", [])]
        if close_window_by_hint(hints):
            return True

    # Takip edilen bir süreç ya da eşleşen pencere yoksa işlem adına göre dene
    islem_adi = entry.get("islem_adi")
    if islem_adi:
        subprocess.run(
            ["taskkill", "/IM", islem_adi, "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    return False


# --------------------------------------------------------------------------
# Komut yorumlama
# --------------------------------------------------------------------------

def handle_command(text_l, config):
    text_l = text_l.lower().strip()
    if not text_l:
        return

    # 1) Asistanı tamamen kapatma komutu
    if any(p in text_l for p in EXIT_PHRASES):
        konus("Görüşmek üzere Görkem, kendimi kapatıyorum.")
        sys.exit(0)

    # 2) YouTube şarkı çalma
    if "youtube" in text_l and ("çal" in text_l or "oynat" in text_l):
        sorgu = text_l
        for kelime in ["youtube", "'dan", "'da", "dan", "da", "çal", "oynat", "aç"]:
            sorgu = sorgu.replace(kelime, " ")
        sorgu = re.sub(r"\s+", " ", sorgu).strip()
        if sorgu:
            konus(f"{sorgu} aranıyor.")
            vid = get_first_youtube_video_id(sorgu)
            if vid:
                anahtar = "youtube_" + re.sub(r"\W+", "_", sorgu)[:20]
                open_web_app(anahtar, f"https://www.youtube.com/watch?v={vid}")
            else:
                konus("Bulamadım, tekrar dener misin?")
        else:
            konus("Hangi şarkıyı çalmamı istediğini anlayamadım.")
        return

    # 3) Bilinen uygulama/servis komutları
    key, entry = find_app(text_l, config)
    if not key:
        konus("Hangi uygulamayı kastettiğini anlayamadım.")
        return

    if "kapat" in text_l:
        ok = close_app(key, entry)
        konus(f"{key} kapatılıyor." if ok else f"{key} zaten açık değil gibi görünüyor.")
    elif "aç" in text_l:
        konus(f"{key} açılıyor.")
        if entry.get("tip") == "web":
            open_web_app(key, entry["url"])
        elif entry.get("tip") == "exe":
            open_exe_app(key, entry)
    else:
        konus(f"{key} için 'aç' ya da 'kapat' demen lazım.")


# --------------------------------------------------------------------------
# Ana döngü
# --------------------------------------------------------------------------

def parse_mic_index():
    """--mic-listesi ile cihazları gösterir (ve çıkar), --mic <n> ile
    kullanılacak cihaz numarasını döndürür."""
    args = sys.argv[1:]
    if "--mic-listesi" in args:
        print("Kullanılabilir mikrofon/ses cihazları:")
        for i, isim in enumerate(sr.Microphone.list_microphone_names()):
            print(f"  {i}: {isim}")
        sys.exit(0)
    if "--mic" in args:
        i = args.index("--mic")
        if i + 1 < len(args):
            try:
                return int(args[i + 1])
            except ValueError:
                pass
    return None


def main():
    config = load_config()
    mic_index = parse_mic_index()

    r = sr.Recognizer()
    r.pause_threshold = 0.8
    r.dynamic_energy_threshold = True

    try:
        mic = sr.Microphone(device_index=mic_index)
    except OSError as e:
        print(f"Mikrofon bulunamadı: {e}")
        sys.exit(1)

    try:
        isim = sr.Microphone.list_microphone_names()[mic.device_index] if mic.device_index is not None else "(sistem varsayılanı)"
    except Exception:
        isim = "(bilinmiyor)"
    print(f"Kullanılan mikrofon: {isim}")
    print("Farklı bir mikrofon kullanmak istersen 'python baskan_asistan.py --mic-listesi' ile cihazları listele,")
    print("sonra 'python baskan_asistan.py --mic <numara>' ile seç.")

    with mic as source:
        print("Ortam sesine göre ayarlanıyor (1 sn.)...")
        r.adjust_for_ambient_noise(source, duration=1)
        print(f"Algılama eşiği (energy_threshold): {r.energy_threshold:.0f}")

    konus("Merhaba Görkem, Başkan hazır. Seni dinliyorum.")

    while True:
        try:
            with mic as source:
                audio = r.listen(source, timeout=None, phrase_time_limit=6)

            try:
                text = r.recognize_google(audio, language=DİL)
            except sr.UnknownValueError:
                print("(ses algılandı ama çözülemedi)")
                continue
            except sr.RequestError as e:
                print(f"Google servis hatası: {e}")
                time.sleep(2)
                continue

            print(f"Duyulan: {text}")
            text_l = text.lower()

            if WAKE_WORD not in text_l:
                continue

            kalan = text_l.split(WAKE_WORD, 1)[1].strip(" ,.")
            if kalan:
                handle_command(kalan, config)
                continue

            # Sadece "Başkan" dendiyse komutu ayrıca dinle
            konus("Buyur, dinliyorum.")
            try:
                with mic as source:
                    audio2 = r.listen(source, timeout=6, phrase_time_limit=6)
                komut_metni = r.recognize_google(audio2, language=DİL)
                print(f"Komut: {komut_metni}")
                handle_command(komut_metni.lower(), config)
            except (sr.UnknownValueError, sr.WaitTimeoutError):
                konus("Bir şey duyamadım, tekrar dener misin?")
            except sr.RequestError as e:
                print(f"Google servis hatası: {e}")

        except KeyboardInterrupt:
            print("Kapatılıyor...")
            break
        except SystemExit:
            break
        except Exception as e:
            print(f"Beklenmeyen hata: {e}")
            time.sleep(1)


if __name__ == "__main__":
    main()
