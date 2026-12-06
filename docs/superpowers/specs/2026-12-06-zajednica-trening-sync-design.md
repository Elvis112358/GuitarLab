# Sinhronizacija: potvrđene pjesme na produkciju, zajednica nazad u admin program

Datum: 2026-12-06. Odluke: Elvis u razgovoru istog dana. Gdje piše **(moja odluka)**, to je prijedlog koji Elvis može
promijeniti.

## Zašto
Elvis kroz trening ručno potvrđuje akorde pjesama. Želi:
1. da te potvrđene pjesme budu objavljene u produkcijskoj aplikaciji pod njegovim nalogom;
2. da ono što zajednica tačno potvrdi (izmjene na njegovim pjesmama, nove pjesme i akordi) stigne u njegov admin
   program, gdje on odlučuje šta ulazi u referencu za učenje modela.

Korisnici rade besplatan posao provjere akorada, a model iz toga uči. Zasad aplikaciju koristi samo Elvisova raja.

## Ciljevi
- Dugme u admin programu: objavi sve potvrđene pjesme (s tekstom) i poslije šalji nove revizije.
- Ekran „Iz zajednice“ u admin programu: javne verzije i ispravke sa servera, novo ili izmijenjeno od zadnjeg
  povlačenja, poredano po signalu povjerenja, s filterom.
- Uvoz tuđe verzije u `training/<pjesma>/akordi.txt`, pa postojeći pregled (mp3, poravnanje, potvrda,
  `ground_truth`).
- Izmjene sa servera na pjesmama koje Elvis već ima lokalno stižu kao prijedlozi u editoru, takt po takt.
- YouTube link je obavezan i provjeren za svaku novu verziju.

## Ne radimo sada
- Automatsko preuzimanje zvuka s YouTubea: Elvis mp3 pravi sam (CLAUDE.md, pravni rizik).
- Slanje ispravki s otiskom zvuka iz korisničkog programa: ruta na serveru postoji, klijent ne. To je zaseban
  posao; izvoz već vraća ispravke ako ih ima.
- Spajanje na serveru: server ne mijenja ništa u Elvisovim lokalnim podacima i obrnuto, osim kroz Elvisove klikove.

## Šta ne smije da se desi
- Da išta sa servera uđe u `ground_truth` ili `akordi.txt` bez Elvisove potvrde.
- Da tekst pjesme uđe u `ground_truth` (ostaje samo u `akordi.txt`).
- Da Sinan („Još uvek seća me sve na tebe“) postane materijal za trening: ne objavljuje se kao potvrđena pjesma i
  njegove verzije iz zajednice se ne prikazuju za uvoz.
- Da podaci korisnika koji je isključio „korištenje za trening“ dođu u admin program.
- Da objava pregazi usvojeni prijedlog na serveru (postojeći 409 ostaje).

## Ograničenja
- Na serveru su akordi po taktovima (doc format 1), bez sekundi, osim `beat_map`. Sekunde se dobiju lokalno:
  Elvisov mp3 + postojeće poravnanje (`engine/align.py`), kao za ostale pjesme u `training/`.
- Uključenost u trening je zadano UKLJUČENA (`users.salje_ispravke` default `true`, već tako).
- Postojeći dvostrani tok aplikacije (vlasnik usvaja prijedloge na webu) se ne mijenja: to je život aplikacije.
- Pristup izvozu ima samo admin (`GUITARLAB_ADMINS`).

## Pristupi (razmotreni)
1. Program čita javne rute (`/api/songs`, `/api/versions/…`). Bez promjena na serveru, ali nema „promijenjeno od“ i
   ne vidi opt-out ni TRUSTED: ne može poštovati pravila.
2. **Izabrano:** nova admin ruta za izvoz na serveru; program je prikaže kao listu i pretvara izabrano u svoje
   datoteke. Pravila (opt-out, admin) drži server, lista je brza i uz više korisnika.
3. Server pretvara usvojene izmjene u postojeće „ispravke“. Ne uklapa se: ispravke traže sekunde i otisak, izmjene na
   webu su po taktovima.

## Dizajn

### 1. YouTube link: obavezan i provjeren (server)
- `POST /api/versions` traži `youtube`; bez njega 400. `PATCH` ga može promijeniti uz istu provjeru.
- Provjera **(moja odluka)**: format kao sada (`youtube.com` / `youtu.be`), zatim server pita YouTube oEmbed
  (`https://www.youtube.com/oembed?url=…&format=json`, bez ključa) da li video postoji. Odgovor 200 → sačuva se naslov
  videa (`versions.youtube_naslov`) i ID videa (`versions.youtube_id`, normalizovan iz bilo kog oblika linka). 404/401
  → 400 „Video ne postoji ili nije javan“. YouTube nedostupan → 503 „Provjera linka nije uspjela, pokušaj ponovo“
  (verzija se ne pravi bez provjere).
- „Provjeren“ znači da video postoji, ne da je to isti snimak: to se ne može znati bez zvuka. Elvis vidi naslov u
  listi „Iz zajednice“.
- `POST /api/ispravke`: `youtube` također obavezan, ista provjera.
- Program: polje „YouTube link“ u dijalogu Objavi (obavezno); za potvrđene pjesme link se jednom upiše i pamti u
  `training/<pjesma>/izvor.json`. Web prikazuje link i naslov na stranici verzije.
- Migracija (Alembic): kolone `youtube_id`, `youtube_naslov` (nullable zbog postojećih redova).

### 2. Objava potvrđenih pjesama (program → server)
- Admin program, biblioteka: dugme „Objavi potvrđene“. Kandidati: pjesme s `ground_truth/<pjesma>.json` gdje je
  `reviewed: true`, osim Sinana. Za svaku: postojeća `publish()` s `javno: true`, `tekst_javno: true`.
- Pjesma bez YouTube linka u `izvor.json` se preskače uz poruku „dodaj YouTube link“ (lista na kraju).
- 409 (na serveru novija revizija) → pjesma se preskače uz poruku „prvo pregledaj izmjene iz zajednice“.
- Poslije lokalne izmjene potvrđene pjesme dugme pokazuje „N za ažuriranje“ (revizija lokalno novija od zadnje
  objave) i šalje novu reviziju.

### 3. Admin ruta za izvoz (server)
`GET /api/admin/izvoz?od=<ISO vrijeme>&kursor=<…>` (samo admin):
- Javne verzije s `updated > od` i ispravke s `created > od`, osim onih čiji vlasnik ima `salje_ispravke = false`.
- Po verziji: id, pjesma (naziv, izvođač, ključ), vlasnik (id, ime, trusted), glasova, revizija, ažurirano,
  youtube, youtube_id, youtube_naslov, tonalitet, bpm, beat_map i trenutni doc (s tekstom).
- Ispravke: kao `/api/admin/ispravke/{id}` (akordi s vremenima, otisak, youtube, status, model_verzija), uz
  version_id ako postoji.
- Redoslijed: TRUSTED prvo, pa glasovi, pa vrijeme. Straničenje kursorom; odgovor vraća `do` (najnovije vrijeme u
  izvozu) koje program pamti za sljedeće povlačenje.
- Web: u meniju naloga prekidač „Moje izmjene smiju se koristiti za učenje modela“ (`PATCH /api/me`). Stranica
  privatnosti već obećava da se to može isključiti, a web prekidač još nema.

### 4. Ekran „Iz zajednice“ (admin program)
- „Povuci“ zove izvoz od zadnjeg `do` (pamti se u `guitarlab.json`, po adresi servera) i spaja s ranije povučenim
  stavkama u lokalni keš (`work/zajednica/`, ne commita se).
- Lista s kolonama: pjesma, vlasnik (TRUSTED oznaka), glasovi, YouTube naslov, stanje: **novo**, **izmijenjeno**
  (revizija na serveru veća od uvezene), **uvezeno**, **odbačeno**. Filter: samo TRUSTED, najmanje N glasova, samo moje
  pjesme, samo s ispravkama (otisak).
- Sinan se ne prikazuje (po ključu pjesme).

**Uvoz nove pjesme** (nije lokalno):
- Iz doc-a napravi `training/<Izvođač - Naziv>/akordi.txt` u formatu editora: `[Dio]` za dio, red akorada iznad
  reda teksta (akord iznad prve riječi takta), instrumentalni dijelovi `| A | B |`. Pretvaranje mora proći kroz
  postojeći parser (`engine/chart.py`) bez greške i dati iste akorde po taktovima (test u oba smjera).
- `training/<pjesma>/izvor.json`: `{server, version_id, revizija, youtube, youtube_id, youtube_naslov, vlasnik_id}`
  (bez imena i emaila korisnika; commita se kao `akordi.txt`).
- Ispravke s otiskom za tu verziju: `work/zajednica/ispravke/<id>.json` (ne commitaju se).
- Elvis po linku sam napravi mp3 i ubaci ga u folder; dalje postojeći pregled do `ground_truth`.

**Izmijenjeno** (pjesma postoji lokalno, svoja ili ranije uvezena):
- Razlika serverskog doc-a i lokalnog `akordi.txt` po taktovima (ista podjela na taktove kao `desktop/objava.py`).
- Editor akorada dobija način „Prijedlozi iz zajednice“: svaki različit takt kao prijedlog (stari precrtan, novi
  istaknut, autor), uz Poslušaj / Usvoji / Odbij. Usvojeno se upisuje u `akordi.txt` (stara verzija u `.arhiva/`) i
  spaja s trakom bez gubitka vremena i potvrda ostalih akorada; usvojeni akord je nepotvrđen dok ga Elvis ne potvrdi.
- Kad su svi prijedlozi riješeni, `izvor.json` (ili `objava.json` za svoje pjesme) dobija serversku reviziju kao
  osnovu, pa sljedeća objava ne dobija 409.

### 5. Trening
Ništa novo: agent i `eval.py` čitaju samo `ground_truth` (`reviewed: true`). Uvezene pjesme ulaze u učenje tek kad ih
Elvis pregleda i potvrdi, kao i ostale.

**TRUSTED** (Elvis, 2026-12-06): zasad samo za poredak u listi. Ni TRUSTED potvrda ne ulazi u referencu bez Elvisa;
ovo mijenja raniju odluku iz CLAUDE.md. Kasnije, uz dovoljno TRUSTED korisnika, njihove potvrde se možda uzimaju
automatski. Serverski status ispravke `referenca` ostaje samo signal.

## Testovi (sažetak)
- Server: youtube obavezan, oEmbed 200/404/greška (lažni transport), normalizacija ID-a; izvoz samo admin, opt-out
  izostavljen, redoslijed, kursor, `od`; ispravke u izvozu; PATCH `/api/me` sa weba.
- Program: doc → `akordi.txt` → parser vraća iste taktove; razlika po taktovima; usvajanje prijedloga čuva vremena;
  Sinan izostavljen; „Objavi potvrđene“ preskače bez linka i na 409.
- Web: prekidač za trening.

## Ostavljeno graditelju
Izgled ekrana „Iz zajednice“ i načina „Prijedlozi iz zajednice“ (u stilu postojećeg editora), tačni nazivi
datoteka u kešu, veličina stranice izvoza.
