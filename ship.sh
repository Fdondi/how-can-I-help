#!/usr/bin/env bash
# Zip-deploy only the app files (never cv.md or .venv) to the web app.
set -euo pipefail
APP=${APP:-fdondi-how-can-i-help}; RG=${RG:-rg-how-can-i-help}
rm -f app.zip
python -c "import zipfile,pathlib as p; z=zipfile.ZipFile('app.zip','w',zipfile.ZIP_DEFLATED); [z.write(f) for f in ['app.py','requirements.txt',*map(str,p.Path('static').rglob('*'))]]"
az webapp deploy -n $APP -g $RG --src-path app.zip --type zip -o none
rm app.zip
