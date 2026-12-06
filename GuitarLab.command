#!/bin/bash
# GuitarLab za računar (Mac): izgradi frontend kad treba i pokreni program (127.0.0.1:47800).
cd "$(dirname "$0")" || exit 1
# Nalog i objava idu na produkciju; za lokalni test servera postavi GUITARLAB_SERVER i GUITARLAB_WEB prije pokretanja.
export GUITARLAB_SERVER="${GUITARLAB_SERVER:-https://guitarlab-production.up.railway.app}"
export GUITARLAB_WEB="${GUITARLAB_WEB:-https://guitarlab-6en.pages.dev}"
if [ -f app/package.json ]; then
  if [ ! -f app/dist/index.html ] || [ -n "$(find app/src app/index.html app/package.json -newer app/dist/index.html -print -quit 2>/dev/null)" ]; then
    (cd app && { [ -d node_modules ] || npm install; } && npm run build) || { echo "Gradnja frontenda nije uspjela."; exit 1; }
  fi
fi
exec .venv/bin/python -m desktop "$@"
