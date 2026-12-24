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

By default only this computer can connect. To share, replace the example IP with the host computer's LAN IPv4 address (Windows: ipconfig, Linux: ip -4 addr). Use the host's Tailscale IPv4 instead for a private tailnet. Each process listens on one address.

Varsayılan erişim bu bilgisayarla sınırlıdır. Aşağıdaki örnek IP yerine paylaşımı açan bilgisayarın yerel IPv4 adresini yazın. Terminalde çıkan **tam bağlantıyı** arkadaşınıza gönderin. Güvenlik duvarı sorarsa yalnızca güvendiğiniz özel ağa izin verin.

Windows:

```powershell
.venv\Scripts\python.exe server.py --host 192.168.1.25 --root "D:\Yedek" --port 8765
```

Linux / macOS:

```sh
.venv/bin/python server.py --host 192.168.1.25 --root "$HOME/Yedek" --port 8765
```

Varsayılan klasör kullanıcı dizinindeki LAN-Share klasörüdür. Her açılışta yeni bir bağlantı üretilir. Aktarım bitince Ctrl+C ile kapatın. Dosyalar diskte kalır.

## Transfer notes / Aktarım

- Use **Klasör seç** to keep folder paths. Empty directories are omitted. Existing files are never overwritten. Retry failed files manually. Check your backup before erasing originals.
- Klasör seçimi alt klasör yollarını korur. Boş klasörler aktarılmaz. Aynı adlı dosyaların üzerine yazılmaz. Hata veren dosyaları tekrar yükleyin ve format öncesi yedeği doğrulayın.
- Use a dedicated folder on NTFS or a Linux/macOS filesystem supporting hard links. Avoid links, junctions and concurrent local edits. Windows-incompatible names are filtered. ZIP downloads stream without compression.
- Bağlantıyı bilen herkes erişim varsa dosyaları indirebilir ve yükleyebilir. HTTP şifresizdir. Yalnızca güvenilir ağlarda kullanın, internete açmayın.
- Anyone who can reach the server with the link can read and upload files. HTTP is unencrypted. Use trusted networks only. Keep the URL private. Stop with Ctrl+C.

## Tests

Run `python -m unittest -v` inside the virtual environment. Tests use a temporary folder and loopback port.
