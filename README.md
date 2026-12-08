# Home Frame

A small Flask app that displays and cycles through images and videos stored on
the server.

## Run it

From this folder, create and activate a virtual environment, install the
requirements, and start the app:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python server.py
```

Open `http://localhost:5000` on the server. To view it from another device on
the same home network, open `http://<server-local-ip>:5000` (for example,
`http://192.168.1.20:5000`). Your firewall may need to allow Python on your
private network.

Put image or MP4 files directly in the `photos` folder. JPG, JPEG, PNG, GIF,
BMP, WebP, and MP4 files are supported. Refresh the browser after adding media.
Images display for 10 seconds; videos play through and then advance to the next
item. Videos start muted so browsers allow autoplay; use the sound button to
turn audio on. MP4 playback depends on browser codec support; H.264 video with
AAC audio is recommended. Use the controls to pause, navigate, or enter
fullscreen.

## Upload from a phone

Set a custom PIN in the same PowerShell window you use to run the server, then
start it:

```powershell
$env:UPLOAD_PIN = "choose-a-private-pin"
python server.py
```

On a phone connected to the same home network, open
`http://<server-local-ip>:5000/upload`, enter the PIN, and select one or more
photos or MP4 videos. Uploaded files are saved in `photos` and appear in the
slideshow after returning to it or refreshing.

Uploads accept the same image formats as the slideshow and MP4 videos, with a
500 MB limit per file and a 2 GB limit per batch. Videos longer than 25 seconds
are rejected by a check in the phone's browser; that check is not enforced by
the server and can be bypassed. The upload PIN is sent over local HTTP, so only
use this feature on a trusted home network and do not expose port 5000 to the
public internet.

The server listens on the local network and is intended for a trusted home
network. Do not expose port 5000 directly to the public internet.
