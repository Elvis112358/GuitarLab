# Faza 11 (B): slojevi Vokal i Lead gitara, raspored na vratu po mjeri ruke, GP kao referenca za note (dizajn)

Datum: 2026-12-09. Plan iznad ovoga: `C:\Users\Elvis\.claude\plans\sad-kad-imas-kontekst-breezy-wren-of-75623af3-b436-4fe1-a3c9-88da160ee708.md`. Redoslijed je A (tekst, urađeno), pa B (ovo), pa C (više traka); Elvis je to odlučio 2026-12-09.

## Namjera
Na vratu gitare Elvis je zadovoljan Basom i Akordima, ali je Melodija upitna. Ona je danas `librosa.pyin` na vokalnoj traci, monofona. Gitarska traka se uopšte ne prepisuje u note. Elvis želi da se tonovi lead gitare prikazuju odvojeno od melodije vokala: „tonove koje svira lead gitara bih odvojio u posebnom prikazu od melodije vokala“.

Druga polovina je raspored na vratu. Danas `engine/fretboard.py` bira žicu i prag notu po notu, pohlepno: ne gleda unaprijed, ne zna za raspon prstiju i ne zna za note koje zvuče zajedno. Elvis želi da svaki ton stoji tamo gdje ga je ljudskoj ruci najlakše odsvirati.

Treći dio je mjerenje. Bez reference se ne zna je li nova transkripcija bolja od stare. Zato GP fajlovi iz `training/batch2/` dobijaju vremena u snimku, takt po takt (Elvis, 2026-12-09: „Poravnanje GP-a sa snimkom ulazi u fazu B“).

Dugoročni cilj (`docs/trening-modela/README.md`, „Melodija i bas kao Guitar Pro“): melodija i bas vjerodostojni kao u Guitar Pro. Ova faza postavlja referencu i mjeru i daje prvi polifoni model. Učenje žice i praga iz GP-a, notni prikaz i ritam u dobama dolaze kasnije.

## Ciljevi
1. **Dva sloja umjesto Melodije:**
   - **Vokal** je melodija pjevača.
   - **Lead gitara** su note gitarske trake kroz cijelu pjesmu, polifono (basic-pitch). Nesigurne note su **prigušene, ne skrivene**.
   - Akordi i Bas ostaju. Prekidač, vrat, tab i Fokus rade sa sva četiri sloja.
2. **Raspored na vratu po mjeri ruke.** Viterbi preko položaja ruke zamjenjuje pohlepni izbor za sve slojeve s notama (Vokal, Lead gitara, Bas). Note koje zvuče zajedno su na različitim žicama i unutar raspona prstiju.
3. **GP poravnat sa snimkom.** Za pjesme iz `training/batch2/` note iz GP-a dobijaju vremena u sekundama snimka. Pjesma kojoj poravnanje ne uspije se označi i ne mjeri se.
4. **Mjere prije i poslije**, sve u jednoj tabeli u `docs/trening-modela/`:
   - note prema GP-u za Vokal i Lead gitaru (pyin i basic-pitch);
   - raspored na vratu prema GP-u (staro pohlepno i novo Viterbi).
5. **Admin sloj „GP (referenca)“** u playeru, da Elvis na uho i oko provjeri sjedi li poravnanje.

## Šta nije u ovoj fazi
- Razdvajanje glavnog i pratećeg vokala i nove trake (faza C). Vokal i dalje čita `vocals.wav`, pa prateći vokali smetaju kao i danas.
- Učenje žice i praga iz GP-a (statistički model). Ovdje su ručno postavljena pravila s parametrima; GP služi samo za mjeru.
- Trajanja u dobama (osmine, šesnaestine), notni zapis (alphaTab), izvoz u .gp5/MusicXML.
- Izdvajanje „samo solo dijelova“ iz gitare. Elvis je odlučio da Lead gitara ide kroz cijelu pjesmu, pa u ritam dijelovima sloj pokazuje tonove hvatova.
- Transpozicija Vokala i Lead gitare u drugi tonalitet. Važi isto pravilo kao za Melodiju: samo u originalnom tonalitetu.
- Objava korisnicima. Korisnička instalacija se gradi samo kod major izdanja (memorija `korisnicka-app-samo-major`), pa se ovdje samo pazi da korisnički tok ne pukne (vidi „Korisnička verzija“).
- Izmjena modela za akorde: v4 ostaje.

## Šta bi bio neuspjeh i kad tehnički radi
- Lead gitara je „kaša“: stotine nota u sekundi, alikvoti kao lažne note, bas i vokal procurjeli u gitarsku traku, pa se na vratu ništa ne razaznaje.
- Prigušivanje je toliko jako da sloj izgleda prazan, ili toliko slabo da se lažne note ne razlikuju od pravih.
- Raspored skače po vratu (prvi pa dvanaesti prag pa treći), traži raspon od šest pragova ili stavlja dvije istovremene note na istu žicu.
- Poravnanje GP-a „izgleda“ dobro u brojkama, a na uho kasni ili žuri za dobu. Onda su sve mjere nota pogrešne. Zato postoji admin sloj GP.
- GP sadržaj (note, žice, pragovi) završi u gitu ili na serveru. GP je samo interni (CLAUDE.md, Guitar Pro kao drugi izvor).
- Stari `analysis.json` (bez novih ključeva) sruši player ili ostavi prazan sloj bez poruke.

## Pristupi (Elvis izabrao 2026-12-09)

### Kako GP note dobijaju vremena u snimku
- **Izabrano: poređenje tonova (chroma) i DTW.**
  - GP se prvo „razmota“ u redoslijed sviranja: ponavljanja i alternativni završeci. Valentino, Haris, Toma i Hanka ih imaju.
  - Iz nota svih tonskih traka GP-a (bez bubnjeva) izračuna se koji od 12 tonova zvuči u svakom okviru, po GP tempu (s promjenama tempa: Parni Valjak, Haris, Đurđevdan).
  - Isto se izračuna iz snimka (CQT chroma iz engine-a).
  - DTW nađe put između ta dva niza, a početak svake note se zatim primakne najbližem udaru u odgovarajućoj traci, do ±50 ms.
- Odbačeno, način (b): preko akorada već poravnatih u editoru. Redovi akorada se ne poklapaju s taktovima GP-a, pa je preciznost oko pola sekunde, a to je za note pregrubo.
- Odbačeno, način (c): pretvoriti GP u zvuk i porediti zvuk sa zvukom. Treba soundfont i sintetizator, a ne daje više od (a).

### Gdje radi basic-pitch
- **Izabrano: basic-pitch bez TensorFlowa, preko ONNX modela, kao poseban korak u `.venv-sep`.**
  - Obična instalacija na Windowsu povlači TensorFlow 2.15 (oko 1 GB) i spušta numpy 2.4 na 1.26. To bi pokvarilo `.venv-sep`, gdje je razdvajanje traka (provjereno s `uv pip install --dry-run`).
  - Paket nosi i ONNX model, a `onnxruntime` 1.32 već postoji u `.venv-sep`. Instalira se `basic-pitch --no-deps` uz potrebne lake zavisnosti (`pretty_midi`, `resampy`, `mir_eval`).
  - Korak 0 je kratka proba radi li tako s numpy 2. Ako ne radi, basic-pitch dobija svoje okruženje `.venv-pitch` s numpy 1.26 i onnxruntime, takođe bez TensorFlowa.
- Odbačeno za sada: puni basic-pitch s TensorFlowom. Sigurno radi kako je objavljen, ali je velik i ne ide u korisničku instalaciju.
- **Rezerva (Elvis, 2026-12-09):** ako ONNX put bude pravio probleme (proba ili kasnije razlike u rezultatima), pokušati puni basic-pitch s TensorFlowom **samo za admin**, u posebnom okruženju (`.venv-pitch-tf`). Korisnici bi tada do daljnjeg imali Lead gitaru samo ako ONNX radi.

### Raspored na vratu
- **Izabrano (Elvis, plan faze 11): Viterbi preko položaja ruke.**
- Odbačeno za sada: poboljšati pohlepni izbor dodatnim pravilima. On ne može gledati unaprijed, a baš to traži lak raspored (ostati u poziciji ako sljedeće note to dozvoljavaju).
- Odbačeno za sada: učenje iz GP-a. To je kasniji korak; ova faza daje mjeru prema kojoj će se učenje porediti.

## Kako radi

### 0. Proba (prije koda, kratko)
1. Instalirati basic-pitch u `.venv-sep` (`--no-deps` + lake zavisnosti) i pokrenuti ga na `work/batch2/Gibonni - Libar/stems_model/guitar.wav` preko ONNX-a. Provjeriti:
   - da ne traži TensorFlow;
   - da radi s numpy 2;
   - koliko traje na CPU-u.
2. Ako ne radi, napraviti `.venv-pitch` (numpy 1.26, onnxruntime). Ako ni to ne radi, javiti Elvisu prije TensorFlow rezerve.
3. Nalaz se upisuje u `docs/trening-modela/note-i-vrat.md`.

### 1. Note gitare: `tools/note_gitare.py` (poseban proces u `.venv-sep`)
- **Ulaz:** gitarska traka iz `work/<pjesma>/stems_model/guitar.wav` (becruily ili Demucs, kako je `razdvoji.py` odabrao), a ako ne postoji, `stems/guitar.wav`.
- **Izlaz:** `work/<pjesma>/note_gitare.json` sa sirovim notama basic-pitcha. Svaka nota ima početak, kraj, MIDI ton i jačinu (amplitudu iz modela), plus verziju alata i parametre. Format je mali i stabilan, a engine ga čita.
- **Parametri** basic-pitcha (prag onseta i note, najkraća nota, opseg tona) idu u novi `GuitarNoteParams` u `engine/config.py`. Alat ih dobija iz iste konfiguracije (`--config`), pa ih agent za trening kasnije može podešavati.
- **Opseg:** E2 (MIDI 40) do D6 (MIDI 86, 22. prag na e žici). Note ispod ili iznad se odbacuju, ne preklapaju se u oktavu. Lead gitara zato ima vlastiti `lead_max_fret = 22` (solo dionice Queena, Libra i Pink Floyda idu preko 17. praga), a Vokal i Bas zadržavaju `max_fret = 17`. Vrat se već sam širi prema najvišoj noti (`neckFrets`). (Odluka builder checka, Claude.)
- **CLI:** `python -m tools.note_gitare "<pjesma>" --training … --work … [--config …] [--progress]`. Napredak ide u JSON kao kod ostalih koraka (`{"korak","gotovo"}`).
- **Čišćenje** (u engineu, ne u alatu, da se može podešavati bez ponovnog pokretanja modela):
  - spojiti fragmente iste visine razmaknute manje od par okvira;
  - odbaciti note slabije od praga;
  - ograničiti broj nota koje zvuče zajedno na 6, zadržavajući najjače.

### 2. Engine: slojevi u `analysis.json`
- `notes` ostaje **Vokal** (isti ključ, da stari fajlovi rade), uz `c` (sigurnost 0–1, medijan pyin vjerovatnoće note).
- Nov ključ **`lead`**: note iz `note_gitare.json` poslije čišćenja, s `c` iz jačine (normirano po pjesmi, npr. prema 95. percentilu) i položajima iz novog rasporeda. Ako `note_gitare.json` ne postoji, `lead` je prazan, a sloj kaže zašto.
- `bass` ostaje, raspoređen novim algoritmom (jedna nota u trenutku).
- `analyze_stems` dobija putanju do `note_gitare.json` (`work_dir/note_gitare.json`, pored `stems_model/`). `python -m engine analyze-stems <stems>` je čita ako postoji.
- Format note: `{s, e, p, gp, str, fret, c}`. `c` se dodaje u `desktop/player.py` `NOTE_KEYS`. Nota bez `c` (stari fajl) se čita kao sigurna (`c = 1`).

### 3. Raspored na vratu: `engine/fretboard.py`
Note se grupišu u **događaje**: note čiji su počeci unutar `chord_window` (oko 30 ms) zvuče zajedno.

Za svaki događaj se nabroje mogući hvatovi:
- svaka nota dobija (žicu, prag) u opsegu `max_fret`;
- note su na različitim žicama;
- raspon pritisnutih pragova (bez praznih žica) je najviše `span` (4), a iznad `span_high_from` (12. praga) najviše `span_high` (5);
- svaki hvat ima položaj ruke: najniži pritisnuti prag, ili prethodni položaj ako su sve žice prazne.

Ako događaj ima više nota nego što stane (više od 6, ili nema hvata u rasponu), izbacuju se najslabije note, po `c`, dok hvat ne postoji. Izbačene note ostaju u sloju bez žice i praga i ne crtaju se na vratu.

**Viterbi** ide kroz događaje i bira niz hvatova s najmanjim ukupnim troškom:
- **pomak ruke:** `shift_weight × |položaj − prethodni položaj|`, umanjeno ako je pauza između događaja duga (`shift_rest`: nakon pauze se ruka slobodno premješta);
- **raspon unutar hvata:** `stretch_weight` × (raspon − 1);
- **preskakanje žica** unutar hvata (rupe između korištenih žica, osim kod praznih): `skip_weight` po žici;
- **prazna žica van prve pozicije:** `open_penalty` kad je položaj iznad `open_penalty_above` (kao danas);
- **sklonost položaju:** `pref_weight × |položaj − pref|` (`melody_pref`, `lead_pref`, `bass_pref`), slabije nego danas, samo da prekine neriješene slučajeve;
- **broj mogućnosti** se ograničava (najviše `max_options` hvatova po događaju, najjeftiniji po lokalnom trošku), da Viterbi ostane brz i na 3 000 nota.

Svi parametri idu u `FretParams` (JSON preko `--config`, nepoznat ključ je greška). Pohlepni algoritam ostaje u kodu kao `assign_positions_greedy` samo za mjerenje prije/poslije, dok Elvis ne prihvati novi.

Bas koristi isti Viterbi s jednom notom po događaju, uz `fold_bass` kao danas. Štim je parametar (`tuning`), pa mjera na GP trakama s drugim štimom (Pink Floyd Lead Guitar 1 je D G D G B D) koristi štim te trake.

### 4. GP poravnat sa snimkom: `tools/gp_poravnaj.py` (admin, `.venv`)
- **Ulaz:** `training/batch2/<pjesma>/pjesma.gp3|gp4|gp5` (PyGuitarPro) i `audio.mp3`, odnosno trake iz `work/batch2/<pjesma>/`.
- **Razmotavanje:** taktovi redom sviranja, s ponavljanjima (`repeatClose` = broj ponavljanja) i alternativnim završecima (`repeatAlternative`). GP3/GP4 nemaju D.S./Coda, a GP5 se provjeri i javi upozorenje ako ih ima.
- **Vrijeme GP-a:** tikovi → sekunde po GP tempu, s promjenama tempa iz mix tabele.
- **Chroma:**
  - GP chroma po okviru iz nota svih ne-bubanj traka, težinski po trajanju;
  - audio chroma iz mixa istim CQT postupkom kao engine, isti hop.
- **DTW:** `librosa.sequence.dtw` s podnizom (`subseq=True`), jer GP kod Valentina, Hanke i Ipak poželim pokriva samo dio snimka. Ograničenje nagiba sprečava preskakanje cijelih dijelova.
- **Fino:** početak svake note se primakne najbližem onsetu u traci tog instrumenta (gitara, bas ili vokal prema mapi traka), do ±50 ms; inače ostaje DTW vrijeme.
- **Pomak štima:** transpozicija između GP-a i snimka se nađe kao kod nacrta akorada (Haris i Parni Valjak +2, Queen +1). Note se pomjere, žica i prag ostaju iz GP-a, uz oznaku da je snimak u drugom štimu.
- **Kvalitet po taktu:** za svaki GP takt sličnost chrome duž puta. Takt ispod praga dobija `"ok": false` i ne ulazi u mjere, pa dijelovi koje snimak ima, a GP nema (ili obrnuto), ne kvare rezultat. Taktovi van dijela koji je Elvis potvrdio (Hanka posle 1:40) se ne isključuju automatski, ali se u tabeli vidi koliki dio pjesme je mjeren. Pjesma kojoj je ispod praga više od polovine taktova dobija `"uspjelo": false` i ne ulazi u mjere. (Odluka builder checka, Claude.) Johnny je poznat kao vjerovatno druga verzija i služi kao kontrola da prag radi. Prag se podesi na Đurđevdanu i Hanki do 1:40, jer su ih Elvis i GP potvrdili na uho.
- **Mapa traka:** koja GP traka je Vokal, Lead gitara, ostala gitara ili Bas. Ide u `docs/trening-modela/gp-trake.json` (samo nazivi i indeksi traka, bez nota; commituje se). Prvi prijedlog iz pregleda:
  - **Vokal:** Đurđevdan „Glas“ (i „Melodija“ kao druga), Ispod palme „Glas“, Queen „Vocal“.
  - **Lead gitara:** Libar „Solo Guitar“ i „Guitar Fills“, Pink Floyd „Lead Guitar 1“, Queen „Dist. Lead“ i „Clean Lead“.
  - **Ostale gitare** (za mjeru rasporeda i za „cijela gitara“ mjeru Lead gitare): Johnny, Ipak poželim, Smak Profesor, Toma, Valentino, Parni Valjak, Haris, Hanka; Libar i Pink Floyd akustične, Queen „Rhy. Guitar“.
  - **Bas:** sve trake s 4 žice.
- **Izlaz:** `work/batch2/<pjesma>/gp_poravnat.json` s vremenima taktova i notama po traci (`s, e, p, str, fret`, štim trake) i kvalitetom. **Ostaje u `work/` i nikad se ne commituje**, jer je to praktično GP tab. U `ground_truth/` ne ide ništa iz GP-a u ovoj fazi.

### 5. Mjere: `tools/mjeri_note.py` (admin)
Za pjesme s uspjelim poravnanjem:
- **Note:** `mir_eval.transcription` (početak ±50 ms, ton ±50 centi, bez kraja), uz preciznost, odziv i F1. Druga mjera je ista uz toleranciju oktave (oktava kod gitare je često pitanje traka, ne greška ruke).
  - **Vokal:** pyin na `vocals.wav` prema GP vokalu; basic-pitch na `vocals.wav` samo kao poređenje, ako proba pokaže da ima smisla.
  - **Lead gitara:** basic-pitch na `guitar.wav` prema (a) lead trakama i (b) svim gitarskim trakama zajedno, jer Lead gitara kroz cijelu pjesmu svira i ritam. Za usporedbu i pyin na `guitar.wav` (monofona osnova).
  - Mjera po sigurnosti: F1 posebno za note s `c` iznad i ispod praga prigušivanja, da se vidi razdvaja li prigušivanje dobre note od loših.
- **Raspored na vratu**, bez zvuka: GP note s vremenima iz GP-a (ne iz snimka) idu kroz pohlepni i Viterbi raspored, sa štimom trake. Mjeri se:
  - udio nota na istoj žici i pragu kao u GP-u;
  - udio događaja u istoj poziciji ruke (±1 prag);
  - prosječni i najveći skok ruke;
  - broj hvatova preko raspona.
  To je po trakama i ukupno, staro prema novom. Mjeri se samo na gitarskim trakama (6 žica, štim trake). Bas se u playeru prikazuje oktavu više na gitarskom vratu, a GP bas je tab za bas gitaru s 4 žice, pa se žica i prag ne mogu porediti. Za bas se mjere samo skokovi ruke i hvatovi preko raspona, staro prema novom. (Odluka builder checka, Claude.)
- **Izlaz:** tabela u konzolu i `--md` za `docs/trening-modela/note-i-vrat.md`, samo brojke i nazivi pjesama, bez nota.
- Sinan ne ulazi (nema GP-a ni tako).

### 6. Desktop: koraci posla
- `commands_for("analiza")` dobija korak **`gitara`** (`.venv-sep -m tools.note_gitare`) između razdvajanja i akorada: `[razdvajanje?] + gitara + akordi`.
- Ako basic-pitch nije instaliran, korak se preskače uz upozorenje u logu. Analiza ide dalje, a Lead gitara javlja „Note gitare nisu izračunate“.
- `view.ts` `COMMAND` i `STEP` dobijaju naziv koraka („Note gitare“).
- **Korisnička verzija** (`make_commands`): engine u korisničkom načinu već radi u istom Pythonu kao razdvajanje (`rt.sep_python()`), pa se korak dodaje isto. Da li korisnička instalacija nosi basic-pitch, provjerava se pri sljedećem major izdanju (`tools/paket.py`). Do tada se korak preskače kad paket nije tu.

### 7. Player
- `types.ts`: `Layer = "akordi" | "vokal" | "lead" | "bas"` (plus `"gp"` samo u adminu); `PlayerData` dobija `lead` i neobavezan `gp`; `Note` dobija `c`.
- `layers.ts` `LAYERS`, redom:
  - Akordi;
  - **Vokal** (#FF8A3D, narandžasta kao dosadašnja Melodija);
  - **Lead gitara** (nova boja, prijedlog #E8C547, topla žuta koja se razlikuje od narandžaste i cijan; Elvis potvrđuje na pregledu);
  - Bas (#4FC3D9).
  - Poruke za prazan sloj su po sloju, a `layerNotes` dobija `lead`.
- **Prigušivanje:** granica `nesigurno` je posebna za svaki sloj, jer pyin vjerovatnoća (Vokal) i jačina iz basic-pitcha (Lead gitara) nisu na istoj skali. Obje se postave prema mjeri iz koraka 5 (F1 iznad i ispod granice računa se za oba sloja). Ako kod Vokala granica ne razdvaja dobre note od loših, Vokal ostaje bez prigušivanja. Granice idu u `analysis.json` uz sloj (iz `GuitarNoteParams` i `NoteParams`), da ih player ne mora znati. (Odluka builder checka, Claude.) Nota s `c` ispod granice svog sloja crta se na vratu, u tabu i u Fokusu s oko 35 % neprozirnosti i bez sjaja. Sigurne note izgledaju kao danas. Granica se podešava prema mjeri iz koraka 5.
- `neck.ts` `LAYER_WORD` i `neckFrets` uzimaju sve slojeve s notama (`[notes, lead, bass]`), a `Player.svelte` L64 isto.
- **Sačuvan izbor sloja** `"melodija"` (localStorage ili stanje pjesme) se pri čitanju pretvara u `"vokal"`.
- **Drugi tonalitet:** player ga još nema (stavka 9 u `CLAUDE.md`). Pravilo „Melodija i Bas samo u originalnom tonalitetu“ važi i za Vokal i Lead gitaru kad se drugi tonalitet napravi; u ovoj fazi nema koda za to.
- **Admin sloj „GP (referenca)“:** postoji samo u admin programu i samo kad pjesma ima `gp_poravnat.json` s `"uspjelo": true`. Mali izbornik traka GP-a (podrazumijevana je prva Lead traka, inače prva gitarska). Note se crtaju sa žicom i pragom iz GP-a, neutralnom bojom. `desktop/player.py` ga dodaje u `player_data` samo u admin načinu. Server i objava ga nikad ne vide: `desktop/objava.py` ne šalje note, a to ostaje tako.

### 8. Dokumenti
- `docs/trening-modela/note-i-vrat.md`: proba basic-pitcha, kvalitet poravnanja GP-a po pjesmi i tabele mjera prije/poslije.
- `docs/trening-modela/README.md`: sekcija „Melodija i bas kao Guitar Pro“ dobija stanje: referenca postoji, mjera postoji.
- `CLAUDE.md`, stavka 12 B: urađeno, kratko i s putanjama. Opis „Melodija“ u dizajnu i „Dogovorena pravila“ (vrat prikazuje samo jedan sloj: Akordi, Vokal, Lead gitara ili Bas) se ažurira.
- Design canvas se ne mijenja u ovoj fazi. Elvis odlučuje da li i kada.

## Testovi
- `tests/test_fretboard.py`:
  - istovremene note uvijek na različitim žicama;
  - raspon poštovan (4 i 5 iznad 12. praga);
  - niz u jednoj poziciji ne skače;
  - prazna žica van prve pozicije se izbjegava;
  - nemoguć hvat odbacuje najslabiju notu;
  - bas i dalje dobija poziciju;
  - drugi štim;
  - stari test golden_synth i dalje prolazi ili se svjesno ažurira, uz objašnjenje u commitu.
- `tests/test_gp_poravnaj.py`: razmotavanje ponavljanja i alternativa na sintetičkom GP-u (PyGuitarPro piše mali gp5 u tmp) i tempo mapa. DTW na sintetičkom slučaju (isti niz rastegnut 10 %) vraća vremena unutar tolerancije.
- `tests/test_note_gitare.py`: čišćenje nota (spajanje fragmenata, prag, najviše 6 istovremenih) na ručnim podacima, bez modela.
- `tests/desktop/test_jobs.py`: korak `gitara` u analizi; preskakanje kad basic-pitch nije instaliran.
- `tests/desktop/test_player.py`: `lead` i `c` u `player_data`; stari `analysis.json` bez `lead` i `c` radi; `gp` samo u adminu.
- `app`: `layers.test.ts` (četiri sloja, `lead`, pretvaranje `"melodija"` u `"vokal"`), prigušivanje u `neck.test.ts` i `tab.test.ts`.
- Ručno u programu (`python -m desktop`), u pregledniku: Libar s novim slojevima i GP referencom.

## Redoslijed rada
1. Proba basic-pitcha (korak 0) i zapis nalaza.
2. Viterbi raspored + mjera rasporeda na GP trakama (bez zvuka). Prva tabela prije/poslije.
3. GP poravnanje + admin sloj GP, pa Elvis provjeri Đurđevdan i Libar na uho.
4. `note_gitare` + engine `lead` + korak posla.
5. Mjere nota (pyin i basic-pitch) i podešavanje praga prigušivanja.
6. Player: slojevi Vokal i Lead gitara, prigušivanje.
7. Dokumenti, pregled koda, Elvis odlučuje o spajanju.

Svaki korak ide na grani `faza11b-vrat`, s testovima (`.venv\Scripts\python -m pytest`, `npm test` u `app/`). Commit i spajanje idu samo uz Elvisovo odobrenje, a push na GitHub nikad bez njega.

## Šta je ostavljeno izvođaču
- Tačne vrijednosti troškova u `FretParams` (početne vrijednosti, pa podešavanje na mjeri GP rasporeda, bez pretjerivanja na jednoj pjesmi).
- Normiranje `c` za basic-pitch i pyin, ako mjera pokaže bolji način od predloženog.
- Prag kvaliteta GP poravnanja i ograničenje nagiba DTW-a.
- Izgled izbornika GP traka u admin playeru (mali, uz prekidač slojeva).

## Kako je urađeno (2026-12-10, grana `faza11b-vrat`)

Mjere i tabele su u `docs/trening-modela/note-i-vrat.md`.

- **Raspored na vratu** (`engine/fretboard.py`): Viterbi preko položaja ruke. Stanje je prozor ruke h … h + raspon − 1, a ne najniži prag hvata, jer bi se inače svaki prag unutar boksa brojao kao pomak ruke. Na GP gitarama raspored ima 85,8 % iste žice i praga (prije 61,5 %), uz `lead_pref` 1 i `hold_pref_weight` 0,2. `melody_pref` (Vokal) ostaje 7, jer za vokal nema GP reference.
- **GP poravnanje** (`tools/gp_poravnaj.py`): DTW radi na 10 okvira u sekundi, a ne na hopu engine-a, jer bi matrica za pjesmu od 5 minuta imala oko 200 miliona ćelija. Pomak tonaliteta se bira iz četiri najbolja kandidata profila i nule, po sličnosti DTW puta. Poravnanje ne uspijeva na Tomi (25 %) i na „Ipak poželim“ (41 %), a uspijeva na Johnnyju. Kapodaster je uračunat u štimanje.
- **GP sloj u playeru** (samo admin): prikazuje se samo kad je poravnanje uspjelo, bez nota iz loših taktova. Nikad se ne prigušuje.
- **Note gitare:**
  - Ista nota s razmakom 0 je novi udarac, a ne komad iste note. Spajanjem tih parova Libar je gubio pola nota.
  - Note se pišu po trakama: `{"trake": {"guitar": ..., "guitar_a": ..., "guitar_b": ...}}`. Stari format s ključem `notes` čita se kao traka `guitar`.
- **Prigušivanje:** vokal 0,4 (Elvis 2026-12-10), gitara 0,5. Nesigurne note gitare imaju F1 0–4 %, sigurne 5–19 %.
- **Player:** loša nota u `analysis.json` se preskače i više ne ruši player (sitnica iz faze 7).
