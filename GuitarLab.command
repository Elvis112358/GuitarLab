#!/bin/bash
# GuitarLab za računar (Mac): izgradi frontend kad treba i pokreni program (127.0.0.1:47800).
cd "$(dirname "$0")" || exit 1
if [ -f app/package.json ]; then
  if [ ! -f app/dist/index.html ] || [ -n "$(find app/src app/index.html app/package.json -newer app/dist/index.html -print -quit 2>/dev/null)" ]; then
    (cd app && { [ -d node_modules ] || npm install; } && npm run build) || { echo "Gradnja frontenda nije uspjela."; exit 1; }
  fi
fi
exec .venv/bin/python -m desktop "$@"
