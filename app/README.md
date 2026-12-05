# GuitarLab: frontend (Svelte 5 + TypeScript + Vite)

Isti kod za program za računar (`python -m desktop` servira `app/dist/`) i, kasnije, web aplikaciju.

```bash
npm install
npm run dev     # Vite na 5173, /api ide na python -m desktop --no-browser (127.0.0.1:47800)
npm test        # Vitest (logika u src/lib)
npm run check   # svelte-check, bez upozorenja
npm run build   # app/dist (ne commita se)
```

Licence paketa koji idu uz program: `signalsmith-stretch` (MIT, time-stretch za brzinu bez promjene visine),
`@fontsource-variable/big-shoulders`, `@fontsource-variable/instrument-sans`, `@fontsource-variable/jetbrains-mono`
(SIL OFL 1.1), `material-symbols` (Apache 2.0). Fontovi i ikone se pakuju uz program; ništa se ne učitava s Google servera.
