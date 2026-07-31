# Başkan - Türkçe Sesli Asistan (Windows)

"Başkan" diyerek uyandırıp; "HBO Max aç", "Netflix kapat", "YouTube'dan ... çal"
gibi komutlar verebileceğin, bilgisayar açılışında otomatik başlayan hafif bir
sesli asistan.

## Nasıl çalışıyor? (kısaca)

- Mikrofonu sürekli dinler ama hiçbir yerel yapay zekâ modeli çalıştırmaz.
  Konuşmayı yazıya çevirme işini ücretsiz Google Speech Recognition servisine
  gönderir; bu yüzden bilgisayarını neredeyse hiç yormaz (boştayken CPU
  kullanımı ~%0'a yakındır). İnternet bağlantısı gerekir.
- "Başkan" kelimesini duyunca ya aynı cümledeki komutu ("Başkan HBO Max aç")
  ya da ardından söylediğin komutu ("Başkan" → "buyur dinliyorum" → "Netflix aç")
  çalıştırır.
- Web servislerini (HBO Max, Netflix, Spotify vs.) Chrome'un kendi penceresinde
  ("--app" modu) açar ve o pencereyi hafızasında tutar; "kapat" dediğinde tam
  olarak o pencereyi kapatır.
- "Başkan, kendini kapat" dediğinde asistanın kendisi kapanır.

## 1. Kurulum

### 1.1 Python

Python 3.10 veya üzeri gerekiyor. https://www.python.org/downloads/ adresinden
indirip kurarken **"Add python.exe to PATH"** kutucuğunu mutlaka işaretle.

### 1.2 Gerekli kütüphaneler

Bir komut istemi (cmd veya PowerShell) aç ve şunları çalıştır:

```
pip install SpeechRecognition pyttsx3 requests pywin32
```

`PyAudio` genelde Windows'ta doğrudan `pip install pyaudio` ile kurulmaz
(derleyici hatası verir). En kolay yol:

```
pip install pipwin
pipwin install pyaudio
```

Bu da çalışmazsa, https://www.lfd.uci.edu/~gohlke/pythonlibs/#pyaudio
adresinden Python sürümüne uygun `.whl` dosyasını indirip şöyle kur:

```
pip install indirdigin_dosya.whl
```

### 1.3 Google Chrome

Web servislerini (HBO Max, Netflix, Spotify vb.) ayrı pencerede açıp
kapatabilmek için bilgisayarında **Google Chrome kurulu olmalı**. Chrome
bulunamazsa asistan servisleri varsayılan tarayıcında açar ama bu durumda
sesli "kapat" komutu o pencereyi kapatamaz.

### 1.4 Dosyaları yerleştir

Bu klasördeki tüm dosyaları kalıcı olacak bir yere koy, örneğin:
`C:\BaskanAsistan\`

Klasörde şunlar olmalı:
- `baskan_asistan.py`
- `komutlar.json`
- `otomatik_baslat_kur.ps1`
- `otomatik_baslat_kaldir.ps1`

> Kurulumdan sonra bu klasörü taşırsan otomatik başlatmayı yeniden kurman
> gerekir (script tam dosya yolunu kaydediyor).

## 2. Komutlarını düzenle (`komutlar.json`)

`komutlar.json` dosyası hangi kelimenin hangi uygulamayı/siteyi açacağını
tanımlar. Örnek:

```json
"hbo max": {
  "tip": "web",
  "url": "https://play.max.com",
  "takma_adlar": ["max", "hbo"]
}
```

- `tip`: `"web"` (tarayıcıda açılan bir site) ya da `"exe"` (bilgisayarda
  kurulu bir masaüstü programı).
- `web` için `url` gerekli.
- `exe` için `yol` (çalıştırılabilir dosya adı/yolu, örn. `spotify.exe`) ve
  kapatırken kullanılacak `islem_adi` (Görev Yöneticisi'ndeki işlem adı,
  örn. `Spotify.exe`) gerekli.
- `takma_adlar`: aynı uygulamayı farklı şekillerde söylediğinde de
  tanınması için (isteğe bağlı, boş liste `[]` bırakılabilir).

Kendi uygulamalarını eklemek için bu dosyaya yeni satırlar ekleyebilirsin -
birlikte genişletebiliriz, sadece hangi uygulamayı hangi komutla açmak
istediğini söylemen yeterli.

## 3. Test et

Klasörde bir komut istemi açıp şunu çalıştır:

```
python baskan_asistan.py
```

- Windows ilk çalıştırmada mikrofon izni isteyebilir; izin ver.
  (Ayarlar → Gizlilik ve güvenlik → Mikrofon → Uygulamaların mikrofona
  erişmesine izin ver.)
- "Merhaba Görkem, Başkan hazır" sesini duyunca dene:
  - "Başkan, HBO Max aç"
  - "Başkan, Netflix kapat"
  - "Başkan, YouTube'dan Tarkan Kuzu Kuzu çal"
  - "Başkan, kendini kapat" (programı kapatır)
- Pencerede `Duyulan: ...` satırlarını görerek asistanın seni nasıl
  duyduğunu takip edebilirsin; yanlış anlarsa `komutlar.json`'a takma ad
  eklemek genelde çözer.

## 4. Bilgisayar açılışında otomatik başlatma

1. Başlat menüsüne "PowerShell" yaz, sağ tık → **Yönetici olarak çalıştır**.
2. Asistanı koyduğun klasöre geç, örnek:
   ```
   cd C:\BaskanAsistan
   ```
3. Kurulum scriptini çalıştır:
   ```
   powershell -ExecutionPolicy Bypass -File otomatik_baslat_kur.ps1
   ```
4. Bundan sonra her oturum açışında (bilgisayarı açtığında) Başkan arka
   planda, konsol penceresi göstermeden otomatik başlayacak.

Hemen şimdi denemek istersen (yeniden başlatmadan):
```
Start-ScheduledTask -TaskName "BaskanSesliAsistan"
```

Otomatik başlatmayı kaldırmak istersen (yine yönetici PowerShell'de):
```
powershell -ExecutionPolicy Bypass -File otomatik_baslat_kaldir.ps1
```

## 5. Türkçe ses kalitesini artırma (isteğe bağlı)

Sesli yanıtlar bilgisayarındaki Windows seslerini kullanır. Türkçe bir ses
paketi kurulu değilse yanıtları yanlış aksanla okuyabilir. Düzeltmek için:

Ayarlar → Saat ve Dil → Konuşma → Sesleri Yönet → Ses Ekle → **Türkçe**

## 6. Bilinmesi gerekenler / sınırlamalar

- Ses tanıma için internet bağlantısı gerekir (Google'ın ücretsiz servisi
  kullanılıyor). Çok yoğun/7-24 kullanımda nadiren geçici olarak
  yanıt vermeyebilir; birkaç saniye sonra kendiliğinden düzelir.
- "Kapat" komutu, asistanın kendi açtığı pencereleri güvenilir şekilde
  kapatır. Sen elle açtığın bir sekmeyi "kapat" ile kapatamaz.
- Masaüstü uygulamaları (`"tip": "exe"`) için `islem_adi`'nın Görev
  Yöneticisi'ndeki gerçek işlem adıyla birebir aynı olması gerekir.
- Yeni bir uygulama/komut eklemek istediğinde bana söylemen yeterli,
  `komutlar.json`'ı birlikte güncelleriz.
