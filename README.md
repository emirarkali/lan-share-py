# LAN Share Py

A small browser-based folder share for trusted networks. Python 3.12+ on Windows, Linux and macOS. Turkish web interface. No pip packages required.

Dosya ve klasörleri tarayıcıdan yükleyin, tek tek veya tümünü ZIP olarak indirin. Yalnızca sunucuyu çalıştıran bilgisayarda Python gerekir.

## Kurulum / Install

```sh
git clone https://github.com/emirarkali/lan-share-py.git
cd lan-share-py
```

**Windows (PowerShell veya CMD)**

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe server.py
```

**Linux / macOS**

```sh
python3 -m venv .venv
.venv/bin/python server.py
```

## Ağdan paylaşım / LAN sharing

Run the commands above to share automatically on the preferred private IPv4 address. If detection fails, the server falls back to loopback. For multiple adapters or VPNs, check the printed URL and override with --host if needed.

**Aynı ağda paylaşmak için yukarıdaki başlatma komutu yeterli.** Terminalde çıkan tam bağlantıyı arkadaşınıza gönderin. Özel ağ IP’si bulunamazsa yalnızca bu bilgisayardan erişim açılır. Birden fazla ağ veya VPN varsa adresi kontrol edin. Sadece kendi bilgisayarınızdan erişmek için `--host 127.0.0.1` kullanın.

### İsteğe bağlı ayarlar / Optional overrides

Windows:

```powershell
.venv\Scripts\python.exe server.py --host 192.168.1.25 --root "D:\Yedek" --port 8000
```

Linux / macOS:

```sh
.venv/bin/python server.py --host 192.168.1.25 --root "$HOME/Yedek" --port 8000
```

Varsayılan klasör kullanıcı dizinindeki LAN-Share klasörüdür. Her açılışta tek rastgele kelime seçilir. `http://192.168.1.25:8000/` gibi bir adresi açıp kelimeyi yazın veya terminaldeki tam bağlantıyı kullanın. Tek kelime kolay tahmin edilir, yalnızca güvenilir ağlarda kullanın. Aynı IP’den 5 yanlış denemeden sonra o IP’nin erişimi en fazla bir dakika bekletilir. Aktarım bitince Ctrl+C ile kapatın. Dosyalar diskte kalır.

## Transfer notes / Aktarım

**ZIP indir** ile yalnızca seçilen klasör ve altındaki dosyalar indirilir. Her alt klasörün de ayrı indirme bağlantısı vardır. / Choose **ZIP indir** to download an individual folder including its subfolders.

Aynı klasörü yeniden seçtiğinizde yalnızca eksik dosyalar gönderilir. Aynı göreli yol ve boyuttaki dosyalar atlanır. Boyut farklıysa mevcut dosya korunur ve uyarı gösterilir. İçerik karşılaştırması yapılmaz.

Reselect a folder to upload missing files only. Matching relative paths and sizes are skipped without comparing contents. Size conflicts are reported without overwriting.

- Use **Klasör seç** to keep folder paths. Empty directories are omitted. Existing files are never overwritten. Failed uploads retry once at the end with the original relative path. Check your backup before erasing originals.
- Klasör seçimi alt klasör yollarını korur. Boş klasörler aktarılmaz. Aynı adlı dosyaların üzerine yazılmaz. Hata veren dosyalar tur sonunda aynı klasör yoluyla bir kez daha denenir. Kalan hataları kontrol edin ve format öncesi yedeği doğrulayın.
- Use a dedicated folder on NTFS or a Linux/macOS filesystem supporting hard links. Avoid links, junctions and concurrent local edits. Windows-incompatible names are filtered. ZIP downloads stream without compression.
- Bağlantıyı bilen herkes erişim varsa dosyaları indirebilir ve yükleyebilir. HTTP şifresizdir. Yalnızca güvenilir ağlarda kullanın, internete açmayın.
- Anyone who can reach the server with the link can read and upload files. HTTP is unencrypted. Use trusted networks only. Keep the URL private. Stop with Ctrl+C.

## Tests

Run `python -m unittest -v` inside the virtual environment. Tests use a temporary folder and loopback port.

## ZIP olmadan indirme / Resumable folder download

Alıcı bilgisayarda Python 3.12+ ile depo klasöründen çalıştırın. Örnek adresi sunucunun **tam kelimeli bağlantısıyla** değiştirin. Yeni, boş bir hedef klasör seçin.

```powershell
py receive.py "http://192.168.1.25:8000/apple/" "D:\GeriAl" --folder "ÇEKİMLER/avrupa tur"
```

Tüm dosyalar için --folder seçeneğini kaldırın. Linux/macOS üzerinde py yerine python3 kullanın.
Bağlantı kesilirse aynı komutu tekrarlayın. Araç klasör yapısını korur, değişmeyen dosyaların yarım kalan kısmını HTTP Range ile tamamlar. Geçici .lan-part- dosyaları hedefin yanında saklanır. Mevcut aynı boyutlu dosyalar içerik doğrulanmadan atlanır. Yarım ZIP dosyaları bu araçla devam ettirilemez.

Run receive.py with the full sharing URL and a new destination. Repeat after interruption to resume individual files. Existing files are skipped by size, not verified by hash. ZIP streams do not support resumption.

### Eksik dosyaları indir

Tarayıcıda **Eksik dosyaları indir** ile daha önce indirdiğiniz klasörü seçin. Dosya adları ve boyutları cihazda karşılaştırılır. İlk seferde **Tüm dosyaları sıraya al** seçilebilir. Tarayıcı çoklu indirmeye izin isteyebilir. İndirmeler tek dizine kaydedilir. Aynı adlı dosyalara ayırt edici ek verilir. Bittiğinde klasörü yeniden karşılaştırın. Dosya içeriği doğrulanmaz.

### Klasörü aria2c ile ZIP olarak indir

Klasörün yanındaki **aria2c ile indir** düğmesine tıklayın. Windows, Linux veya macOS seçin. Komutu kopyalayıp kaydetmek istediğiniz klasörde PowerShell veya Terminal’e yapıştırın. **aria2c kurulu değil mi?** düğmesi kurulum komutunu gösterir. Windows için WinGet, macOS için Homebrew gerekir. Komut erişim kelimesini içerir, paylaşmayın. ZIP anlık oluşturulur, kesilirse baştan indirilir.
