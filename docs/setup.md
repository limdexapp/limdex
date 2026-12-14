# Setup

Clone the components into sibling folders. These names are used by native-host
discovery; the GitHub slugs differ from the expected local folder names.

```powershell
git clone https://github.com/limdexapp/rolimons-app.git "Rolimons Ecosystem"
git clone https://github.com/limdexapp/trade-bot-ecosystem.git "Trade Bot Ecosystem"
git clone https://github.com/limdexapp/rolimons-extension.git "Rolimons Extension"
```

Use Windows and Python 3.12 for the desktop apps. Inside each app folder,
create its own virtual environment, install its lockfile, then run `main.py`:

```powershell
cd "Rolimons Ecosystem"
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.lock.txt
python main.py
```

Repeat in `Trade Bot Ecosystem` with a separate environment. Limdex Market uses
loopback port 5100 and Limdex Trades uses port 5000. Configure your own accounts in
Settings. No credentials, caches or past account data are included.

See each desktop repository's `docs/setup.md` for packaging and isolated
checks. Executable builds need their companion `_internal` folder.

Load `Rolimons Extension` unpacked in Chrome. Follow its README to register the
optional catalog export native host with your assigned extension ID.
Limdex Trades includes a separate optional helper, Limdex Credential Sync,
in its `extension/` folder.

Each component links its current Actions checks and setup requirements.
