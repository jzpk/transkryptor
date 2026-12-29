# Historia zmian

Zmiany widoczne dla użytkownika. Nowe wpisy dodawaj razem z kodem jako
osobne pliki w katalogu `changelog.d/` (patrz `changelog.d/README.md`) -
workflow „Wydanie” złoży je w sekcję z numerem wersji i datą, a jej treść
trafi do sekcji „Nowości w tej wersji” not wydania. Brak fragmentów blokuje
wydanie.

## 0.13.1 - 2026-12-29

- **Eksport DOCX z odpowiedziami pod pytaniami kwestionariusza:** gdy
  szablonem DOCX jest kwestionariusz, cała rozmowa trafiała za nim, na
  koniec pliku. W **Ustawieniach…** na zakładce **Eksport** można teraz
  zaznaczyć **Szablon jest kwestionariuszem: wstaw odpowiedzi pod
  pytaniami**. Program odnajduje pytania z szablonu w rozmowie, układa je
  w kolejności zadania i wstawia pod nimi odpowiedzi. Pytanie zadane innymi
  słowami jest dopisane za pytaniem szablonu w nawiasie kwadratowym, np.
  „Rok urodzenia [A w którym roku się pani urodziła?]”. Pytania niezadane
  zostają bez odpowiedzi, a nagłówek działu powtarza się, gdy rozmowa do
  niego wraca. Ustawienie zapisuje się w profilu notacji. Samouczek
  **Projekt i eksport** opisuje nową funkcję.

## 0.13.0 - 2026-12-04

- **Model Whisper large-v3-turbo:** nowy model do wyboru w panelu Szkic
  ASR i w oknie szkiców serii. To przyspieszony wariant large-v3: na CPU
  tworzy szkic około dwa razy szybciej niż medium, przy podobnym zużyciu
  pamięci i jakości, a powtórzenia i fatyczne „nie?” zapisuje częściej.
  Pobiera się raz (ok. 1,6 GB) i jest sprawdzany sumami kontrolnymi.
  Domyślnym modelem zostaje medium.

- **Słownik ASR z serii i kwestionariusza:** szkic dostaje sam formy
  gwarowe i nazwy własne poprawione w co najmniej dwóch innych nagraniach
  serii (sprawdzonych co najmniej w 80%, tylko z wypowiedzi informatora)
  oraz nazwy własne z kwestionariusza. Hasła wpisane ręcznie mają
  pierwszeństwo w limicie znaków. Panel ASR pokazuje listę w Więcej
  opcjach pod słownikiem projektu: hasło można przenieść do słownika
  projektu albo wykluczyć. Funkcję wyłączysz w ustawieniach ASR. Szkic
  zapisuje w projekcie, jakie hasła dostał model.

- **Pauza przy pisaniu:** po włączeniu opcji w ustawieniach Odtwarzacza
  nagranie zatrzymuje się, gdy zaczynasz pisać w edytorze, i rusza dalej
  po chwili bez pisania (czas ustawisz, domyślnie 1 s), z auto-cofaniem,
  jeśli jest włączone. Ręczne uruchomienie lub przewinięcie nagrania
  w tym czasie anuluje wznowienie.

- **Pseudonimy nazw własnych w eksporcie anonimizowanym:** przed
  eksportem z anonimizacją okno „Nazwy własne do anonimizacji” proponuje
  imiona, nazwiska i nazwy miejsc z tekstu (Morfeusz 2) oraz słowa
  z osobowych pól metryczki. Zaznaczone nazwy trafiają do pliku jako
  spójne pseudonimy, np. [OSOBA1], [MIEJSCE1] - wszystkie formy tej samej
  nazwy mają ten sam pseudonim, a czasy, mówcy i indeks górny zostają na
  miejscu. Nazwę można dopisać ręcznie i zmienić jej rodzaj. Wybór jest
  zapisywany w projekcie i używany też w eksporcie serii i TEI
  z anonimizacją.
  Rodzaj nazwy program ustala z kontekstu: „pan Nowak” albo nazwisko obok
  imienia to osoba, „w Krakowie” - miejsce, a nazwisko spoza słownika
  („-ski”, „-wicz”, „-owa”) też trafia do osób i jest domyślnie
  zaznaczone.

- **Praca na wspólnym folderze:** otwarty projekt dostaje obok plik
  blokady (`.transkr.lock`). Druga osoba albo drugie okno programu widzi
  przy otwarciu, kto ma projekt otwarty, na którym komputerze i od kiedy.
  Blokada po awarii albo dłuższym uśpieniu komputera nie przeszkadza.
  Gdy plik projektu zmienił się na dysku od otwarcia (inna osoba,
  synchronizacja), zapis pyta, czy zapisać kopię obok, czy nadpisać.
  Kopie konfliktowe z Nextcloud, ownCloud, Dropbox i Syncthing program
  wykrywa przy otwarciu i proponuje porównanie z najnowszą. Pliki
  blokady wyłączysz w ustawieniach, na zakładce Projekt.
  Projekt otwarty przez kogoś innego możesz otworzyć tylko do odczytu:
  tytuł okna i pasek stanu pokazują ten tryb, a zapis trafia do kopii
  obok. Gdy ta osoba zamknie projekt, program proponuje wczytanie
  najnowszej wersji; „Edytuj mimo to” wyłącza tryb od razu.

## 0.12.4 - 2026-12-02

- **Komunikaty błędów bez angielskich wstawek:** nieudany odczyt nagrania,
  import serii z pliku, który nie jest archiwum ZIP, błąd w wyrażeniu
  regularnym i nieudany szkic serii mają opis w języku interfejsu.
  Techniczny opis z bibliotek (po angielsku) jest dostępny pod „Pokaż
  szczegóły”. Okno błędu nagrania nazywa się „Nagranie” zamiast
  „Odtwarzanie nagrania”, bo pojawia się też przy imporcie.

- **Jedna definicja słowa w licznikach:** licznik słów w nagłówku,
  „Statystyki projektu”, katalog korpusu, historia wersji i „Wnioski
  z poprawek szkicu” liczą słowa tak samo - bez znaczników czasu
  (`[00:05]`), znaczników notacji (`(?)`, `[...]`) i wpisanych ręcznie
  etykiet mówców (`B:`) na początku akapitu.

- **Pytanie przy zamykaniu niezapisanej pracy:** okno nazywa się
  „Niezapisane zmiany”, a przyciski mówią, co zrobią - „Zapisz projekt…”
  (albo „Zapisz” dla otwartego projektu), „Nie zapisuj” i „Anuluj” -
  zamiast mylącego „Niewyeksportowane zmiany” z „Zachowaj” i „Odrzuć”.

- **Sprawdzanie roku urodzenia i daty nagrania:** pole z wartością bez
  sensownego roku (np. „abc”) albo z datą, której nie ma w kalendarzu
  (np. „32.13.2020”) lub która jest z przyszłości, ma podpowiedź z poprawnym
  zapisem, a raport „Gotowość do oddania…” zgłasza je razem z pustymi
  polami. Swobodne zapisy, np. „ok. 1930” czy „lato 1985”, są poprawne.

- **Grupy w zamianie z wyrażeniem regularnym:** przy zaznaczonym „.*”
  zamiennik może wstawić tekst grupy wzorca - `\1`-`\9` (dosłowny ukośnik
  to `\\`). Odwołanie do grupy, której wzorzec nie ma, pokazuje komunikat.

- **Koniec pętli przed początkiem:** ustawienie punktu B przed punktem A
  zamienia punkty miejscami, zamiast po cichu pominąć B.

- **Import serii z ZIP - pominięte wpisy i sprzątanie:** wpis archiwum ze
  ścieżką wychodzącą poza folder (np. `../plik.wav`) jest wymieniony
  w oknie „Pominięte pliki” z powodem, zamiast znikać bez śladu. Po
  nieudanym imporcie (np. plik, który nie jest archiwum ZIP, albo archiwum
  bez nagrań) nie zostają puste foldery serii.

- **Komentarz do usuniętego fragmentu:** przejście do komentarza (F7)
  mówi w pasku stanu, że komentowany fragment usunięto z tekstu, a raport
  „Gotowość do oddania…” pokazuje przy nim cytat usuniętego fragmentu.

- **Ponowne otwieranie wniosków z poprawek:** „Wszystkie propozycje…”
  i „Wnioski z poprawek szkicu…” otwierają okno wniosków także po jego
  wcześniejszym zamknięciu - wcześniej drugie wywołanie nic nie pokazywało.

- **Odmiana liczby akapitów bez mówcy:** pytanie po „Sprawdź tekst” mówi
  „1 akapit nie ma mówcy”, „2 akapity nie mają mówcy” itd., zamiast zawsze
  „akapitów”.

- **Tytuły okien eksportu:** okno zapisu ma tytuł „Eksport do pliku ODT”
  (TXT, SRT itd.) zamiast niegramatycznego „Eksport do Dokument
  OpenDocument (ODT)”, a filtr plików nie ma podwójnych nawiasów
  („Dokumenty ODT (*.odt)”).

- **Pełniejsze tłumaczenie:** nazwa profilu domyślnego jest pokazywana
  w języku interfejsu (w angielskim „Profile: Default” zamiast „Profile:
  Domyślny”), a pomoc `transkryptor --help` ma nagłówki i opisy opcji
  w języku interfejsu („użycie:”, „opcje:”).

- **Próg luk w statystykach i pokryciu:** „Statystyki projektu” i licznik
  pod falą mówią wprost, że liczą luki od 3 s, poza wykrytą ciszą („Luki
  w transkrypcji (od 3 s, bez ciszy)”, „luki od 3 s: 0”) - krótsze
  przerwy w pokryciu to pauzy, więc „0 luk” przy pokryciu poniżej 100%
  nie wygląda już na błąd.

- **Otwieranie pliku z menedżera plików i wiersza poleceń:** projekt
  (`.transkr`), paczkę (`.tkpack`) albo nagranie można otworzyć poleceniem
  `transkryptor PLIK` albo przez „Otwórz za pomocą” - AppImage rejestruje
  te typy plików, a dwuklik na projekcie otwiera go w programie (gdy
  pulpit zintegrował AppImage, np. przez AppImageLauncher).

- **Bez pustych folderów „Transkryptor”:** folder `Dokumenty/Transkryptor`
  zostaje na dysku tylko wtedy, gdy coś w nim zapisano - samo otwarcie
  okna zapisu (anulowane albo z zapisem gdzie indziej) i okna otwierania
  już go nie tworzą.

- **Drobne poprawki w oknach:** przycisk okna „Eksportuj paczkę” to
  „Zapisz paczkę…” zamiast niejasnego „Zachowaj”. W Ustawieniach, na
  zakładce Wygląd, nieaktywne pole czcionki pokazuje używaną czcionkę
  domyślną (Charis SIL), a opis motywu wysokiego kontrastu widać tylko przy
  tym motywie. Nagranie krótsze niż sekunda ma długość „< 00:01” zamiast
  „00:00”, a folder, w którym zapis się nie udał (np. tylko do odczytu),
  nie jest proponowany w kolejnym oknie zapisu.

## 0.12.3 - 2026-12-01

- **Eksport z czasami bez czasów:** eksport do ELAN, Praat, SRT albo
  WebVTT tekstu niepowiązanego z nagraniem kończy się komunikatem od
  razu, przed raportem gotowości i wyborem pliku. Komunikaty błędów
  eksportu mają w tytule eksportowany format zamiast zawsze
  „Eksport DOCX” (#100).

- **Nazwa pliku z sygnatury z „/” albo „:”:** proponowana nazwa przy
  zapisie projektu, paczki i eksporcie zamienia znaki niedozwolone
  w nazwach plików na „_” (`WRO/12:3` → `WRO_12_3.docx`) zamiast ucinać
  część sygnatury przed „/” (#101).

- **Wersje bibliotek w dzienniku wydania:** dziennik diagnostyczny
  w wydaniach (AppImage, Windows) podaje wersje spakowanych bibliotek
  (PySide6, faster-whisper i innych) zamiast „not installed” (#103).

- **Nieudany import nagrania:** pusty, uszkodzony albo niebędący
  nagraniem plik jest odrzucany od razu, z komunikatem. Program nie
  oznacza już pracy jako zmienionej (gwiazdka w tytule), nie wpisuje
  sygnatury z nazwy pliku i przy następnym imporcie nie pyta o zmianę
  nagrania, którego nie wczytano (#97).

- **Długość uciętego MP3:** ucięty albo niekompletny plik MP3 (np.
  przerwane kopiowanie) ma prawdziwą długość zamiast długości całego
  nagrania z nagłówka, więc odtwarzacz, pokrycie, luki, statystyki,
  przegląd serii i szacowany czas szkiców liczą się dla dźwięku, który
  jest w pliku (#98).

- **Węższe okno:** okno da się zwęzić do ok. 900 px (np. na pół ekranu
  Full HD) także po otwarciu projektu - tempo i pętla A-B przechodzą
  pod suwak odtwarzacza, autor i data pod tytuł transkrypcji, a stan
  eksportu w pasku stanu skraca się wielokropkiem (pełny tekst
  w podpowiedzi), a „Co nowego” i „Zgłoś problem” zostają przy samej
  ikonie. Kontrolki nie nachodzą już na siebie (#99).

## 0.12.2 - 2026-11-30

- **Uszkodzone pliki w serii nagrań:** puste, uszkodzone albo niebędące
  nagraniami pliki (np. tekst zapisany jako `.wav`) nie liczą się już do
  serii - licznik w pasku stanu ich pomija, „Otwórz folder nagrań…” ich
  nie otwiera, a „Przygotuj szkice dla serii…” nie dolicza ich do kolejki
  ani nie zmyśla ich długości. Program wymienia je raz, przy otwarciu
  folderu albo imporcie serii z ZIP, a podsumowanie kolejki szkiców
  podaje je jako pominięte (#102).

- **Zarządzanie wstawkami z menu:** pozycja zarządzania w menu „Wstawki”
  na pasku narzędzi otwiera okno ustawień od razu na zakładce „Wstawki”,
  a nie na zakładce „Wygląd” (#93).

- **Lista stron we wnioskach korpusu:** pozycje listy po lewej stronie
  zakładki „Wnioski” w oknie „Korpus” nie nachodzą już na siebie (#94).

- **Znaczniki przy zaznaczonym tekście:** przyciski i skróty znaczników
  (Osobliwość, Wątpliwość, Pominięty, Pauza) nie usuwają już zaznaczonego
  słowa - znacznik trafia tuż za zaznaczenie, a Dopisek obejmuje je
  nawiasami, np. `[downi]` (#95).

- **Eksport anonimizowany ostrzega, co zostaje w pliku:** przed zapisem
  program przypomina, że treść transkrypcji nie jest anonimizowana,
  i wymienia wypełnione pola metryczki, które trafią do pliku. Pola
  „Badacz” i „Uwagi” są teraz domyślnie oznaczone jako dane osobowe,
  a eksport anonimizowany pomija też autora transkrypcji. Opcja w oknie
  eksportu nazywa się „Anonimizuj metryczkę (bez pól z danymi
  osobowymi)” (#96).

## 0.12.1 - 2026-11-27

- **Seria nagrań w opisie samouczka:** opis samouczka „Organizacja pracy”
  na liście samouczków i jego wstęp wspominają teraz o serii nagrań -
  szkicach ASR, przeglądzie i eksporcie wielu nagrań naraz - więc łatwiej
  go znaleźć, szukając przetwarzania wielu nagrań.

## 0.12.0 - 2026-11-27

- **Seria nagrań:** wiele nagrań przepiszesz po kolei bez szukania plików.
  „Importuj serię nagrań (ZIP)…” w menu otwierania rozpakowuje nagrania
  z archiwum do folderu serii i otwiera pierwsze, a „Otwórz folder
  nagrań…” wznawia pracę od pierwszego nagrania bez projektu. Przycisk
  serii w pasku stanu (albo Ctrl+Shift+N) zapisuje projekt obok nagrania
  i otwiera następne. Z menu przycisku „Pokaż serię w korpusie” przejrzysz,
  przeszukasz i zestawisz wszystkie transkrypcje serii naraz.

- **Szkice ASR dla całej serii:** „Przygotuj szkice dla serii…” w menu
  przycisku serii przepisuje po kolei wszystkie nagrania bez szkicu, np. na
  noc. Model i liczbę mówców wybierasz raz na starcie, nakładka pokazuje
  bieżące nagranie, postęp całej kolejki i szacowany czas, a komputer nie
  przechodzi w uśpienie. Każdy szkic od razu zapisuje się w projekcie obok
  nagrania, więc przerwanie nie traci gotowej pracy, a ponowne
  uruchomienie pomija nagrania ze szkicem. Błąd jednego nagrania nie
  zatrzymuje kolejki - trafia do podsumowania.

- **Przegląd serii nagrań:** „Przegląd serii…” w menu przycisku serii
  pokazuje w jednej tabeli stan wszystkich nagrań folderu: długość, stan
  (bez projektu, szkic ASR, w trakcie, gotowe), pokrycie nagrania
  transkrypcją, ostatnią edycję i czas pracy, a nad tabelą - ile nagrań
  jest gotowych, łączną długość serii i część już przetranskrybowaną.
  „Gotowe” to projekt bez pozycji w raporcie gotowości. Dwuklik w wierszu
  otwiera nagranie.

- **Eksport całej serii:** „Eksportuj serię…” w menu przycisku serii
  zapisuje wszystkie projekty serii naraz, z jednym formatem i jednym
  zestawem opcji (DOCX, ODT, PDF, TXT, ELAN, Praat, SRT/WebVTT, także
  eksport anonimizowany) - do katalogu albo jednego archiwum ZIP. Nazwy
  plików powstają od nazw nagrań. Nagrania bez projektu są pomijane,
  a eksport można ograniczyć do gotowych projektów. Podsumowanie podaje
  liczbę plików i pominięte nagrania z powodem.

- **Import serii z ZIP-a w tle:** rozpakowanie archiwum z nagraniami nie
  blokuje już okna. Nakładka pokazuje postęp (nagrania i megabajty),
  a przycisk „Przerwij” zatrzymuje import bez uciętych plików - nagrania
  rozpakowane w całości zostają w folderze serii i ponowny import je
  pomija.

## 0.11.0 - 2026-11-23

- **Słowa według pytań kwestionariusza:** nowe polecenie „Słowa według
  pytań…” w menu eksportu dzieli odpowiedzi informatorów według pytań
  kwestionariusza i wypisuje ich słowa w formie słownikowej - rzeczowniki
  albo inne wybrane części mowy, także te spoza pól tematycznych, których
  dotąd nie było widać. Słowa wieloznaczne liczą się w jednej części mowy
  („Większa dokładność”) albo we wszystkich możliwych („Pełniejsza lista”,
  oznaczone ≈), a słowa nierozpoznane (np. formy gwarowe) są wyróżnione.
  Przy każdym pytaniu widać akapit, w którym je odnaleziono; „Zmień akapit…”
  wskaże go ręcznie, także akapitem z kursorem w edytorze, a wskazanie
  zapisuje się w projekcie. Pytania nieodnalezione w tekście są wypisane
  osobno razem z pytaniem, do którego liczą się ich odpowiedzi. Okno
  dołącza inne projekty i zapisuje tabelę do CSV albo XLSX.

- **Wnioski z poprawek szkicu:** nowe polecenie „Wnioski z poprawek
  szkicu…” (menu „Otwórz”, zaraz za „Porównaj z…”) porównuje szkic ASR
  z poprawionym tekstem i zbiera wszystkie wnioski naraz: propozycje reguł
  zapisu z gotowym wzorcem, poprawkami w kontekście i liczbą miejsc, które
  pasują do wzorca, ale nie zostały poprawione; słowa, które model zapisuje
  źle zawsze tak samo, do dodania do słownika ASR projektu albo globalnego;
  wstawki pominięte i dodane przez model; usuwaną interpunkcję, zdania
  zmieniane na małą literę i rozwijane skróty - z przyciskiem włączającym
  odpowiednie ustawienie zapisu szkicu - oraz zmiany mówców. Raport zapiszesz
  do CSV albo XLSX. Projekt zapamiętuje szkic po wstawieniu; w starszych
  projektach szkic jest odtwarzany z wyniku ASR (wnioski są wtedy
  przybliżone). Przycisk propozycji reguły w pasku stanu ma pozycję
  „Wszystkie propozycje…”.

- **Uczenie z całego korpusu:** okno „Korpus” ma zakładkę „Wnioski”, która
  porównuje szkice wszystkich projektów folderu z ich tekstem. Wzorce zbyt
  rzadkie w jednym wywiadzie sumują się między projektami (przy każdej
  propozycji widać liczbę projektów), a zaznaczone propozycje trafiają
  prosto do aktywnego profilu notacji, który zespół może wyeksportować.

- **Odrzucone propozycje reguł są pamiętane:** odrzucenie propozycji reguły
  (w pasku stanu albo w oknie wniosków) zapisuje się w profilu notacji -
  propozycja nie wraca po ponownym uruchomieniu programu i trafia do
  eksportu profilu. Dotąd odrzucenie działało tylko do zamknięcia programu.
  Zmiana samego indeksu górnego przy tym samym tekście też liczy się teraz
  jako poprawka szkicu.

- **Aktualizacja tylko za zgodą:** program nadal sprawdza przy starcie
  i co kilka godzin, czy jest nowa wersja, ale już jej sam nie pobiera.
  W pasku stanu pojawia się informacja „Dostępna jest nowa wersja”
  z przyciskiem „Pobierz i zainstaluj” - dopiero on pobiera aktualizację
  (z paskiem postępu) i uruchamia program ponownie, żeby ją zainstalować.
  Wyjątkiem jest ostrzeżenie o luce bezpieczeństwa w używanej wersji:
  wtedy poprawka pobiera się sama, a program pyta, czy zainstalować ją
  od razu.

## 0.10.1 - 2026-11-19

- **Ostrzeżenia o lukach bezpieczeństwa:** gdy w używanej wersji zostanie
  wykryta luka, program przy sprawdzaniu aktualizacji pokaże ostrzeżenie
  z opisem i propozycją natychmiastowej instalacji pobranej poprawki.
  Ostrzeżenie jest podpisane tym samym kluczem co wydania i działa także
  bez połączenia z siecią, gdy program raz je już pobrał.

- **Komunikaty przy starcie po kolei:** propozycja odzyskania pracy po
  awarii, informacja o błędnych regułach, ostrzeżenie o luce i samouczek
  „Pierwsze kroki” pojawiają się jeden po drugim, zamiast nachodzić na
  siebie. Komunikat, który przyjdzie w trakcie pracy, czeka, aż zamkniesz
  otwarte okno albo skończysz samouczek.

## 0.10.0 - 2026-11-18

- **Szybszy start po anulowaniu transkrypcji:** gdy przerwiesz transkrypcję
  w trakcie, model zostaje w pamięci i kolejna transkrypcja zaczyna się
  od razu, bez ponownego wczytywania modelu.

- **Bezpieczniejsze pobieranie modelu:** model rozpoznawania mowy jest
  pobierany tylko z serwerów Hugging Face - inny adres przerywa pobieranie
  z komunikatem.

- **Bezpieczniejsze otwieranie paczek:** program odrzuca uszkodzone albo
  spreparowane paczki `.tkpack` - z nagraniem bez sumy kontrolnej albo
  innym niż w projekcie, z dwoma plikami o tej samej nazwie czy
  z nagraniem większym niż 16 GB. Gdy na dysku brakuje miejsca na
  nagranie, program mówi o tym od razu, zamiast zapełniać dysk.

## 0.9.2 - 2026-11-17

- **Łączenie transkrypcji w polach tematycznych:** okno „Pola
  tematyczne” ma przycisk „Dołącz transkrypcje…”, który dodaje inne
  projekty (.transkr) do zestawienia. Nowa kolumna „Informatorzy”
  pokazuje, którzy informatorzy użyli słowa (według etykiety mówcy,
  a bez niej - klucza i nazwy projektu), a lista „Pole” zawęża tabelę
  i zapis do CSV/XLSX do wybranego pola: słowo i informatorzy.

- **Aktualizacje w trakcie pracy:** gdy program jest otwarty dłużej,
  co kilka godzin automatycznie sprawdza, czy jest nowa wersja do pobrania.

- **Sprawdzanie aktualizacji:** program sprawdza, czy jest nowa wersja,
  przy każdym uruchomieniu - także gdy otwierasz go wiele razy dziennie.

## 0.9.1 - 2026-11-16

- **Jeden folder zapisu projektów i eksportów:** okna zapisu projektu,
  eksportu i paczki startują teraz w jednym folderze - domyślnie
  `Transkryptor` w Dokumentach, tworzonym przy pierwszym zapisie.
  Inny folder wybierzesz w oknie zapisu albo w Ustawieniach, na zakładce
  Projekt (pole „Folder zapisu”) - wybrany folder ma pierwszeństwo
  i program zapisuje już tam projekty i eksporty, także dla projektu
  otwartego z innego miejsca. Bez własnego wyboru eksport zapisanego
  projektu trafia obok jego pliku `.transkr`. Wcześniej eksport trafiał
  do katalogu programu, projekt - obok nagrania, a wybrany folder nie był
  zapamiętywany.

- **Transkrypcja nie staje, gdy odejdziesz od komputera:** na czas
  transkrypcji program nie pozwala uśpić komputera ani włączyć wygaszacza
  ekranu (Windows, a w systemie Linux - środowiska obsługujące
  `org.freedesktop.ScreenSaver`, np. KDE i GNOME). Wcześniej wygaszacz
  i uśpienie wstrzymywały transkrypcję, a szacowany czas rósł do
  kilkudziesięciu godzin.

- **Nowa transkrypcja bez zamykania programu:** polecenie „Nowy dokument”
  nazywa się teraz „Nowa transkrypcja” i lepiej opisuje, co robi - kończy
  bieżącą pracę (z propozycją zapisu) i czyści tekst, metryczkę, nagranie
  i szkic ASR. Przycisk w wąskim oknie chowa się do menu „Więcej poleceń”
  później niż przycisk zamykania, a samouczek „Projekt i eksport” ma nowy
  krok o tym poleceniu.

- **Bezpieczniejsze pobieranie modelu i aktualizacji:** program przerywa
  pobieranie modelu rozpoznawania mowy albo nowej wersji, gdy serwer
  wysyła więcej danych, niż powinien, zamiast zapisywać je do końca
  i dopiero wtedy odrzucać. Uszkodzony albo podstawiony serwer nie zapełni
  już dysku. Aktualizacja pobiera pliki tylko z serwerów GitHuba - inny
  adres przerywa ją z komunikatem.
- **Bezpieczniejsze otwieranie paczek:** paczka `.tkpack` jest teraz
  rozpakowywana dopiero po zatwierdzeniu okna z ustawieniami z paczki.
  „Anuluj” nie zostawia plików na dysku ani nie nadpisuje istniejących.
  Spreparowana albo uszkodzona paczka (np. bardzo duża po rozpakowaniu)
  jest odrzucana z komunikatem, zamiast zajmować całą pamięć, a nagranie
  z paczki jest sprawdzane sumą kontrolną. Pliki o nazwach, których nie da
  się zapisać w Windows (np. `CON`, `NUL`), dostają bezpieczną nazwę.

## 0.9.0 - 2026-11-14

- **Profile notacji:** reguły fonetyczne, włączone reguły walidatora,
  wstawki, autouzupełnianie, zapis wielokropka, szablon DOCX i pola
  metryczki tworzą teraz nazwany profil. Na nowej zakładce **Profile**
  w ustawieniach utworzysz profil pusty albo kopię bieżącego, zmienisz
  nazwę, usuniesz profil oraz wyeksportujesz go do pliku i zaimportujesz -
  tak zespół dzieli się jednym standardem zapisu. Szybki przełącznik
  profilu jest w pasku stanu. Projekt zapamiętuje swój profil i przełącza
  go przy otwarciu (z informacją w pasku stanu). Przy pierwszym
  uruchomieniu obecne ustawienia stają się profilem **Domyślny** - bez
  utraty danych.
- **Powiększenie tekstu edytora:** Ctrl + `+` / Ctrl + `-` / Ctrl + `0`
  oraz Ctrl + kółko myszy powiększają i pomniejszają sam tekst edytora
  (50-300%), bez zmiany reszty okna. Powiększenie jest zapamiętywane
  i można je ustawić na zakładce **Wygląd**; indeks górny, podkreślenia
  ostrzeżeń i etykiety mówców skalują się razem z tekstem. Skróty zmienisz
  na zakładce **Skróty**.
- **Dostępność:** na zakładce **Wygląd** są nowy motyw **Wysoki kontrast**,
  skala całego interfejsu (100-200%, działa po ponownym uruchomieniu)
  i opcja **Ogranicz animacje**, która wyłącza pulsującą ramkę
  i przesuwanie podświetlenia w samouczkach. Wskazówki walidatora mają
  w edytorze kreskowane podkreślenie, a na liście ostrzeżeń - inną ikonę
  niż ostrzeżenia; segmenty szkicu ASR o niskiej pewności mają ikonę - są
  rozróżnialne bez rozpoznawania barw. Przyciski, pola metryczki, lista
  ostrzeżeń i komentarzy mają nazwy i opisy dla czytników ekranu,
  a komunikaty paska stanu są ogłaszane. Element z fokusem klawiatury ma
  wyraźną ramkę także na przyciskach narzędzi, polach wyboru i listach.
  Nowy samouczek **Wygoda i dostępność** opisuje profile, powiększenie,
  wygląd i pracę z klawiatury.

- **Region i gwara w panelu ASR:** w kroku „Reguły” lista „Region /
  gwara” (Wielkopolska, Górny Śląsk, Małopolska, Podhale, Mazowsze,
  Kurpie, Warmia) zaznacza reguły fonetyczne typowe dla gwar regionu,
  np. mazurzenie albo udźwięczniającą fonetykę międzywyrazową. Wybór jest
  zapamiętywany; pojedyncze reguły można potem zmienić.
- **Reguły mazurzenia:** nowe propozycje „sz” → „s”, „cz” → „c”
  i „ż” → „z” (szafa → safa, czas → cas, żaba → zaba).

- **Pola tematyczne:** nowe polecenie „Pola tematyczne…” w menu przycisku
  eksportu grupuje słowa kluczowe wywiadu w tematy (m.in. rolnictwo, dom,
  rodzina, chrzest, wesele, pogrzeb, święta, jedzenie, wojna) z liczbą
  wystąpień i formami z tekstu. Słowa są sprowadzane do formy słownikowej,
  a przy przypisanych mówcach liczą się tylko wypowiedzi informatorów.
  Listę można zapisać do CSV albo XLSX.

- **Części mowy w eksporcie:** okno „Eksportuj jako…” ma grupę
  „Podświetl części mowy” - zaznaczone części mowy dostają w DOCX, ODT
  i PDF tło w swoim kolorze, jak w edytorze. Na starcie zaznaczone są
  części mowy podświetlane w edytorze; bez zaznaczenia plik powstaje
  bez podświetleń.

- **Zapis szkicu ASR w profilu notacji:** profil obejmuje też zapis
  szkicu - skróty w pełnym brzmieniu, zapis mowy, zapis dosłowny, układ
  „pytanie - odpowiedź” i region gwary. Po przełączeniu profilu panel ASR
  od razu pokazuje jego ustawienia. Starsze pliki profili dostają
  ustawienia domyślne, a region nieznany w tej wersji programu jest
  pomijany.

## 0.8.2 - 2026-11-14

- **Zaimki rzeczowne w podświetleniu części mowy:** „kto”, „nikt”, „nic”,
  „ktoś”, „wszystko”, „tamto” i ich odmiany są podświetlane jako zaimki,
  a nie jako rzeczowniki.

- **Nosówki przed spółgłoską szczelinową:** nowe reguły fonetyczne
  zapisują „ę” i „ą” przed f, w, s, z, sz, ż, rz, ś, ź, ch, h jako „eⁿ”
  i „oⁿ” (szczęście → szczeⁿście, wąsy → woⁿsy) i są domyślnie zaznaczone
  w panelu ASR. Przed miękkim ś/ź można wybrać wariant z „ń” w indeksie
  górnym (gęsi → geńsi).

- **Sprawdzenie gotowej transkrypcji bez ponownego ASR:** przycisk
  **Sprawdź tekst** w kroku „Reguły” panelu Szkic ASR stosuje reguły
  szkicu do transkrypcji, która już jest w edytorze - np. zrobionej przed
  aktualizacją. Reguły fonetyczne (także zapisane reguły nauczone)
  i zapis szkicu z ustawień (skróty w pełnym brzmieniu, zapis mowy)
  trafiają na listę **Zmiany i propozycje do przeglądu** jako propozycje,
  bez zmiany tekstu i z pominięciem słów z indeksem górnym. Akapitom bez
  mówcy program proponuje mówców według układu „pytanie - odpowiedź”
  (pytania - badacz, reszta - informator), a powtarzalne poprawki szkicu
  od razu dają propozycję nowej reguły.

- **Komunikaty Qt w dzienniku programu:** ostrzeżenia i informacje
  biblioteki Qt (np. o odtwarzaniu albo rysowaniu ikon) trafiają do pliku
  `transkryptor.log` - ostrzeżenia z nazwą aktywnego okna, co ułatwia
  ustalenie przyczyny zgłoszonego problemu. Informacje nie zaśmiecają już
  konsoli.

## 0.8.1 - 2026-11-13

- **Czytelniejsze okno „Mówcy nagrania”:** okno otwiera się w rozmiarze,
  w którym widać cały opis i kilka wierszy tabeli, z tytułem jak inne
  okna programu. Przyciski OK i Anuluj we wszystkich oknach nie mają już
  ikon z motywu systemu.
- **Czerwony przycisk „Usuń model…”:** usunięcie modelu w panelu Szkic
  ASR to czerwony przycisk z ikoną kosza; gdy w wąskim panelu brakuje
  miejsca, zostaje sam kosz (opis pokazuje podpowiedź).
- **Panel Szkic ASR nie jest ucinany z prawej:** najwęższy panel
  dopasowuje się do treści (także przy większej czcionce systemu), długie
  podpisy pól łamią się na dwa wiersze, a lista modeli nie poszerza panelu.
- **Prostszy krok „Szkic z nagrania” w panelu Szkic ASR:** krok zaczyna
  się od danych nagrania - miejscowości, gminy/powiatu, roku urodzenia
  i płci informatora. To te same pola co w metryczce (zmiana w jednym
  miejscu widać w drugim), a miejsce nagrania podpowiada modelowi nazwy
  własne. Metryczka ma nowe pole **Płeć informatora** (dane osobowe -
  pomijane w eksporcie anonimizowanym). **Tylko fragment A-B** stoi
  zaraz pod przyciskiem szkicu, a kontekst nagrania, słownik projektu
  i **Rozpoznaj fragment A-B** są w zwiniętych **Więcej opcjach**, a listy **Segmenty i pewność** oraz **Zmiany i propozycje do
  przeglądu** są zwinięte - liczba pozycji stoi w ich tytule.

- **Rozmówcy w panelu Szkic ASR:** w kroku „Szkic z nagrania” widać
  zawsze, kim są rozmówcy nagrania (np. B - Badacz; I - Informator),
  a przycisk **Mówcy…** pozwala poprawić ich listę jeszcze przed
  transkrypcją. Pole **Liczba mówców** nie znika, gdy nie da się go użyć -
  podpis wyjaśnia, że trzeba włączyć podział na mówców albo pobrać model
  mówców, a w układzie pytanie - odpowiedź szkic dzieli się na B i I.

- **Więcej miejsca na transkrypcję:** listę ostrzeżeń zapisu można zwinąć
  strzałką przy nagłówku - zostaje sam nagłówek z licznikiem, a edytor
  zajmuje zwolnione miejsce. Program pamięta zwinięcie. Przełącznik
  spektrogramu stoi teraz w jednym wierszu z przełącznikiem fali
  dźwiękowej, a edytor dostaje na starcie większą część okna.

- **Prostsza lista na stronie statusu zgłoszeń:** lista nie pokazuje już
  numerów zgłoszeń - przerwy w numeracji wyglądały jak zgubione
  zgłoszenia. Po wysłaniu formularza strona informuje, że rejestracja
  zgłoszenia potrwa do minuty, a lista zgłoszeń pobiera zawsze aktualny
  stan zamiast zapamiętanego przez przeglądarkę.
- **Wersja wydania na stronie statusu zgłoszeń:** zrobione zgłoszenie
  pokazuje na [Status zgłoszeń](https://transkryptorapp.pl/zgloszenia.html),
  w której wersji trafiło do programu (np. **Wydane 0.8.0** - kliknięcie
  otwiera historię zmian tej wersji), albo **Zrobione, niewydane**, gdy
  czeka na najbliższe wydanie. Zgłoszenia dotyczące strony projektu nie
  czekają na wydanie programu: są **Wdrożone**, gdy zmiana jest już na
  stronie, albo **Niewdrożone**. Nowy filtr **Czeka na wydanie** pokazuje
  gotowe zgłoszenia, które jeszcze nie trafiły do programu ani na stronę.
  Wydanie programu i wdrożenie strony same nadają zgłoszeniom na GitHubie
  etykietę z numerem wersji albo „wdrożone”.

## 0.8.0 - 2026-11-13

- **Mapa pokrycia transkrypcji na fali:** pod falą dźwiękową pasek
  pokazuje, które fragmenty nagrania mają już tekst (według kotwic szkicu
  ASR i znaczników czasu), a luki bez tekstu dłuższe niż 3 s są
  podświetlone - cisza wykryta w nagraniu nie jest liczona jako luka. Pod
  falą jest też miniatura całego nagrania z tą samą mapą i ramką
  widocznego fragmentu powiększonej fali; kliknięcie przewija nagranie.
  Nagłówek fali podaje procent pokrycia i liczbę luk (np. „Pokrycie: 82% ·
  luki: 3”). **Następna luka** (F6) i **Poprzednia luka** (Shift+F6)
  przewijają nagranie do początku luki i stawiają kursor tekstu w miejscu,
  gdzie brakuje transkrypcji; skróty zmienisz na zakładce **Skróty**.
  Okno **Statystyki projektu** pokazuje te same luki (liczbę i łączny czas).
- **Spektrogram fragmentu:** zwijany panel **Spektrogram** pod falą
  pokazuje spektrogram pętli A-B, a bez pętli - widocznego fragmentu
  powiększonej fali, do 15 s (dłuższy zakres nie jest liczony, żeby nie
  obciążać programu). Kursor odtwarzania przesuwa się po spektrogramie,
  a kliknięcie i przeciągnięcie działają jak na fali (przewinięcie i pętla
  A-B). Liczenie odbywa się w tle. Na zakładce **Odtwarzacz** wybierzesz
  zakres częstotliwości (0-5 kHz albo 0-8 kHz) i okno: szerokopasmowe
  (formanty) albo wąskopasmowe (harmoniczne). Kolory spektrogramu
  dopasowują się do motywu jasnego i ciemnego. Samouczek **Odtwarzacz
  i nagranie** opisuje mapę pokrycia i spektrogram.

- **Statystyki projektu:** nowe okno w menu przycisku eksportu pokazuje,
  jaka część nagrania jest przetranskrybowana (pokrycie tekstem według
  kotwic czasowych szkicu ASR i znaczników czasu), ile jest w niej luk
  i jaka część jest zweryfikowana, czas
  pracy nad projektem (łącznie i dzisiaj), tempo w minutach nagrania na
  godzinę pracy, szacowany czas do końca, liczbę słów (także na mówcę),
  otwarte komentarze i ostrzeżenia. Tabelę można zapisać do CSV albo XLSX.
  Czas pracy rośnie tylko przy pracy w programie (edycja, ruch kursora,
  odtwarzanie) - przerwa dłuższa niż 2 minuty się nie liczy - i jest
  zapisywany w pliku projektu; starsze projekty zaczynają od zera.
  W ustawieniach, na zakładce **Projekt**, można ustawić **dzienny cel**
  (np. 20 minut nagrania) - postęp dnia widać wtedy w pasku stanu.
  W zakładce **Metryczki** okna **Korpus** doszły kolumny **Czas pracy**,
  **Przetranskrybowano** i **Zweryfikowano**.
- **Migawki projektu:** **Zapisz migawkę…** w menu przycisku zapisu
  zapamiętuje bieżący stan pracy z krótkim opisem (np. „przed recenzją”).
  Migawki automatyczne powstają przed wstawieniem szkicu ASR, importem
  DOCX i ujednoliceniem wielokropków. **Historia projektu…** pokazuje listę
  migawek (data, opis, liczba słów) z przyciskami **Porównaj z bieżącym**
  (widok porównania wersji) i **Przywróć** - bieżący stan zostaje
  wcześniej zapisany jako migawka, więc przywrócenie da się cofnąć.
  Migawki leżą w katalogu danych programu; automatycznych zostaje najwyżej
  20 z ostatnich 30 dni.
- **Paczka do przekazania:** **Eksportuj paczkę…** (menu przycisku
  eksportu) tworzy jeden plik `.tkpack` z projektem, nagraniem, własnymi
  regułami fonetycznymi, wstawkami, ustawieniami notacji i walidatora oraz
  szablonem DOCX. Przed zapisem widać zawartość i rozmiar paczki (z
  ostrzeżeniem przy bardzo dużym nagraniu); nagranie można pominąć, gdy
  weryfikator już je ma - wtedy po otwarciu wskazuje własną kopię, a
  program sprawdza ją po sumie kontrolnej. **Otwórz paczkę…** (menu
  przycisku otwierania) albo upuszczenie pliku na okno rozpakowuje paczkę
  do wybranego katalogu i otwiera projekt; reguły, wstawki i ustawienia
  notacji z paczki można przyjąć, scalić z własnymi albo pominąć.
- **Samouczki w programie:** krótkie przewodniki po oknie podświetlają
  kolejne elementy (z pulsującą ramką i resztą okna przyciemnioną)
  i wyjaśniają, do czego służą. Do wyboru: **Pierwsze kroki**,
  **Odtwarzacz i nagranie**, **Notacja i ostrzeżenia**, **Wyszukiwanie
  i podświetlanie** (wyszukiwanie, zamiana, podświetlanie fraz i części
  mowy, korpus), **Szkic ASR**, **Tryb recenzji**, **Projekt i eksport**
  (z metryczką nagrania) oraz **Organizacja pracy**
  (statystyki, dzienny cel, migawki i paczka do przekazania). „Pierwsze
  kroki” startują same przy pierwszym uruchomieniu; **Pomiń samouczek**
  (albo Esc) zamyka przewodnik w każdej chwili, a po ukończeniu lub
  pominięciu nie pokazuje
  się on już przy starcie. Do samouczków wrócisz przyciskiem **Samouczki**
  na dole okna albo w ustawieniach, na nowej zakładce **Samouczki** - tam
  też włączysz ponownie „Pierwsze kroki” przy uruchomieniu. Opisy podają
  skróty klawiszowe tak, jak są ustawione w programie.
- **Status zgłoszeń na stronie projektu:** nowa podstrona
  [Status zgłoszeń](https://transkryptorapp.pl/zgloszenia.html) pokazuje
  zgłoszone błędy i pomysły z GitHuba - tytuł, numer, rodzaj i stan
  (**Otwarte**, **W toku**, **Zrobione** albo **Odrzucone**) z odnośnikiem
  do szczegółów. Nie trzeba już wchodzić na GitHuba, żeby sprawdzić, co
  dzieje się ze zgłoszeniem. Filtry **Aktywne / Zrobione / Odrzucone /
  Wszystkie** z liczbą zgłoszeń przełączają widok (domyślnie aktywne),
  a długa lista jest podzielona na strony po 20 zgłoszeń. Filtr i numer
  strony są w adresie, więc można podać odnośnik do konkretnego widoku. Odnośnik do podstrony jest w stopce każdej
  strony i w potwierdzeniu wysłania formularza zgłoszeń.
- **Gotowość do oddania** - nowe okno w menu przycisku eksportu zbiera
  w jednym miejscu to, co zostało do sprawdzenia: ostrzeżenia walidatora,
  niesprawdzone niepewne słowa, otwarte komentarze, akapity bez mówcy (gdy
  dokument ma mówców) i puste pola metryczki. Dwuklik albo Enter na pozycji
  przechodzi do miejsca w tekście lub do pola metryczki. Raport pokazuje się
  też przed każdym eksportem, jeśli jest coś do sprawdzenia (przyciski
  **Eksportuj mimo to** i **Anuluj**); pole „Pokazuj ten raport przed
  eksportem” wyłącza to zachowanie.
- **Rozwiązywanie komentarzy:** przycisk **Rozwiąż** w panelu komentarzy
  (i pozycja w menu kontekstowym tekstu) oznacza komentarz jako rozwiązany,
  a **Otwórz ponownie** przywraca go do otwartych. Filtr **Pokaż:
  Wszystkie / Otwarte / Rozwiązane** nad listą i licznik otwartych
  komentarzy ułatwiają cykl z weryfikatorem. Rozwiązany komentarz zostaje
  w projekcie i w eksporcie DOCX, ale jego fragment nie ma tła, a skróty
  „następny/poprzedni komentarz” prowadzą tylko po otwartych.
- **Reguły fonetyczne z poprawek:** gdy w szkicu ASR kilka razy (domyślnie 3) poprawisz ten sam wzorzec - np. „e” na „y” albo dopiszesz „n”
  w indeksie górnym - w pasku stanu pojawi się **Propozycja reguły**
  z liczbą poprawek. Kliknięcie otwiera zakładkę **Reguły fonetyczne**
  w ustawieniach z gotową regułą (wzorzec, zamiennik z indeksem górnym,
  przykład), którą można sprawdzić w podglądzie, poprawić i zapisać. Gdy
  wszystkie poprawki mają tę samą literę obok zmiany, wzorzec ją uwzględnia.
  Menu przycisku pozwala odrzucić propozycję do końca pracy programu.
- **Wygłosowe „ę” w szkicu ASR:** nowa wbudowana reguła fonetyczna
  zamienia końcowe „ę” na „e”, tak jak zwykle brzmi ono w mowie (się →
  sie, myszkę → myszke, szyję → szyje). Reguła jest domyślnie zaznaczona
  w panelu ASR, więc działa od razu po wstawieniu szkicu; przy nagraniu
  osoby mówiącej hiperpoprawnie wystarczy ją odznaczyć.
- **Szkic ASR z fragmentu A-B:** pod przyciskiem **Utwórz szkic ASR
  z nagrania** jest pole **Tylko fragment A-B**. Po jego zaznaczeniu szkic
  powstaje tylko z fragmentu nagrania między punktami A i B pętli, a nie
  z całego nagrania - nie trzeba już uruchamiać transkrypcji drugi raz.
  Taki szkic działa jak pełny: ma listę segmentów, kotwice czasowe
  i przycisk **Wstaw szkic ponownie**. Przycisk **Rozpoznaj fragment A-B**
  nadal wstawia rozpoznany fragment w miejsce kursora. Samouczek **Szkic
  ASR** opisuje nową opcję.
- **Podświetlanie fraz:** przycisk **Podświetl** w pasku wyszukiwania
  podświetla na stałe wszystkie wystąpienia wpisanej frazy, jak zakreślacz
  w edytorze tekstu. Każda fraza ma inny kolor, podświetlenia zostają po
  zamknięciu paska i nadążają za pisaniem; działają opcje wyszukiwania
  (wielkość liter, całe słowa, wyrażenie regularne). Gdy wpisana fraza
  jest już podświetlona, przycisk jest wciśnięty i zmienia się w **Usuń
  podświetlenie** - kliknięcie usuwa podświetlenie. Nowy przycisk
  **Podświetlenia** na pasku narzędzi pokazuje listę fraz z liczbą
  wystąpień - odznaczenie frazy usuwa jej podświetlenie, a **Usuń wszystkie
  podświetlenia fraz** czyści listę. Podświetlenia nie trafiają do projektu
  ani do eksportu. Samouczek **Wyszukiwanie i podświetlanie** opisuje nową
  funkcję.
- **Podświetlanie części mowy:** w menu **Podświetlenia** na pasku
  narzędzi można zaznaczyć części mowy - rzeczowniki, czasowniki,
  przymiotniki, przysłówki, zaimki, liczebniki, przyimki, spójniki,
  partykuły i wykrzykniki - jedną albo kilka naraz, każdą w innym kolorze.
  Podświetlenia nadążają za pisaniem i nie trafiają do projektu ani do
  eksportu. Części mowy rozpoznaje dołączony analizator morfologiczny
  Morfeusz 2 ze słownikiem SGJP (działa offline), ale bez kontekstu
  zdania: słowo wieloznaczne dostaje jedną część mowy (np. „szybko” to
  przysłówek, „piękne” - przymiotnik), więc zdarzają się pomyłki („piec”
  jest oznaczany jako czasownik). Formy spoza słownika (gwarowe, zapis
  fonetyczny) nie są podświetlane. Samouczek **Wyszukiwanie
  i podświetlanie** opisuje nową funkcję.
- **Labializacja w szkicu ASR tylko jako propozycja:** reguła dopisująca
  „ᵘ” przed początkowym „o-” (od → ᵘod) nie jest już domyślnie zaznaczona
  w panelu ASR, bo zmieniała prawie każde słowo zaczynające się na „o”.
  Jej dopasowania pojawiają się na liście przeglądu jako propozycje do
  zatwierdzenia; kto chce stosować ją automatycznie, zaznacza ją w kroku
  **Reguły zapisu fonetycznego**.
- **Postęp transkrypcji fragmentu A-B:** okno „Trwa transkrypcja” nie
  stoi już długo na „Szacowanie pozostałego czasu”. Pozostały czas pojawia
  się od razu po pierwszych rozpoznanych fragmentach (najpierw szacunek
  z zapasem, potem dokładniejszy), a przed nimi okno wyjaśnia, że trwa
  wczytywanie modelu i nagrania. Postęp rośnie także na odcinkach bez
  mowy (cisza, muzyka) - dotyczy to fragmentu A-B i transkrypcji długich
  nagrań fragmentami.
- **Skróty w szkicu ASR w pełnym brzmieniu:** skróty, które wstawia model
  (np., tzw., m.in., itp., itd., tj., tzn., wg, a „ok.” przed liczbą),
  trafiają do szkicu tak, jak zostały wypowiedziane: „na przykład”, „między
  innymi”, „i tak dalej”. „tzw.” jest odmieniane zgodnie z następnym słowem
  („tak zwaną myszkę”, „tak zwanego domu”). Zachowanie wyłączysz
  w ustawieniach, na zakładce **ASR**, w nowej części **Zapis szkicu**.
- **Szkic ASR zapisany jak mowa:** szkic trafia do edytora małymi
  literami, bez przecinków, kropek, średników i dwukropków - zostają znaki
  zapytania, wykrzykniki i wielokropki. Nazwy własne (np. „Poznań”,
  „Kasia”, nazwy wsi spoza słownika) zachowują wielką literę, podobnie jak
  skrótowce („PRL”). Opcję **Małe litery, bez przecinków i kropek**
  wyłączysz w ustawieniach, na zakładce **ASR**, w części **Zapis szkicu**.
- **Powtórzenia w szkicu ASR:** model rzadziej pomija powtórzone wyrazy
  („no no”, „to to”), bo dostaje przykład mowy zapisanej dosłownie. Na
  nagraniu wywiadu gwarowego szkic z modelu medium zachował m.in. „no no
  nie ma okresu”. Opcję **Zapis dosłowny: powtórzenia i „nie?”** wyłączysz
  w ustawieniach, na zakładce **ASR**, w części **Zapis szkicu**. Model
  large-v3 zapisuje powtórzenia częściej także bez niej.
- **Fatyczne „nie?” w szkicu ASR:** szkic częściej zachowuje fatyczne
  „nie?” na końcu wypowiedzi („…sie wybudowali, nie?”), zapisane ze znakiem
  zapytania. Na nagraniu wywiadu gwarowego model medium zapisał wszystkie
  sześć takich „nie?” z trzech minut nagrania (wcześniej trzy). Działa
  w ramach opcji **Zapis dosłowny: powtórzenia i „nie?”** na zakładce
  **ASR**. Program odróżnia też takie „nie?”, „co nie?” i „prawda?” od
  prawdziwych pytań.
- **Układ pytanie - odpowiedź w szkicu ASR:** nowe pole **Układ pytanie -
  odpowiedź** w kroku **Szkic z nagrania** panelu ASR dzieli szkic na
  zdania: każde zdanie ze znakiem zapytania trafia do osobnego wersu
  badacza (B), a odpowiedź - do wersu informatora (I), każdy ze
  znacznikiem czasu. Tak układają się też pytania metryczki nagrywane na
  początku wywiadu („Imię i nazwisko?”, „Rok i miejsce urodzenia?”).
  Fatyczne „nie?” na końcu odpowiedzi nie jest traktowane jako pytanie.
  Układ zastępuje podział na mówców według głosu, więc transkrypcja jest
  przy nim szybsza. Samouczek **Szkic ASR** opisuje nową opcję.
- **Kwestionariusz wywiadu:** w kroku **Szkic z nagrania** panelu ASR
  można przed transkrypcją wczytać spis pytań wywiadu z pliku .txt albo
  .docx (jedno pytanie w wierszu; numeracja, punktory i nagłówki działów
  pisane wielkimi literami są pomijane). Przy włączonym **Układzie
  pytanie - odpowiedź** zdania podobne do pytań z kwestionariusza trafiają
  do wersu badacza także wtedy, gdy model nie postawił znaku zapytania
  (np. „Rok i miejsce urodzenia”). Kwestionariusz zapisuje się
  w projekcie. Samouczek **Szkic ASR** opisuje nową funkcję.

## 0.7.0 - 2026-10-26

- **Zgłoś problem lub pomysł** - nowy przycisk na dole okna (obok „Co
  nowego”) otwiera w przeglądarce formularz na stronie programu. Błąd albo
  pomysł można zgłosić bez konta na GitHubie; wersja programu i systemu są
  wpisane w formularz automatycznie. Program niczego nie wysyła sam.
- Okno **Korpus** (przycisk na pasku narzędzi, skrót `Ctrl+Shift+F` -
  można go zmienić w zakładce **Skróty**) do pracy na wszystkich
  projektach w folderze (także w podfolderach). Domyślnie otwiera folder
  bieżącego projektu, a bieżący projekt jest czytany z edytora - razem
  z niezapisanymi zmianami. Projekty, których nie da się odczytać, są
  pomijane z informacją obok liczby projektów. Wczytywanie folderu,
  wyszukiwanie i liczenie form działają w tle: na ten czas program jest
  zablokowany (nakładka ze spinnerem, postępem i przyciskiem **Przerwij**),
  a przerwanie zostawia poprzednie wyniki.
- **Wyszukiwanie w wielu projektach:** słowo, forma gwarowa albo wyrażenie
  regularne (opcje jak w pasku wyszukiwania, także „Tylko informator”).
  Wyniki to konkordancja: projekt, mówca, kontekst z lewej i prawej strony
  (w obrębie wypowiedzi), trafienie i czas w nagraniu. **Odsłuchaj**
  odtwarza fragment w pętli we własnym odtwarzaczu okna (nagranie okna
  głównego jest wtedy pauzowane), a **Przejdź do miejsca** albo dwuklik
  otwiera projekt (z pytaniem o niezapisane zmiany) i zaznacza trafienie
  w tekście.
- **Słownik form:** lista unikalnych form bieżącego projektu albo całego
  folderu z liczbą wystąpień i projektów, a pod nią wszystkie wystąpienia
  wybranej formy z kontekstem, odsłuchem i przejściem do miejsca. Indeks
  górny jest częścią formy (zapis `be^ndzie`), więc różne zapisy tej samej
  realizacji są widoczne osobno. Kolumna **Formy podobne** i opcja **Tylko
  z podobnymi** wskazują formy różniące się jednym znakiem (np. `jag`
  i `jak`) - kandydatów na niespójność zapisu. Listę form można filtrować
  i wyeksportować do CSV albo XLSX.
- **Zbiorczy eksport metryczek:** zakładka **Metryczki** pokazuje katalog
  nagrań (jeden wiersz na projekt: plik projektu, pola metryczki według
  ustawień, autor i data transkrypcji, mówcy, nagranie z sumą SHA-256,
  liczba słów, słowa informatorów, komentarze) i zapisuje go do CSV (UTF-8,
  czytelny w Excelu) albo XLSX. Eksport **TEI XML** zapisuje cały korpus
  w standardzie TEI P5 (`teiCorpus`): metryczki w nagłówkach, mówcy,
  wypowiedzi z czasami nagrania i indeksem górnym. Opcja **Anonimizuj**
  pomija pola osobowe i etykiety informatorów, jak eksport anonimizowany.
- Menu **Dźwięk** w karcie odtwarzacza: suwak głośności oraz filtry
  odsłuchu - **Wzmocnij ciche fragmenty** (wyrównuje głośność mowy, np.
  cichego informatora daleko od mikrofonu), **Tłum szum niskich tonów**
  (dudnienie, wiatr, brum sieci) i wybór kanału nagrania stereo (oba, tylko
  lewy, tylko prawy - np. osobne mikrofony badacza i informatora). Filtry
  działają na kopii nagrania przygotowywanej w tle (postęp obok przycisku);
  do tego czasu gra oryginał, a po podmianie odtwarzanie trwa dalej z tego
  samego miejsca. Kopia jest zapisywana w pamięci podręcznej (bezstratny
  FLAC, zostają 3 ostatnio używane), więc przy kolejnym otwarciu działa od
  razu. Plik nagrania się nie zmienia, a szkic ASR i fala dźwiękowa
  korzystają z oryginału. Głośność i filtry są pamiętane.
- Przejścia „od problemu do problemu”: **F8** / **Shift+F8** zaznacza
  następne / poprzednie niepewne słowo szkicu ASR i od razu odtwarza je
  w pętli (do pauzy), a pasek stanu pokazuje, które to słowo z ilu i jego
  pewność. **F7** / **Shift+F7** przechodzi do następnego / poprzedniego
  komentarza recenzji (fragment w tekście i komentarz w panelu). Po
  ostatnim miejscu wyszukiwanie wraca na początek tekstu. Skróty można
  zmienić w zakładce **Skróty**.
- Postęp weryfikacji nagrania: przycisk **Sprawdzono N%** w karcie
  odtwarzacza pokazuje, jaka część nagrania jest już sprawdzona.
  **F9** („Oznacz jako sprawdzone do bieżącego miejsca”) oznacza nagranie
  od końca poprzedniego sprawdzonego fragmentu do pozycji odtwarzania,
  a **Shift+F9** („Przejdź do niesprawdzonego miejsca”) przewija nagranie
  i ustawia kursor w tekście tam, gdzie skończyła się weryfikacja - także
  po ponownym otwarciu projektu. Zaznaczony tekst powiązany z nagraniem
  można oznaczyć jako sprawdzony albo niesprawdzony z menu kontekstowego.
  Sprawdzone fragmenty są widoczne na fali dźwiękowej (zielony pasek u góry
  i tło). Postęp jest zapisywany w pliku projektu; zmiana nagrania go
  usuwa (program wcześniej pyta).
- Zapisanie okna **Ustawienia…** nie kasuje już zapamiętanego podpisu
  komentarzy recenzji.
- Bezpieczniejsza aktualizacja na Windows: pobrany instalator jest
  blokowany przed zapisem i usunięciem od chwili sprawdzenia podpisu aż do
  zamknięcia programu, więc między weryfikacją a uruchomieniem (także
  z monitem UAC) inny program nie może go podmienić.
- Komentarze recenzji: do zaznaczonego fragmentu można dodać komentarz
  (menu kontekstowe **Dodaj komentarz…**, skrót `Ctrl+Alt+M` albo panel
  **Komentarze** na pasku narzędzi) z podpisem autora i datą, a na
  komentarz - odpowiedzieć. Komentowane fragmenty mają w tekście tło, po
  najechaniu widać treść; z panelu można przejść do fragmentu i odsłuchać
  go z nagrania. Komentarz przesuwa się razem z tekstem przy edycji,
  a gdy fragment zostanie usunięty, komentarz zostaje z cytatem. Komentarze
  są zapisywane w pliku projektu - projektu z komentarzami nie otworzy już
  starsza wersja programu.
- Eksport DOCX zawiera komentarze recenzji jako komentarze Worda przy
  komentowanym fragmencie, z odpowiedziami w treści komentarza. Eksport
  anonimizowany i pozostałe formaty komentarzy nie zawierają.
- **Porównaj z…** (menu przycisku **Otwórz**): bieżący projekt można
  porównać z innym plikiem projektu tego samego nagrania, np. wersją
  poprawioną przez weryfikatora. Obie wersje są widoczne obok siebie -
  po lewej bieżący dokument, po prawej porównywana (tylko do odczytu) -
  a panel **Porównanie** wymienia zmiany: wstawienia, usunięcia, zmiany
  tekstu, indeksu górnego i mówcy akapitu. Kliknięcie zmiany zaznacza ją
  w obu wersjach, **Odsłuchaj** odtwarza fragment z nagrania. Zmiany
  przyjmuje się albo odrzuca pojedynczo lub wszystkie naraz, a każdą
  decyzję można cofnąć (`Ctrl+Z`). Na czas porównania bieżący tekst jest
  tylko do odczytu; **Zakończ porównanie** zostawia dokument z przyjętymi
  zmianami.

## 0.6.0 - 2026-10-24

- Import DOCX dużego dokumentu jest kilkukrotnie szybszy (np. 3000
  akapitów - ok. 0,3 s zamiast 2 s).
- **Ustawienia…**: sekcje (Wygląd, Odtwarzacz, … ASR, Dziennik logów) są
  listą po lewej stronie okna, zawsze widoczną w całości - wcześniej
  ostatnie zakładki chowały się za krawędzią okna. Długie sekcje (np. ASR)
  przewijają się, zamiast ściskać pola.
- **Liczba mówców** jest też w panelu **Szkic ASR** (krok 3, nad
  przyciskiem transkrypcji), gdy podział na mówców jest włączony - można ją
  szybko zmienić przed rozpoznaniem każdego nagrania. Wybór jest pamiętany
  i ten sam co w **Ustawieniach…**.
- Więcej żartobliwych komunikatów w trakcie transkrypcji: pula wzrosła
  z 30 do 50, więc teksty rzadziej się powtarzają.
- Dziennik błędów: program zapisuje lokalnie plik `transkryptor.log`
  z informacjami technicznymi o błędach i awariach (także procesu ASR),
  które pomagają znaleźć przyczynę problemu. Nic nie jest wysyłane -
  plik można samemu dołączyć do zgłoszenia na GitHubie. Dziennik jest po
  angielsku i nie zawiera tekstu transkrypcji, metryczki, kontekstu ASR ani
  nazw i ścieżek plików użytkownika. Dostęp do niego daje nowa zakładka
  **Ustawienia…** → **Dziennik logów** (dla zaawansowanych użytkowników):
  odnośnik do folderu dziennika i przycisk **Zgłoś problem…** (formularz
  zgłoszenia w przeglądarce).
- Ostrzeżenia w tekście: problemy z notacją są podkreślone falistą linią
  bezpośrednio w edytorze (pomarańczową - ostrzeżenia, szarą - wskazówki),
  a po najechaniu myszą widać opis. Podkreślenia nie trafiają do DOCX.
- Nowe reguły walidatora: `(!)` / `(?)` przylegające do następnego słowa
  (VAL-06), kilka spacji z rzędu (VAL-07), spacja przed `]` (VAL-08),
  zagnieżdżone dopiski `[ [ ] ]` (VAL-09) i indeks górny na znaku innym niż
  `m`, `n`, `u` (VAL-10). Wskazówkę o `m`/`n`/`u` bez indeksu górnego
  (VAL-11) można włączyć w ustawieniach - domyślnie jest wyłączona.
- W **Ustawieniach…** nowa zakładka **Walidator**: każdą regułę można
  włączyć albo wyłączyć.
- **Ignoruj tutaj** w menu kontekstowym edytora i listy ostrzeżeń pomija
  jedno konkretne ostrzeżenie; pozostałe wystąpienia tej reguły są nadal
  zgłaszane. Zignorowanie jest zapisywane w pliku projektu. Projekty
  z wersji 0.5.0 otwierają się bez zmian; projektu zapisanego w nowej
  wersji nie otworzy już wersja 0.5.0.
- Własne reguły fonetyczne: w **Ustawieniach…** nowa zakładka **Reguły
  fonetyczne**. Regułę opisuje wzorzec (wyrażenie regularne na słowie albo
  parze sąsiednich słów) i zamiennik, w którym `^m` oznacza „m” w indeksie
  górnym. Podgląd pokazuje działanie na przykładzie i liczbę dopasowań
  w bieżącym tekście. Własne reguły pojawiają się w panelu **Szkic ASR**
  razem z wbudowanymi; zestaw można wyeksportować do pliku `.toml`
  i zaimportować u innego badacza.
- Nowe reguły wbudowane: redukcja „ł” między samogłoskami
  (wiedziałam → wiedziaam), udźwięcznienie na granicy słów (kiedyś jak →
  kiedyź jak, jak nowy → jag nowy), wygłosowe „ch” → „h” (tych → tyh),
  końcowe „ą” → „óᵐ” (są → sóᵐ) i labializacja w środku słowa
  (kosa → kᵘosa). Mają orientacyjną pewność i domyślnie nie są stosowane
  automatycznie - ich dopasowania pojawiają się jako propozycje.
- Gdy propozycje dwóch reguł dotyczą tego samego fragmentu, pierwszeństwo
  ma reguła zaznaczona do automatycznego stosowania.
- Błędna reguła w pliku reguł nie blokuje programu: przy starcie pojawia się
  komunikat ze wskazaniem reguły i pola, a pozostałe reguły działają.
  Wzorzec, którego dopasowanie trwa zbyt długo, jest przerywany bez
  zawieszania okna.
- Własne skróty klawiaturowe: w **Ustawieniach…** nowa zakładka
  **Skróty** pozwala zmienić skrót każdego znacznika notacji, indeksu
  górnego, odtwarzacza, wyszukiwania i poleceń projektu oraz dodać skrót
  zapasowy (np. pedał nożny). Program ostrzega przed zapisem, gdy skrót jest
  już zajęty przez inną akcję albo przez edycję tekstu (kopiuj, cofnij…).
  Nowe skróty działają od razu, a podpowiedzi przycisków pokazują bieżące
  skróty. **Przywróć wszystkie domyślne** wraca do skrótów fabrycznych.
- Wstawki: w zakładce **Wstawki** można zapisać często używane formy, np.
  `so^m` (`^m` - „m” w indeksie górnym), i przypisać im skróty - kolejne
  wstawki dostają podpowiedź `Alt+1`…`Alt+9`. Wstawkę wstawia się skrótem
  albo z menu **Wstawki** na pasku narzędzi; jedno cofnięcie usuwa ją
  w całości.
- Autouzupełnianie (domyślnie wyłączone, **Ustawienia…** → **Notacja**):
  po wpisaniu dwóch liter edytor podpowiada pasujące wstawki i słowa użyte
  już w tekście; Enter lub Tab wstawia podpowiedź.
- Tekst powiązany z nagraniem: szkic ASR zapamiętuje, z którego miejsca
  nagrania pochodzi każde zdanie (segment). **Ctrl+klik** w tekst albo skrót
  **Ctrl+Shift+Spacja** („Odtwórz od miejsca w tekście”) odtwarza nagranie od
  początku segmentu (z wyprzedzeniem z ustawień). Podczas odtwarzania
  podświetlany jest segment odpowiadający bieżącemu miejscu, a edytor
  przewija się za nim - przewijanie można wyłączyć w **Ustawieniach…**
  (zakładka **Odtwarzacz**). Powiązania przesuwają się razem z edycją
  tekstu i są zapisywane w pliku projektu.
- Ręczne znaczniki czasu: skrót **Ctrl+Shift+T** wstawia w miejscu kursora
  znacznik bieżącej pozycji nagrania (mały trójkąt w tekście). **Ctrl+klik**
  obok znacznika odtwarza nagranie dokładnie od zapisanego czasu. Znacznik
  usuwa się z menu kontekstowego; nie trafia do eksportu DOCX. Oba nowe
  skróty można zmienić w zakładce **Skróty**.
- Niepewne słowa: szkic ASR zna czas i pewność każdego słowa. Słowa,
  których model nie jest pewien, są podkreślone czerwonymi kropkami (inaczej
  niż ostrzeżenia notacji); po najechaniu myszą widać pewność.
  **Ctrl+klik** w słowo odtwarza dokładnie to słowo w pętli (do pauzy).
  Poprawione słowo traci podkreślenie. Podkreślenia nie trafiają do DOCX.
  W **Ustawieniach…** (zakładka **ASR**) można wyłączyć podkreślenia,
  zmienić próg pewności (domyślnie 40%, wartość orientacyjna) albo wyłączyć
  rozpoznawanie słów, które wydłuża transkrypcję.
- Rozpoznanie fragmentu: przycisk **Rozpoznaj fragment A-B** w panelu
  **Szkic ASR** rozpoznaje tylko fragment nagrania między punktami A i B
  pętli. Wynik trafia w miejsce kursora (albo zastępuje zaznaczony tekst)
  z regułami fonetycznymi i powiązaniem z czasem nagrania; jedno cofnięcie
  usuwa go w całości. Szkic całego nagrania i lista segmentów się nie
  zmieniają.
- Fala dźwiękowa pod suwakiem odtwarzacza: widać ciszę, pauzy i głośne
  fragmenty. Klik na fali przewija nagranie, przeciągnięcie ustawia pętlę
  A-B, **Ctrl** + kółko myszy powiększa. Na fali są też segmenty szkicu ASR
  (zielone - pewne, pomarańczowe - niepewne) i ręczne znaczniki czasu. Fala
  powstaje w tle bez blokowania okna (godzina nagrania - kilkanaście
  sekund) i jest zapamiętywana w pamięci podręcznej, więc przy kolejnym
  otwarciu pojawia się od razu. Falę można zwinąć; wybór jest pamiętany.
- Szybsze wstawianie długiego szkicu ASR: przy godzinnym nagraniu
  wyszukiwanie kolidujących propozycji zapisu fonetycznego nie spowalnia
  już okna na kilka sekund.
- Mówcy wypowiedzi: skrót **Alt+Shift+1…9** przypisuje bieżącemu akapitowi
  (albo wszystkim zaznaczonym) mówcę o tym numerze na liście, ponowne
  użycie albo **Alt+Shift+0** zdejmuje przypisanie; to samo jest w menu
  kontekstowym edytora (**Mówca**). Etykieta `B:` / `I:` jest widoczna obok
  akapitu, ale nie jest częścią tekstu, a jedno cofnięcie przywraca stan
  sprzed przypisania. Listę mówców (klucz, opis, rola: badacz, informator
  albo inny; domyślnie `B` i `I`) edytuje się w metryczce przyciskiem
  **Mówcy…**. Mówcy są zapisywani w pliku projektu; projektu zapisanego
  w nowej wersji nie otworzy starsza wersja programu.
- Eksport DOCX zapisuje każdy wiersz tekstu jako osobny akapit, a akapit
  z mówcą zaczyna się pogrubioną etykietą `B:`; legenda mówców trafia do
  metryczki (w eksporcie z anonimizacją bez opisów informatorów). Import
  DOCX zachowuje akapity i rozpoznaje mówców z takiego dokumentu.
- Gdy dokument ma mówców, licznik słów pokazuje też liczbę słów
  informatorów, pasek wyszukiwania ma pole **Tylko informator**, a nowa
  wskazówka walidatora (VAL-12) wskazuje akapity bez mówcy.
- Nowe formaty eksportu: w menu przycisku **Eksportuj DOCX** pozycja
  **Eksportuj jako…** zapisuje transkrypcję jako ODT, PDF, zwykły tekst
  (TXT), plik ELAN (`.eaf`), Praat TextGrid oraz napisy SRT i WebVTT.
  W formatach tekstowych indeks górny można zapisać znakami Unicode
  (`ᵐ ⁿ ᵘ`, domyślnie) albo oznaczeniem `^m`. ELAN, Praat i napisy
  korzystają z powiązania tekstu z nagraniem (szkic ASR, znaczniki czasu):
  każdy mówca ma osobną warstwę, a fragmenty bez czasu dostają czas
  wyznaczony z sąsiednich kotwic albo są pomijane - raport po eksporcie
  wymienia takie fragmenty. Znaczniki `[mm:ss]` wierszy szkicu ASR nie
  trafiają do adnotacji. Plik ELAN wskazuje nagranie. Wybrany format
  i opcje są pamiętane; DOCX pozostaje głównym formatem.
- Szablon eksportu DOCX: w **Ustawieniach…** nowa zakładka **Eksport**
  pozwala wskazać plik `.docx` instytucji (czcionki, marginesy, nagłówek,
  stopka, logo). Placeholdery `{{sygnatura}}`, `{{badacz}}`,
  `{{miejscowosc}}` itd. w tekście, tabelach, nagłówku i stopce są
  wypełniane metryczką (w eksporcie z anonimizacją pola osobowe są puste),
  `{{transkrypcja}}` wskazuje miejsce tekstu, a `{{metryczka}}` - tabelę
  metryczki. Szablon jest sprawdzany przy wyborze (nieznane placeholdery,
  uszkodzony plik); gdy nie da się go otworzyć, eksport powstaje na
  szablonie wbudowanym z ostrzeżeniem. W tej samej zakładce są domyślne
  opcje indeksu górnego i fragmentów bez czasu.
- Czcionka Charis SIL (licencja SIL Open Font License) jest dołączona do
  programu i jest domyślną czcionką tekstu w edytorze i eksporcie: dobrze
  wyświetla znaki fonetyczne i indeks górny `ᵐ ⁿ ᵘ`. PDF zawiera czcionkę,
  a w DOCX i ODT zapisana jest jej nazwa (na komputerze bez Charis SIL
  edytor dokumentów podstawi inną). Inną czcionkę można wybrać jak dotąd
  w **Ustawieniach…** (zakładka **Wygląd**).
- Podział szkicu ASR na mówców: po transkrypcji program rozpoznaje, kto
  mówi, i każda wypowiedź staje się osobnym akapitem ze znacznikiem czasu
  `[mm:ss]` i mówcą - w edytorze i w eksporcie DOCX (pogrubiona etykieta
  `B:` / `I:`). Ten podział zastępuje dzielenie szkicu na wersy co 30 sekund.
  Mówcy są przypisywani w kolejności pojawiania się w nagraniu: pierwszy
  głos to pierwszy mówca z listy (domyślnie `B`), drugi - `I`, a kolejne
  głosy dostają nowych informatorów `I2`, `I3`… Przypisanie można poprawić
  jak dotąd (**Alt+Shift+1…9**, **Mówcy…**). Opcja jest w **Ustawieniach…**
  (zakładka **ASR**, domyślnie włączona) i wymaga jednorazowego pobrania
  modelu podziału na mówców (ok. 28 MB, za zgodą użytkownika) - bez niego
  pole jest zablokowane, a szkic dzieli się jak dotąd. Model działa w pełni
  lokalnie. Rozpoznanie fragmentu A-B nie dzieli tekstu na mówców.
  Podział wychwytuje także szybkie wymiany pytań i jednowyrazowych
  odpowiedzi w wywiadzie („Zajęcie?” - „Rolnik.”), a zmianę mówcy stawia
  na końcu zdania. Pod opcją można podać **Liczbę mówców** w nagraniu
  (domyślnie 2 - badacz i informator, do wyboru 2-8 albo
  **Automatycznie**). Podana liczba daje pewniejszy podział niż tryb
  automatyczny, który sam ocenia liczbę głosów.
- Aktualizacje są sprawdzane przy każdym uruchomieniu, na ekranie
  startowym: najpierw „Sprawdzanie dostępnych aktualizacji…”, a gdy jest
  nowa wersja - postęp jej pobierania. **Pomiń** otwiera program od razu,
  a pobieranie kończy się w tle. Gotowa wersja jak dotąd czeka w pasku stanu
  z przyciskiem **Uruchom ponownie i zaktualizuj**. Limit zapytań do serwera
  wydań wzrósł z 2 do 5 na dobę. Przycisk **Sprawdź aktualizacje** i odnośnik
  „pobierz” w pasku stanu zostały usunięte.

## 0.5.0 - 2026-10-18

- Szkic ASR jest dzielony na wersy obejmujące najwyżej 30 sekund nagrania,
  a każdy wers zaczyna się znacznikiem czasu, np. `[01:30]` (od godziny
  nagrania `[1:02:03]`). Podział i znaczniki trafiają też do eksportu DOCX
  zamiast jednego bloku tekstu. W starszych projektach wystarczy użyć
  **Wstaw szkic ponownie**.

## 0.4.0 - 2026-10-11

- Wybór modelu ASR: w panelu **Szkic ASR** można wybrać **small**
  (ok. 0,5 GB, szybki, dla słabszych komputerów), **medium** (domyślny)
  albo **large-v3** (ok. 3,1 GB, najdokładniejszy, wymaga ok. 6 GB RAM).
  Każdy model pobiera się osobno, za zgodą; wybór jest pamiętany. Gdy model
  potrzebuje więcej pamięci, niż ma komputer, program ostrzega przed
  transkrypcją.
- Pobrany model można usunąć przyciskiem **Usuń model…** - panel pokazuje,
  ile miejsca odzyskano; pozostałe modele działają dalej.
- Karta graficzna NVIDIA: jeśli zainstalowano biblioteki CUDA 12 i cuDNN 9,
  szkic powstaje na GPU, wielokrotnie szybciej. Bez nich program sam
  przechodzi na procesor i informuje o tym pod przyciskiem transkrypcji.
  W **Ustawieniach…** (nowa zakładka **ASR**) można wymusić pracę tylko na
  procesorze i wskazać inny katalog modeli (np. dysk zewnętrzny).
- Kontekst nagrania i słownik: przed transkrypcją można podać krótki opis
  nagrania (do 200 znaków, wypełniany z miejscowości i gminy w metryczce)
  oraz słownik projektu - nazwy miejscowości, nazwiska, wyrazy gwarowe.
  Pomagają modelowi poprawnie zapisać nazwy własne. Słownik wspólny dla
  wszystkich nagrań ustawia się w **Ustawieniach…** (zakładka **ASR**).
- Plik projektu zapisuje kontekst nagrania, słownik projektu i model użyty
  do szkicu. Projekty z wersji 0.3.0 otwierają się bez zmian; projektu
  zapisanego w nowej wersji nie otworzy już wersja 0.3.0.
- W wąskim oknie schowane przyciski notacji trafiają do menu **Więcej
  poleceń** (☰) tuż za widocznymi znacznikami, przed **Szkic ASR**, a nie
  na koniec paska. Schowane narzędzia i polecenia projektu pozostają
  w menu ☰ na końcu paska.
- Historia zmian w programie: przycisk **Co nowego** w lewym dolnym rogu
  okna (obok numeru wersji) otwiera okno z opisem zmian w kolejnych
  wersjach.
- Transkrypcja fragmentami: w **Ustawieniach…** (zakładka **ASR**) można
  włączyć rozpoznawanie długiego nagrania kilkuminutowymi fragmentami
  ciętymi w ciszy. Zużycie pamięci RAM nie rośnie wtedy z długością
  nagrania - pomaga, gdy szkic z nagrania ponad godzinnego kończy się
  błędem `mkl_malloc: failed to allocate memory`. Domyślnie wyłączone.
- Gdy transkrypcji zabraknie pamięci, program mówi o tym wprost i radzi
  włączyć transkrypcję fragmentami albo zamknąć inne programy, zamiast
  proponować ponowne pobranie modelu.

## 0.3.0 - 2026-10-10

- Interfejs po angielsku: w **Ustawieniach…** (zakładka **Wygląd**) można
  wybrać język **Polski**, **English** albo **Zgodny z systemem**
  (domyślnie - polski w polskim systemie, w pozostałych angielski). Zmiana
  działa po ponownym uruchomieniu programu.
- Eksport DOCX używa języka interfejsu (etykiety metryczki, akapit
  „Autor/Data”, tytuł domyślny); import DOCX rozpoznaje dokumenty
  wyeksportowane po polsku i po angielsku.
- Instrukcja użytkownika po angielsku (`docs/user_guide_en.pdf`).
- Motyw jasny i ciemny: w **Ustawieniach…** (zakładka **Wygląd**) można
  wybrać motyw **Jasny**, **Ciemny** albo **Zgodny z systemem** (domyślnie).
  Zmiana działa od razu, bez ponownego uruchamiania.
- Okno **Ustawienia…** jest podzielone na zakładki według tego, czego
  dotyczą ustawienia: **Wygląd**, **Odtwarzacz**, **Notacja**, **Projekt**
  i **Metryczka**.
- W wąskim oknie pasek narzędzi nie ucina już przycisków: te, które się nie
  mieszczą, trafiają do menu **Więcej poleceń** (☰) na końcu paska - najpierw
  rzadziej używane, a **Eksportuj DOCX** zostaje zawsze widoczny. Skróty
  klawiszowe działają także dla schowanych przycisków.
- Długa nazwa pliku nagrania nie poszerza już okna (pełna ścieżka jest
  w podpowiedzi).
- Emoji i inne znaki spoza podstawowego zakresu Unicode (np. znaki
  matematyczne `𝑎`) nie przesuwają już indeksu górnego: DOCX i projekt
  mają indeks górny dokładnie na tych znakach, które widać w edytorze.
  Poprawnie działają też za nimi nawigacja do ostrzeżeń i lista przeglądu
  szkicu ASR.
- Niełamliwa spacja (wklejona albo przeniesiona z DOCX) nie jest już
  zamieniana na zwykłą spację w projekcie i eksporcie DOCX.
- Zapis projektu nie odbiera już uprawnień do pliku: nowy projekt dostaje
  zwykłe prawa (np. czytelny dla zespołu na wspólnym udziale), a ponowny
  zapis zachowuje prawa nadane ręcznie.
- Gdy w oknie zapisu projektu albo eksportu DOCX wpiszesz nazwę bez
  rozszerzenia, a plik z rozszerzeniem `.transkr`/`.docx` już istnieje,
  program pyta, czy go zastąpić, zamiast nadpisywać go bez ostrzeżenia.
- Kopie autozapisu są czytelne tylko dla właściciela konta, a kopia
  porzucona po awarii i nieodzyskana przez 30 dni jest usuwana przy
  starcie.
- Pisanie w długich transkrypcjach jest płynniejsze: licznik słów
  odświeża się po krótkiej przerwie w pisaniu, a zmiana, która nic nie
  zmienia w tekście, nie oznacza pracy jako niezapisanej.
- Eksport DOCX długiej transkrypcji z wieloma znakami w indeksie górnym
  trwa ułamek sekundy zamiast kilkunastu sekund; import dużych plików
  DOCX też jest szybszy.
- Eksport anonimizowany nie oznacza już pracy jako wyeksportowanej:
  ostrzeżenie o niewyeksportowanych zmianach zostaje do pełnego eksportu.
- Zmiana nagrania nie pyta już mylnie „Zapisz / Odrzuć / Anuluj”: tekst
  i metryczka zawsze zostają, a program pyta tylko wtedy, gdy zastępuje
  wczytane nagranie albo usuwa wynik ASR poprzedniego nagrania.
- Po zmianie nagrania „Wstaw szkic ponownie” i lista segmentów nie
  pokazują już szkicu ASR poprzedniego nagrania, a projekt nie zapisuje
  wyniku ASR niepasującego do nagrania.
- Import dużego nagrania i otwarcie projektu nie zamrażają okna: suma
  kontrolna nagrania jest liczona w tle.
- Zamknięcie programu w trakcie pobierania modelu ASR nie kończy się już
  awarią: program pyta, czy przerwać pobieranie, i usuwa częściowo
  pobrane pliki.
- Model ASR jest pobierany z ustalonej wersji repozytorium i każdy plik
  jest sprawdzany sumą kontrolną - model o innej zawartości nie zostanie
  zainstalowany. Pobierane są tylko pliki potrzebne do działania modelu.
- Kolejna transkrypcja ASR w tej samej sesji startuje od razu: model zostaje
  w pamięci (zwalnianej po 10 minutach bezczynności).
- **Anuluj** w trakcie transkrypcji ASR działa natychmiast, także zanim
  pojawi się pierwszy segment (np. przy wczytywaniu modelu albo analizie
  długiego nagrania).
- Animacja w trakcie transkrypcji mniej obciąża procesor.
- Wyszukiwanie wyrażeniem regularnym nie zawiesza już programu: zbyt
  kosztowny wzorzec (np. `(a|aa)+$`) jest przerywany po ułamku sekundy
  z komunikatem pod paskiem wyszukiwania.
- Pisanie przy wielu trafieniach wyszukiwania (np. pojedyncza litera
  w długim tekście) nie zwalnia: podświetlane są tylko trafienia widoczne
  na ekranie, a licznik pokazuje wszystkie.
- **F3** / **Shift+F3** za emoji i innymi znakami spoza podstawowego
  zakresu Unicode przechodzą do właściwego trafienia.
- Automatyczne aktualizacje instalują tylko wydania podpisane kluczem
  autorów: wersja bez podpisu albo z niepasującym podpisem zostaje
  odrzucona z komunikatem, nawet jeśli plik i jego suma kontrolna
  w wydaniu zostały podmienione razem.
- Tuż przed instalacją aktualizacji pobrany plik jest sprawdzany ponownie;
  plik zmieniony od pobrania nie zostanie uruchomiony, a aktualizacja
  pobierze się od nowa przy kolejnym starcie.
- Link „pobierz” w pasku stanu prowadzi wyłącznie do strony wydań na GitHub.

## 0.2.3 - 2026-10-09

- Okno **Ustawienia…** (`Ctrl+,`): skok i auto-cofanie odtwarzacza,
  cofnięcie przed segmentem ASR, czcionka edytora i styl wielokropka.
- Sterowanie odtwarzaczem z klawiatury przy fokusie w edytorze:
  odtwórz/pauza `Ctrl+Spacja` lub `F4`, skok `Alt+←/→`, tempo
  `Ctrl+Shift+,`/`.`; pętla A-B `Ctrl+Shift+A/B/L` i auto-cofanie
  przy wznowieniu po pauzie.
- Kliknięcie segmentu szkicu ASR odtwarza nagranie od jego początku.
- Wyszukiwanie i zamiana (`Ctrl+F`, `Ctrl+H`, `F3`/`Shift+F3`) z opcjami
  wielkości liter, całych słów i wyrażeń regularnych; w zamienniku `^n`
  nadaje literze indeks górny (np. `be^ndzie`), a „Zamień wszystkie” to
  jedno cofnięcie.
- Domyślny zapis pauzy i urwanego słowa to teraz `…` (jeden znak);
  `...` można wybrać w ustawieniach. Walidator rozumie oba zapisy.
  **Dokumenty pisane w starszych wersjach** (z `...`) zostaną oznaczone
  wskazówką VAL-05 - przycisk „Ujednolić wielokropki” nad listą
  ostrzeżeń zamienia je wszystkie jednym krokiem cofania.
