# Tekst uz pjesmu: pjevaj i sviraj uz akorde iznad riječi (dizajn)

Datum: 2026-12-09. Mockupi su na platnu „GuitarLab: dizajn playera“ (https://claude.ai/artifact/GHKdCKYZfC1sGnsGAnpuuU), u redu „Tekst uz pjesmu“: Player na Play, editor u pogledu „Uz pjesmu“, Fokus, tablet i mobitel. Ispod je red „Tekst u pogledu Uz pjesmu“: pjesma bez teksta (zalijepi, .lrc, poravnaj s vokalom), kucanje uz pjesmu i granice riječi. Ovaj spec gradi na fazi 11A (`docs/superpowers/specs/2026-12-09-faza11-tekst-bez-akorada-design.md`), koja daje vremena riječi (`work/<pjesma>/rijeci.json`).

## Namjera
Poravnanje teksta s vokalom sad radi dovoljno dobro (`provjera_teksta.html` za Bajagu, varijanta „AKORDI v4 · medium · model · hr · fix“). Tek s tim ima smisla prikaz u kojem tekst teče uz pjesmu, a riječ koja se pjeva i akord koji svira svijetle. Elvis to vidi kao „najbolji sing along / play along video“.

Važan razlog: i kad model griješi u akordima, korisnik ih ispravi po svom i odmah vježba uz pjesmu. Zato prikaz i ispravka moraju biti blizu jedno drugom, a ispravka brza.

## Ciljevi
1. U playeru na Play tekst teče: trenutni stih je istaknut, riječ koja se pjeva se boji, a akord iznad riječi svijetli dok svira.
2. U editoru postoji isti prikaz u kojem se akordi i riječi mogu kliknuti i ispraviti. Poslije ispravke se nastavlja svirati s istog mjesta.
3. Fokus koristi isti tekst, krupno.
4. Vremena riječi se pamte uz pjesmu i idu uz objavljenu verziju, pa web, tablet i mobitel boje riječ po riječ bez Whispera.

## Šta nije u ovom poslu
- Whisper u korisničkoj instalaciji. To se odlučuje u fazi 11A.
- Transpozicija melodije i basa. Drugi tonalitet radi kao i do sada: akordi iznad teksta se transponuju, a tekst ostaje isti.
- Mobitel i tablet player na webu kao cjelina (faza 9). Ovaj spec samo određuje kako se tamo prikazuje tekst.

## Šta bi bio neuspjeh i kad tehnički radi
- Boja riječi kasni ili žuri, pa pjevanje uz tekst smeta umjesto da pomaže.
- Prozor skače ili se trese dok skroluje, pa se stih ne može čitati.
- Korisnik ne nađe kako da ispravi pogrešan akord, ili ispravka traži da zaustavi i izgubi mjesto.
- Prikaz ne radi bez vremena riječi (korisnik bez Whispera, starija pjesma), pa korisnik dobije prazan ili mrtav tekst.
- Tekst pjesme dospije u `ground_truth` (nikad ne smije).

## Odluke (Elvis, 2026-12-09)
- **Player:** prozor teksta u playeru (pristup A), **bez vremena lijevo**. Istaknuti su trenutni stih, riječ i akord. Vrat i tab ostaju ispod.
- **Ispravke:** u editoru, u novom pogledu **„Uz pjesmu“** (pristup B), pored pogleda Tekst i Precizno. Iz playera „Ispravi ovdje“ otvara editor na istom mjestu, a „Nazad u player“ vraća tamo gdje si stao.
- **Vremena riječi** se pamte uz pjesmu i idu uz objavljenu verziju, da ih imaju web i ostali uređaji.
- **Uredi tekst ide u pogled „Uz pjesmu“** (Elvis, isti dan): poseban ekran Uredi tekst se ne gradi. Zalijepi tekst, uvoz `.lrc`, poravnanje s vokalom, kucanje uz pjesmu i granice riječi su alati u pogledu „Uz pjesmu“ (tačka 5b).
- **Boje:** riječ koja se pjeva i otpjevane riječi su narandžaste (#FF8A3D), buduće krem. **Akordi su krem**, a trenutni akord je krem pločica s tamnim slovima (kao izabrani dio u toku pjesme). Cijan ostaje samo za bas. (Prototip je imao cijan akorde; Elvis je izabrao krem.) **Napomena (Elvis, isti dan):** trenutni akord možda bude cijan (#4FC3D9), radi upečatljivosti; isprobava se poslije. Zato je boja pločice trenutnog akorda jedna CSS varijabla (npr. `--chord-now`), u playeru i u Fokusu, pa se cijan isproba jednom izmjenom.

## Pristupi koje smo razmotrili
**Gdje u playeru:**
- **A. Prozor teksta u playeru (izabrano).** Panel teksta od 2 reda postaje prozor od oko 7 redova koji se sam pomjera, a vrat i tab su ispod. Prati pravilo „Play svira u punom playeru, vrat i tab uživo“, a čist pogled već postoji (Fokus).
- B. Poseban pogled „Tekst“ u playeru, s prekidačem između teksta i vrata. Čišće je za pjevanje, ali se vrat i tekst ne vide zajedno, a to dupla Fokus.

**Gdje se ispravlja:**
- A. Direktno u playeru, kroz mali meni na pauzi. Brzo je, ali se logika uređivanja (spremanje, istorija, Predlaganje, potvrda) gradi na dva mjesta.
- **B. U editoru, pogled „Uz pjesmu“ (izabrano).** Uređivanje ostaje na jednom mjestu, a editor i sam svira, pa se vježba i dok se ispravlja.

**Kako se pamte vremena riječi** (moj izbor):
- Samo sekunde: dovoljno za vlasnikov snimak, ali drugi korisnik ima drugi snimak (Tvoj snimak, faza 8).
- **Sekunde lokalno, a u objavljenoj verziji položaj u taktu (izabrano).** Server ionako vodi akorde po taktovima, a `beat_map` daje sekunde taktova za vlasnikov snimak. Riječ zapisana kao „takt 12, od dobe 2,4 do 3,1“ radi na svakom snimku poravnatom po taktovima.

## Kako radi

### 1. Podaci u playeru
- `desktop/player.py` uz `lines` šalje i vremena riječi. Za svaki stih to je lista `{s, e, p}`, jedna po riječi iz `lyric` (riječi su razdvojene razmakom), ili `null` kad za stih nema vremena.
- Izvor je `work/<pjesma>/rijeci.json` (faza 11A). Njegov `line` je redni broj stiha u `tekst.txt`. Stihovi iz `akordi.txt` (bez instrumentalnih redova) idu istim redom. Spajaju se po redu stihova i provjeravaju po riječima (mala slova, bez interpunkcije).
- Stih čije se riječi ne poklapaju (tekst je u međuvremenu ispravljen) dobija vremena samo za riječi koje su ostale iste, a ostale procjenjuje po pravilu iz tačke 2. Ništa ne puca.
- Riječ s malim `p` (ispod 0,3, kao u prototipu) nosi oznaku `low`. Oznaka se vidi samo u editoru.

### 2. Kad vremena riječi nema
Korisnik bez Whispera ili pjesma bez `rijeci.json` i dalje dobija tekst koji teče:
- stih je istaknut od svog prvog do zadnjeg akorda;
- riječ ispod akorda počinje kad akord počne, a riječi između dva akorda se ravnomjerno rasporede između njih;
- stih bez akorda samo se istakne kao cjelina.

Procjena je slabija od pravog poravnanja, ali tekst nikad nije mrtav.

### 3. Player: prozor teksta (komponenta umjesto `Lyrics.svelte`)
- Prozor prikazuje 2 stiha prije trenutnog i 4 poslije. Kad je vrat sakriven, prikazuje 3 prije i 7 poslije, s malo većim slovima.
- Stilovi stihova:
  - trenutni stih: podloga panela i okvir;
  - prošli stihovi: prigušeni (oko 45 %);
  - sljedeći stihovi: puni, pa sve blijeđi.
- Riječi:
  - otpjevane i riječ koja se pjeva su narandžaste;
  - riječ koja se pjeva je narandžasta pločica s tamnim slovima;
  - buduće riječi su krem.
- Akordi su u fontu Big Shoulders, krem. Trenutni akord je krem pločica.
- Nesiguran akord ima isprekidani okvir i „?“, kao i do sada.
- Naziv dijela (STROFA 1, REFREN) je mali natpis verzalom iznad prvog stiha dijela. Iznad prozora je natpis „Tekst · Strofa 1, stih 2 od 4“.
- Instrumentalni dio je red taktova `| Bm | F# | E7 | Bm |` u kojem svijetli takt koji svira.
- Klik na stih skače malo prije njega i svira dalje.
- **Prati pjesmu:** prozor sam drži trenutni stih na sredini. Kad korisnik sam skroluje, praćenje stane, a dugme „Vrati na trenutni stih“ ga vraća.
- Uz `prefers-reduced-motion` skrolovanje je bez animacije. Prozor ima `aria-live="off"`, da čitač ekrana ne čita svaku riječ.
- „Ispravi ovdje“ otvara editor, pogled „Uz pjesmu“, na trenutnom stihu i vremenu.
- Dugme „Uredi akorde“ u zaglavlju postaje „Uredi akorde i tekst“.

### 4. Fokus
Fokus mijenja dva reda teksta istim prozorom, krupno: trenutni stih oko 46 px, ostali 32 px, 1 stih prije i 4 poslije. Gore ostaju:
- Sada / Sljedeće;
- doba u taktu;
- traka akorada koja teče (u slojevima Melodija i Bas tonovi, kao danas).

Dolje su pauza i stop. Ostala pravila Fokusa se ne mijenjaju.

### 5. Editor: pogled „Uz pjesmu“
Novi pogled stoji pored pogleda Tekst i Precizno i radi nad istim sadržajem. Šta se promijeni u jednom pogledu, vidi se u ostala dva.
- **Sviranje:**
  - Play i pauza (razmaknica), brzina, a uz svaki stih „Sviraj od ovog stiha“.
  - Prikaz cijele pjesme, ne prozor. Trenutni stih je istaknut i prati se dok svira.
- **Klik na akord** zaustavi pjesmu i otvori panel ispod stiha:
  - polje s oznakom;
  - prijedlozi analize (npr. E7 / E / Em);
  - Poslušaj, „Na riječ lijevo“ / „Na riječ desno“ (i povlačenje mišem), Obriši;
  - „Potvrdi i sviraj dalje“.
- **Prečice i snimanje akorda:**
  - strelice ← → pomjeraju označeni akord, Enter potvrđuje;
  - nova oznaka se upisuje u `akordi.txt` u tonalitetu teksta (postojeće pravilo);
  - pomjeranje mijenja kolonu akorda iznad nove riječi.
- **Klik na riječ:**
  - ispravka teksta riječi;
  - početak riječi „ranije“ / „kasnije“ (korak 0,05 s), uz Poslušaj riječ;
  - „Dodaj akord iznad“. „+“ iznad riječi bez akorda radi isto.
- **Ručno pomjerena vremena riječi** pamte se u `rijeci.json` s oznakom `rucno: true`. Ponovno poravnanje ih ne prepisuje.
- **Klik na takt** u instrumentalnom dijelu mijenja akord tog takta.
- **Bočni paneli:**
  - „Nesigurni akordi“ (Poslušaj / Pokaži u tekstu / Potvrdi);
  - „Riječi za provjeru“ (tačkasto podvučene, samo u editoru);
  - kratko „Kako“;
  - stanje spremanja s linkom na istoriju izmjena.
- **Načini rada:** Uređivanje, Predlaganje i Pregled prijedloga rade i u ovom pogledu. U Predlaganju izmjena postaje prijedlog: precrtan stari akord, istaknut novi.
- **Nazad u player** vraća na isto vrijeme.
- **Korisnički program:** editor je danas skriven korisniku (`!isUser()` u `Player.svelte`). Ovaj posao ga otvara za korisnikove vlastite pjesme, u načinu Uređivanje. Admin dijelovi ostaju samo u admin programu: Potvrdi za `ground_truth`, pogled Precizno s granicama teksta i „Pripremi pregled“. Ispravke korisnika idu na server kao podaci za trening, po postojećem pravilu i uz isti prekidač u postavkama.

### 5b. Tekst pjesme u pogledu „Uz pjesmu“ (umjesto ekrana Uredi tekst)
Traka alata iznad teksta: **Zalijepi tekst**, **Uvezi .lrc**, **Kucaj uz pjesmu**, **Granice riječi**. Sa strane je „Stanje teksta“, s brojem stihova po stanju: Poravnato, ? Provjeri, Iz kucanja, Čeka.
- **Pjesma bez teksta:**
  - polje za tekst: jedan stih po redu, prazan red odvaja dio, `[Refren]` nije obavezan;
  - glavno dugme je „Poravnaj s vokalom“. To je tok faze 11A (izdvajanje vokala, vremena riječi, akordi iznad riječi), s napretkom u koracima;
  - na kraju stoji poruka (npr. „41 riječ ima vrijeme, 2 su za provjeru“) i „Pogledaj uz pjesmu“;
  - kad nema modela za tekst (korisnik bez Whispera), ponude se Kucaj uz pjesmu i `.lrc`.
- **Uvoz `.lrc`:** daje tekst i početak svakog stiha. Riječi u stihu se procijene ravnomjerno do sljedećeg stiha ili akorda, a stih dobija stanje „Iz kucanja“.
- **Kucaj uz pjesmu** (Elvis, 2026-12-09: prvenstveno za akorde, ali može i za stihove): prekidač „Šta kucaš: **Akordi** | Početak stihova“, a zadano je Akordi.
  - **Akordi:**
    - Pjesma svira, a tekst s akordima iznad riječi je isti kao u pogledu „Uz pjesmu“. Sljedeći akord je istaknut narandžastim okvirom, kucnuti dobijaju kvačicu, a oni koji čekaju su prigušeni. Instrumentali su redovi taktova, isto.
    - **Razmaknica** (ili veliko dugme „Razmaknica: F# počinje sada“): sljedeći akord u nizu počinje sada. Oznaka ostaje, mijenja se samo vrijeme.
    - **Brojevi 1–7** su paleta akorada pjesme (svi akordi koji se u njoj javljaju, „+ novi“ dodaje drugi). Pritisak znači „ovaj akord počinje sada“ i zamjenjuje oznaku sljedećeg akorda, pa se oznaka i vrijeme isprave u jednom prolazu.
    - **Poravnaj na dobu** je zadano uključeno: udarac se privuče na najbližu dobu ili pola dobe iz `beat_grid`, jer ljudsko kucanje uvijek malo kasni. Isključuje se za sinkope. Ispod dugmeta je poruka, npr. „E7 kucnut, pomjeren +0,07 s na najbližu dobu“.
    - Tačke dobe u taktu služe kao vodič.
    - **Backspace** poništava zadnji udarac. Brzina 75 % olakšava kucanje.
    - Kucnuti akord stane iznad riječi koja se pjeva u tom trenutku, po pravilu iz faze 11A (u pauzi ide na sljedeću riječ). Upisuje se kao i svaka izmjena u editoru: oznaka u `akordi.txt`, a vrijeme u traku akorada (isto kao pomjeranje akorda u pogledu Precizno).
    - Dio se ponovo kuca klikom na stih („Sviraj od ovog stiha“): kucanje nastavlja od prvog akorda tog stiha i prepisuje stara vremena.
    - „Završi kucanje“ vraća u pogled „Uz pjesmu“.
  - **Početak stihova** (kad nema modela za tekst):
    - pjesma svira, a stih koji čeka je istaknut („Kucni kad počne ovaj stih“);
    - razmaknica označi početak stiha, Backspace vraća zadnji;
    - kucnuti stihovi postaju narandžasti i dobijaju stanje „Iz kucanja“, a riječi u njima se procijene;
    - „Završi kucanje“ vodi u Granice riječi.
- **Granice riječi:**
  - klik na stih otvara vokalnu traku tog stiha (oblik talasa) s riječima kao blokovima i oznakom gdje pjesma svira;
  - izabrana riječ dobija ivice koje se povlače, uz dugmad „ranije / kasnije“ za početak i kraj (0,05 s);
  - nesigurna riječ ima isprekidan okvir;
  - uz to su Poslušaj stih i „Poravnaj ponovo ovaj stih“.
  - Ručne izmjene nose `rucno: true` (tačka 5).
- Klik na riječ u običnom pogledu (tačka 5) i dalje ispravlja jednu riječ, a Granice riječi služe za cijeli stih.
- **Snimanje:**
  - tekst ide u `tekst.txt` (admin, faza 11A) i `akordi.txt` kao do sada;
  - vremena idu u `rijeci.json`;
  - stanje stiha (`poravnato`, `provjeri`, `kucnuto`) je polje uz riječi u `rijeci.json` (npr. `izvor: "whisper" | "kucanje" | "lrc" | "rucno"` po riječi).

### 5c. Objašnjenja i vodič (Elvis, 2026-12-09)
- **Ikona ⓘ** (Material Symbols `info`, prigušena) stoji uz svaku kontrolu čija upotreba nije očigledna:
  - **„Uz pjesmu“:** pogled, panel akorda, panel riječi;
  - **„Tekst“:** polje za tekst, Poravnaj s vokalom, Kucaj uz pjesmu, Uvezi .lrc;
  - **Kucanje:** Šta kucaš, tekst s akordima, razmaknica, paleta, Poravnaj na dobu, doba u taktu, Poništi zadnji, Završi kucanje;
  - **Granice riječi:** vokalna traka, ranije / kasnije, Poravnaj ponovo ovaj stih, Stanje teksta;
  - **Player:** Prati pjesmu, Ispravi ovdje.
- **Ponašanje:**
  - Objašnjenje se otvori na prelaz mišem i na fokus tastaturom (Tab), a zatvara se kad miš ili fokus odu.
  - Ikona je pravo dugme s `aria-label` „Kako se koristi: …“ i `aria-describedby` na objašnjenje (`role="tooltip"`).
  - Objašnjenje je krem kartica s tamnim tekstom i strelicom prema kontroli. Ima naslov (naziv kontrole) i jednu do tri rečenice: šta radi i kad se koristi, uz prečicu ako je ima.
- **Vodič „Kako se koristi“:**
  - Dugme u traci alata pokreće vodič koji prolazi kroz objašnjenja trenutnog alata, jedno po jedno („2 od 6“, Dalje / Preskoči / Završi).
  - Pri prvom otvaranju kucanja vodič krene sam. Pamti se po korisniku i alatu (lokalno), pa se ne ponavlja.
  - Promjena alata ili mete kucanja gasi vodič.
- **Tekstovi** su u mockupima na platnu (ekrani „Uz pjesmu“, kucanje, granice riječi, editor i player) i služe kao polazište za implementaciju.
- **Tablet i mobitel:** nemaju prelaz mišem, pa ⓘ otvara objašnjenje dodirom, a drugi dodir ga zatvara. Vodič na njima nije potreban jer ne uređuju.

### 6. Tablet, mobitel i web
- **Tablet (vodoravno):** lijevo trenutni akord s hvatom i dva sljedeća, desno prozor teksta (2 prije, 5 poslije), reprodukcija dolje i dugme Fokus. Vrat je na dugme.
- **Mobitel:** trenutni akord s hvatom i dva sljedeća, prozor teksta (1 prije, 4 poslije), reprodukcija dolje. Oznaka „?“ samo upozorava: „Ispravlja se na računaru“.
- Vremena riječi dolaze iz objavljene verzije (tačka 7). Bez njih vrijedi pravilo iz tačke 2.

### 7. Server: vremena riječi uz verziju
- Verzija dobija neobavezno polje `rijeci` (nova kolona JSON, Alembic migracija): `{"format": 1, "taktovi": [[[od, do], …], …]}`.
  - Redoslijed taktova je isti kao u `doc.dijelovi[].taktovi`.
  - Jedan par po riječi iz `tekst` tog takta, a `od` i `do` su dobe od početka takta (0 do 4, decimalno).
- Validacija: broj parova mora odgovarati broju riječi u taktu.
- Kad nova revizija promijeni tekst takta, vremena za taj takt se brišu, a ostali taktovi ih zadržavaju.
- Program računa dobe iz sekundi i `beat_map.taktovi` pri objavi.
- Klijent sa snimkom poravnatim po taktovima pretvara dobe nazad u sekunde.
- Tekst pjesme se i dalje ne šalje u `ground_truth`. `rijeci` nemaju teksta, samo brojeve.

## Testovi
- **Spajanje `rijeci.json` sa stihovima iz `akordi.txt`:**
  - isti tekst;
  - ispravljena jedna riječ;
  - dodan ili obrisan stih;
  - instrumentalni redovi se preskaču.
- **Procjena bez vremena riječi:**
  - riječi između dva akorda;
  - stih bez akorada;
  - prvi stih pjesme.
- **Prozor u playeru:**
  - koji je stih trenutni oko granica stihova (prije prve riječi, u pauzi između stihova);
  - koliko redova se vidi s vratom i bez njega;
  - klik skače na stih.
- **Kucanje akorada:** razmaknica pomjera vrijeme sljedećeg akorda, broj iz palete mijenja i oznaku, privlačenje na dobu i pola dobe (i bez njega), Backspace, ponovno kucanje od izabranog stiha prepisuje stara vremena, akord stane iznad riječi koja se pjeva.
- **Unos teksta:** `.lrc` (vrijeme stiha → procjena riječi), kucanje (početak stiha, Backspace), granice riječi (ranije / kasnije, nikad preko susjedne riječi).
- **Pogled „Uz pjesmu“:**
  - promjena oznake, pomjeranje, brisanje i dodavanje akorda daju isti `akordi.txt` kao ista izmjena u pogledu Tekst;
  - ručno pomjereno vrijeme riječi preživi ponovno poravnanje.
- **Server:**
  - validacija `rijeci` (broj riječi po taktu, raspon dobe);
  - brisanje vremena kad se tekst takta promijeni;
  - dobe ↔ sekunde preko `beat_map`.
- **Korisnički program:** „Uredi akorde i tekst“ vidi se za vlastite pjesme, a admin dugmad ne.
- **Objašnjenja:** ⓘ se otvara na hover i fokus i ima `aria-describedby`; vodič ide redom kroz objašnjenja alata, pamti da je viđen, a promjena alata ga gasi.

## Ostavljeno graditelju
- Tačne veličine slova, broj redova prozora po širini ekrana i animacija skrolovanja (mockup je polazište).
- Kako se kod dijeli između prozora u playeru, Fokusa i pogleda „Uz pjesmu“ (zajednička logika u `app/src/lib/player/`, npr. `lyrics.ts`, i jedna komponenta za prozor).
- Prag za `low` (0,3 iz prototipa) i korak pomjeranja riječi.
- Redoslijed izrade: player i Fokus prvo (vidljivo odmah), pa pogled „Uz pjesmu“, pa server i web.
