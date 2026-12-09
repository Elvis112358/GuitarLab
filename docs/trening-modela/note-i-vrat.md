# Note (Vokal, Lead gitara) i raspored na vratu: mjere (faza 11 B)

Spec: `docs/superpowers/specs/2026-12-09-faza11b-vokal-lead-vrat-design.md`. GP fajlovi se koriste samo interno; ovdje su samo brojke i nazivi pjesama.

## Proba basic-pitcha (2026-12-09)
- **Okruženje:** `.venv-sep` (Python 3.11.15). U njega je instaliran `basic-pitch==0.4.0 --no-deps`, uz `pretty_midi`, `resampy` 0.4.3 (već bio tu) i `mir_eval` 0.8.2. numpy je ostao 2.4.6, TensorFlow nije instaliran, a onnxruntime je 1.32.0 (već bio tu).
- **Model:** `basic_pitch/saved_models/icassp_2022/nmp.onnx` (`ICASSP_2022_MODEL_PATH` sam bira ONNX kad TensorFlowa nema). TensorFlow se ne učitava (`"tensorflow" not in sys.modules`). Upozorenja o CoreML, TFLite i TF su samo obavijesti.
- **Libar**, gitarska traka (becruily, 328,9 s), pragovi 0,5 / 0,3, najkraća nota 80 ms:
  - 3 199 nota;
  - učitavanje 2,8 s, predviđanje 13,3 s na CPU-u;
  - amplitude od 0,20 do 0,89, medijan 0,48.
- Note ne dolaze sortirane po vremenu, pa ih alat sortira.
- **Zaključak:** ONNX put radi u `.venv-sep`. Rezerve (`.venv-pitch`, TensorFlow samo za admin) zasad ne trebaju.
