# Power Outages

Power Outages obserwuje zasilanie Twojego domu w Home Assistant. Zapisuje historię awarii, pokazuje dostępność zasilania w czasie, szacuje jak długo magazyn energii może jeszcze podtrzymać dom i może wysyłać powiadomienia na telefon.

![Karta Power Outages w motywie Halcyon](docs/images/power-outages-halcyon.png)

*Karta Power Outages w motywie [Halcyon](https://github.com/M1ck0/halcyon) (Halcyon Modern Dark). Zrzut ekranu używa syntetycznych danych demonstracyjnych. Halcyon jest opcjonalny.*

**English:** [README.md](README.md)

## Najważniejsze funkcje

- Korzysta z czujników, które już masz w Home Assistant — nie wymaga nowego sprzętu ani dodatkowych czujników.
- Zapisuje historię awarii wraz z początkiem, końcem i czasem trwania.
- Pokazuje aktualne źródło zasilania i informację o trwającej awarii, z wyróżnieniem kafelków przy pracy z magazynu energii oraz podczas awarii.
- Pokazuje kafelek **Czas podtrzymania** z szacowanym czasem zasilania domu przy obecnym obciążeniu — na podstawie istniejącego sensora czasu podtrzymania albo obliczony z bieżącego obciążenia domu, poziomu naładowania magazynu i pojemności użytkowej, albo całkowicie ukryty po wyłączeniu funkcji.
- Pokazuje liczbę awarii, łączny i średni czas awarii oraz dostępność zasilania dzisiaj, w tym miesiącu i w tym roku.
- Dodaje gotową kartę **Power Outages** do dashboardu.
- Może wysyłać powiadomienia push o zaniku i powrocie zasilania, krótkiej przerwie w dostawie oraz o powrocie zasilania podczas restartu Home Assistant.
- Nie ingeruje w urządzenia: tylko odczytuje wybrane czujniki, a po włączeniu powiadomień korzysta z istniejącej usługi powiadomień.

## Instalacja

### Wymagania

- Home Assistant **2026.10.0** lub nowszy. Instalacja przez Home Assistant Marketplace wymaga Home Assistant **2026.12** lub nowszego.
- Czujnik binarny informujący, czy sieć energetyczna jest dostępna (`on` = zasilanie z sieci, `off` = awaria). Czujnik mocy lub energii w watach albo kWh nie nadaje się do tego celu.
- Opcjonalnie: czujnik binarny informujący, że dom pracuje z zasilania zapasowego lub baterii.
- Opcjonalnie: usługa powiadomień dla Twojego telefonu, na przykład `notify.mobile_app_moj_telefon`.
- Opcjonalnie do kafelka czasu podtrzymania: istniejący sensor czasu podtrzymania albo sensor obciążenia domu, sensor poziomu naładowania magazynu i pojemność użytkowa magazynu. Czas podtrzymania konfiguruje się osobno dla każdej karty w edytorze karty Lovelace; gdy istnieją jednoznaczne sensory obciążenia i SOC falownika Deye, są one proponowane jako wartości początkowe, a każdą propozycję można zmienić. Szczegóły: [Czas podtrzymania](#czas-podtrzymania).

### HACS lub Home Assistant Marketplace

1. Otwórz **HACS → Integracje**, znajdź **Power Outages** (albo dodaj `https://github.com/marcpst/ha-power-outages` jako niestandardowe repozytorium typu *Integration*).
2. Zainstaluj wersję **2.1.0**.
3. Uruchom ponownie Home Assistant, jeśli zostaniesz o to poproszony.

### Instalacja ręczna

Skopiuj folder `custom_components/power_outages` do folderu `custom_components` w Home Assistant i uruchom ponownie Home Assistant. Karta jest instalowana razem z integracją.

## Konfiguracja

1. W Home Assistant otwórz **Ustawienia → Urządzenia i usługi → Dodaj integrację**.
2. Wyszukaj **Power Outages**.
3. Wybierz czujnik binarny dostępności sieci energetycznej.
4. Opcjonalnie wybierz czujnik binarny zasilania zapasowego. Może to być ten sam rodzaj czujnika, którego używasz do sprawdzania, czy dom pracuje z baterii.
5. Opcjonalnie wpisz usługę powiadomień, na przykład `notify.mobile_app_moj_telefon`. Pozostaw pole puste, aby wyłączyć powiadomienia z integracji Power Outages.
6. Zakończ konfigurację. Historia i encje są gotowe od razu.

Options Flow integracji zarządza wyłącznie monitorowanymi encjami sieci i zasilania zapasowego oraz usługą powiadomień. **Czas podtrzymania nie jest tam konfigurowany**: każda karta Lovelace ma własne ustawienia czasu podtrzymania w edytorze karty (zobacz [Czas podtrzymania](#czas-podtrzymania)). Aby później zmienić encje integracji, otwórz **Ustawienia → Urządzenia i usługi → Power Outages → Konfiguruj**. Zapis zachowuje historię i nie wymaga usuwania ani ponownego dodawania integracji.

## Czas podtrzymania

Kafelek **Czas podtrzymania** (`Backup runtime` w wersji angielskiej) pokazuje, jak długo magazyn energii może podtrzymywać dom przy aktualnym obciążeniu. To szacunek przy obecnym poborze mocy, a nie gwarantowany czas pracy: zmiany obciążenia, zużycie baterii, temperatura, ustawienia rezerwy i zachowanie falownika mogą zmienić rzeczywisty czas.

Konfiguracja czasu podtrzymania należy do **konkretnej instancji karty** i jest edytowana w wizualnym edytorze Lovelace w sekcji **Czas podtrzymania** (`Backup runtime`), albo w YAML pod kluczem `runtime:`. Oba sposoby korzystają z tego samego modelu danych. Zmiana trybu, encji, pojemności lub parametrów obliczeń w jednej karcie nigdy nie zmienia innej karty. Obliczenie wykonuje integracja przez dedykowaną operację WebSocket `power_outages/runtime_calculate`: karta przekazuje wyłącznie ustawienia tej instancji, a backend odczytuje bieżące stany encji, waliduje wartości i zwraca ustrukturyzowany wynik. W JavaScript nie ma drugiego kalkulatora; nie powstaje też globalny sensor ani wpis konfiguracji dla każdej karty.

**Trzy tryby.** Wszystkie są dostępne w edytorze karty; przełączenie trybu ukrywa niepotrzebne pola, ale zachowuje pozostałe ustawienia:

1. **Istniejący sensor** (`mode: sensor`). Wskaż istniejącą encję podającą czas podtrzymania całego domu (jednostki `s`, `min`, `h` lub `d`, na przykład `sensor.power_outages_battery_runtime`). Pokazywane jest tylko pole sensora czasu podtrzymania. Wartość jest prezentowana bez przeliczania i bez etykiety szacunku. Niedostępne, nieprawidłowe lub nieaktualne dane dają brak wartości.
2. **Automatyczne obliczanie** (`mode: calculated`). Wszystkie pięć pól pojawia się razem na tym samym ekranie edytora — nie ma dodatkowego kroku zatwierdzania trybu:
   - **Sensor obciążenia domu** — chwilowa moc czynna w **W lub kW** (zalecane `device_class: power`). Wartość w `kW` jest przeliczana na `W` po stronie backendu. Liczniki energii w `kWh`/`Wh`, energia skumulowana i import z sieci nigdy nie są używane jako obciążenie domu.
   - **Sensor SOC baterii** — poziom naładowania w **%**, wartość `0–100`.
   - **Pojemność użytkowa magazynu (kWh)** — większa od `0` i maksymalnie `1000` kWh; pojemność użytkową podajesz samodzielnie.
   - **Minimalny SOC / rezerwa (%)** — `0–100 %`; nie może przekraczać bieżącego SOC. Gdy bieżący SOC jest niższy od rezerwy, czas nie jest wyświetlany.
   - **Sprawność przetwarzania (%)** — większa od `0` i maksymalnie `100 %`.

   Każde pole ma krótkie wyjaśnienie. Selektory encji korzystają z wyszukiwalnego selektora Home Assistant i pokazują dostępne encje; pola liczbowe mają zakresy, kroki, jednostki i walidację. Dla instalacji Deye/Solarman edytor proponuje łączny sensor **Load Power** (`sensor.deye_falownik_load_power`, W, `power`, `measurement`), główny sensor **Battery** SOC (`sensor.deye_falownik_battery`, %, `battery`, `measurement`) oraz początkowe wartości liczbowe **16 kWh**, **10 %** i **95 %**, ale tylko wtedy, gdy te preferowane encje istnieją. Propozycje są wartościami początkowymi, a nie zaszytymi ustawieniami ani fallbackami; każde pole można zmienić i wybrać inne encje. W innych instalacjach pola encji pozostają puste, żeby można było wybrać własne sensory.
3. **Wyłączone** (`mode: disabled`). Kafelek czasu podtrzymania i jego etykieta nie są renderowane, nie pojawia się komunikat „Brak danych”, a karta nie wykonuje żadnych wywołań backendu ani obliczeń związanych z tym mechanizmem. Wybranie **Wyłączone** ukrywa wszystkie pozostałe pola sekcji.

Te same trzy tryby są dostępne w YAML (jeden przykład ze wszystkimi polami obliczeń znajduje się w sekcji [Dodanie karty do dashboardu](#dodanie-karty-do-dashboardu)). Częściowe lub nieznane klucze runtime są odrzucane albo zgłaszane jako brak konfiguracji; żadna niepodana pojemność, rezerwa ani sprawność nie jest zgadywana.

**Obliczenia.** Jeden wspólny algorytm backendu w `custom_components/power_outages/runtime.py` to `energia dostępna [kWh] = pojemność użytkowa × (SOC − rezerwa) / 100 × sprawność / 100` oraz `czas [h] = energia dostępna / bieżące obciążenie [kW]`; wynik jest zwracany w sekundach i prezentowany w karcie jako `HH:MM:SS`. Przykład: 16 kWh, 80 % SOC, 10 % rezerwy, 95 % sprawności i 2 kW dają `16 × (80 − 10) / 100 × 0,95 = 10,64 kWh`; `10,64 / 2 = 5,32 h` = **05:19:12**. Szacunek używa tylko bieżących wartości i nie zakłada stałego obciążenia w przyszłości. Pojemność nigdy nie jest zgadywana: wartości Deye w Ah, napięcie nominalne ani szacunek kWh `Battery Capacity` (liczony tylko podczas ładowania/rozładowania) nie są wiarygodną pojemnością użytkową, a wiarygodna encja bezpośredniej energii dostępnej nie jest używana.

**Sensory Deye.** Do obciążenia domu używaj łącznego sensora chwilowej mocy **Load Power** (`sensor.deye_falownik_load_power`). **Nie** używaj `Today Energy Import` ani żadnego sensora energii w kWh jako obciążenia: energia skumulowana to nie moc. **Nie** zakładaj, że import z sieci równa się obciążeniu domu — `Grid Power` zawiera też ładowanie baterii — i nie używaj `Load UPS Power` (tylko wyjście backup) ani sensorów faz. Używaj głównego sensora SOC baterii (`sensor.deye_falownik_battery`), a nie sensorów pojedynczych modułów.

**Walidacja, aktualność i brak danych.** Backend waliduje każdy parametr i stan encji: obciążenie musi być nieujemną liczbą skończoną w `W`/`kW` (liczniki energii i nieobsługiwane jednostki są odrzucane); SOC musi mieścić się w `0–100 %`; pojemność musi być `> 0` i `≤ 1000 kWh`; minimalny SOC `0–100 %`; sprawność `> 0` i `≤ 100 %`. Wartości `unknown`, `unavailable`, `none`, nieliczbowe, ujemne, poza zakresem lub z błędną jednostką nigdy nie dają czasu. Raporty obciążenia i SOC starsze niż **5 minut** są nieaktualne; karta planuje odświeżenie w chwili wygaśnięcia ważności i czyści starą wartość. Stany kafelka: `HH:MM:SS` dla poprawnego wyniku, **— / Brak obciążenia** dla zerowego obciążenia (nigdy `Infinity` ani `NaN`), **— / Nie skonfigurowano** dla niekompletnej konfiguracji oraz **— / Brak danych** dla danych niedostępnych, nieprawidłowych, nieaktualnych lub błędu komunikacji. Karta nie pokazuje surowych wyjątków backendu. Dotychczasowy sensor `sensor.power_outages_battery_runtime` zostaje zachowany dla kompatybilności: działa z zapisanymi ustawieniami z wersji 2.0.1 i może być wybrany w trybie **Istniejący sensor**.

**Praca z sieci i z magazynu.** Gdy dom pracuje z sieci, obliczona wartość to hipotetyczny czas podtrzymania przy bieżącym obciążeniu i jest wyraźnie oznaczona **Szacunek**, a nie rzeczywistym pozostałym czasem pracy. Gdy dom pracuje z magazynu, kafelek pokazuje szacowany pozostały czas wynikający z energii dostępnej. Istniejący sensor czasu podtrzymania jest pokazywany bez etykiety szacunku.

## Dodanie karty do dashboardu

1. Otwórz dashboard i wybierz **Edytuj** (ikonę ołówka).
2. Wybierz **Dodaj kartę**, wyszukaj **Power Outages** i wybierz ją.
3. Dostosuj opcjonalne ustawienia w edytorze wizualnym: tytuł, język, liczbę wierszy historii, widoczność historii i kompaktowe odstępy.
4. W sekcji **Czas podtrzymania** (`Backup runtime`) wybierz tryb i wypełnij potrzebne pola. Przy automatycznym obliczaniu wszystkie pięć pól pojawia się na jednym ekranie; selektory encji są wyszukiwalne, pola liczbowe mają jednostki i walidację, a zmiany są zapisywane od razu bez dodatkowego zatwierdzania. Ponowne otwarcie edytora przywraca zapisane wartości.
5. Zapisz dashboard.

Karta jest konfigurowana dla każdej instancji osobno, więc możesz dodać kilka kart z różnymi ustawieniami czasu podtrzymania (np. inną pojemnością magazynu lub innymi sensorami). Zaawansowani użytkownicy mogą dodać kartę w YAML, korzystając z tego samego modelu danych co edytor wizualny:

```yaml
type: custom:power-outages-card
title: Awarie zasilania
language: auto        # auto | en | pl
show_history: true
history_limit: 5      # od 1 do 25 wierszy
compact: false
runtime:
  mode: calculated    # calculated | sensor | disabled
  load_entity: sensor.deye_falownik_load_power
  soc_entity: sensor.deye_falownik_battery
  capacity_kwh: 16
  min_soc: 10
  efficiency: 95
# Istniejący sensor: runtime: {mode: sensor, runtime_entity: sensor.power_outages_battery_runtime}
# Tryb wyłączony:    runtime: {mode: disabled}
```

Jeśli masz więcej niż jedną integrację Power Outages lub chcesz nadpisać inną encję, zobacz [docs/TECHNICAL.md](docs/TECHNICAL.md).

## Wygląd

Podstawowym wyglądem jest Halcyon: karta używa jego kolorów, powierzchni, cieni, zaokrągleń, odstępów i typografii, a zmiana motywu działa od razu — bez przeładowania strony i bez ponownej konfiguracji karty.

Karta jest jednym, czytelnym układem w stylu karty PowerWalker UPS:

- **Tytuł i pastylka stanu.** Edytowalny tytuł jest wyrównany do lewej, bez ikony i podtytułu. Bezpośrednio pod nim pastylka **Praca z sieci** ma zieloną kropkę, gdy dom zasilany jest z sieci energetycznej; podczas pracy z magazynu zmienia się w pastylkę pracy z magazynu energii. Marginesy nagłówka, odstęp tytuł–pastylka i odstęp od kolejnej sekcji wynikają ze wzorca nagłówka karty PowerWalker UPS oraz tokenów odstępów Halcyon z fallbackami Home Assistant.
- **Kafelki źródła zasilania i awarii.** Dwa kafelki w jednym rzędzie. Kafelek źródła jest wyróżniony, gdy dom korzysta z magazynu energii, a kafelek awarii — gdy trwa awaria; po zakończeniu wracają do standardowego wyglądu. Usunięto starą pastylkę „Zasilanie zapasowe” i sekcję „Dostępność sieci”, bo te informacje niosą już kafelki.
- **Czas podtrzymania.** Kafelek na całą szerokość, wzorowany na kafelku czasu podtrzymania karty PowerWalker UPS: duży zegar `HH:MM:SS` z małymi etykietami `h / min / s` pod cyframi. Jest wyróżniony, gdy wartość jest dostępna, przy braku danych pokazuje **—** i krótki komunikat, a po wyłączeniu funkcji nie jest renderowany.
- **Ostatnie awarie.** Jeden panel na jednolitym tle z ikoną historii (bez znaku zachęty terminala). Klikalny nagłówek rozwija i zwija sekcję: animowana strzałka wskazuje w dół przy rozwiniętej sekcji i w górę przy zwiniętej, stan początkowy jest rozwinięty, obsługiwane są Enter/Spacja i widoczny fokus klawiatury, atrybuty `aria-expanded`/`aria-controls`, a `prefers-reduced-motion` wyłącza animację. Zwinięcie ukrywa tylko zawartość i zachowuje wczytane dane. Każde zdarzenie zachowuje wiersz **Start** i **Stop** z datami wyrównanymi do lewej w tej samej kolumnie, czas trwania `HH:MM:SS` z etykietami `h / min / s` po prawej oraz pastylkę statusu.
- **Dostępność zasilania.** Trzy kafelki: dzisiaj, bieżący miesiąc i bieżący rok (nazwy zmieniają się dynamicznie), z podsumowaniem awarii i kolorową kropką statusu. Usunięto poziome paski postępu.
- **Statystyki awarii.** Trzy kafelki: ostatnia awaria (data i godzina w osobnych wierszach), średni czas (`HH:MM:SS` z etykietami jednostek) oraz łącznie awarie z łącznym czasem pod liczbą.

**Ikona integracji.** Power Outages 2.1.0 dostarcza nową autorską ikonę w stylu ikony aplikacji: świecąca pomarańczowo-złota błyskawica w niebieskiej tarczy w kształcie domu na głębokim granatowym tle zaokrąglonego kwadratu. Home Assistant 2026.3+ automatycznie wczytuje lokalne zasoby marki z `custom_components/power_outages/brand/` (`icon.png` 256×256 i `icon@2x.png` 512×512), więc ikona pojawia się na liście integracji i w Home Assistant po instalacji. Edytowalne źródło wektorowe to [`docs/branding/power-outages-icon.svg`](docs/branding/power-outages-icon.svg), wersja wysokiej rozdzielczości [`docs/branding/power-outages-icon-1024.png`](docs/branding/power-outages-icon-1024.png), a podgląd rozmiarów na jasnym i ciemnym tle [`docs/images/power-outages-icon-preview.png`](docs/images/power-outages-icon-preview.png). Ścieżka ikony Home Assistant Marketplace (`brands.home-assistant.io/marketplace/power_outages/icon.png`) jest zasilana z najnowszego wydania GitHub przez synchronizację Home Assistant; dla obsługiwanych wersji Home Assistant nie jest wymagany osobny PR do repozytorium `home-assistant/brands`. Szczegóły publikacji opisano w [docs/TECHNICAL.md](docs/TECHNICAL.md).

Halcyon jest opcjonalny. Bez niego karta korzysta ze standardowego motywu Home Assistant, w tym z jasnego i ciemnego wariantu. Każdy styl Halcyon ma odpowiednik w standardowym motywie Home Assistant, więc karta pozostaje czytelna z dowolnym motywem. Na wąskich kartach kafelki dostępności i statystyk układają się w jedną kolumnę, a daty w historii mieszczą się bez przewijania.

![Karta Power Outages w standardowym jasnym motywie Home Assistant](docs/images/power-outages-home-assistant.png)

*Ta sama karta w standardowym jasnym motywie Home Assistant, z syntetycznymi danymi demonstracyjnymi.*

## Powiadomienia

Powiadomienia są opcjonalne. Wpisz usługę powiadomień telefonu podczas dodawania lub edycji integracji.

- **Zanik zasilania:** natychmiastowe powiadomienie. W aplikacji Home Assistant Companion ma priorytet krytyczny.
- **Powrót zasilania:** wysyłane po potwierdzeniu powrotu zasilania, z godziną zaniku, godziną powrotu i czasem pracy na zasilaniu zapasowym.
- **Krótka przerwa:** wysyłane, gdy zasilanie wróci przed zapisaniem krótkiej awarii; taka przerwa nie tworzy wpisu w historii.
- **Powrót podczas restartu Home Assistant:** wysyłane, gdy awaria była nadal otwarta, a po starcie Home Assistant zasilanie jest już dostępne.

Powiadomienia są po polsku, gdy język skonfigurowany w Home Assistant to dokładnie `pl`. Każdy inny język — w tym angielski, niemiecki, francuski, hiszpański i wszystkie nieobsługiwane języki — używa angielskiego. Sposób wyboru języka opisano w [docs/TECHNICAL.md](docs/TECHNICAL.md).

## Najczęstsze pytania i rozwiązywanie problemów

**Nie widzę karty Power Outages na liście kart.**

Po instalacji integracji uruchom ponownie Home Assistant, odśwież przeglądarkę i spróbuj ponownie. Możesz też dodać kartę ręcznie w YAML, jak pokazano wyżej.

**Czujnik nie jest akceptowany podczas konfiguracji.**

Wybierz istniejący czujnik binarny, który przyjmuje wartości `on` lub `off` i informuje o dostępności sieci. Czujnik podający waty, wolty lub kWh nie może być użyty jako czujnik sieci. Do czasu podtrzymania wybierz istniejące sensory z jednostkami `W`/`kW` (obciążenie), `%` (poziom naładowania) lub `s`/`min`/`h`/`d` (czas podtrzymania).

**Karta pokazuje „Brak danych” lub „—”.**

Sprawdź, czy wybrane czujniki są dostępne w Home Assistant i podają wartości liczbowe. Dla kafelka czasu podtrzymania upewnij się też, że podano pojemność użytkową magazynu, jeśli korzystasz z szacowania. Jeśli historii nie da się odczytać, karta pokaże wyjaśnienie zamiast wymyślonych wartości.

**Kafelek czasu podtrzymania pokazuje „Brak danych” zamiast czasu.**

Backend nigdy nie wymyśla danych. Sensor obciążenia lub magazynu może być niedostępny albo nieznany, jednostka może być nieobsługiwana, może brakować pojemności, wartość może być poza zakresem, minimalny SOC może przekraczać bieżący SOC albo raport obciążenia/SOC może być starszy niż 5 minut (nieaktualny). Otwórz edytor karty, sekcję **Czas podtrzymania** (`Backup runtime`), i sprawdź wybrane encje oraz parametry tej karty. Jeśli kafelek w ogóle się nie pojawia, tryb czasu podtrzymania tej karty jest **Wyłączony** — wybierz **Istniejący sensor** albo **Automatyczne obliczanie** w edytorze karty. Jeśli kafelek pokazuje **Nie skonfigurowano**, uzupełnij wszystkie wymagane pola automatycznego obliczania (encję obciążenia, encję SOC i pojemność użytkową).

**Kafelek czasu podtrzymania pokazuje „Brak obciążenia”.**

Sensor obciążenia domu podaje zero watów, więc nie ma aktualnego poboru, przez który można podzielić energię. Kafelek pokazuje **—** zamiast nieskończonego czasu.

**Które sensory Deye wybrać do szacowania?**

Użyj `sensor.deye_falownik_load_power` dla obciążenia domu (łączna moc W wszystkich faz, `measurement`) oraz `sensor.deye_falownik_battery` dla SOC (%, `battery`, `measurement`). Nie używaj `today_energy_import` ani innych sensorów energii w kWh jako obciążenia, importu z sieci (obejmuje też ładowanie baterii), `load_ups_power` (tylko wyjście backup) ani sensorów pojedynczych modułów, np. `battery_1`. Pojemność użytkową w kWh wpisz samodzielnie. W edytorze karty tryb **Automatyczne obliczanie** proponuje te jednoznaczne sensory Deye oraz początkowe wartości 16 kWh / 10 % / 95 %, gdy encje istnieją; każde pole możesz zmienić i wybrać inne encje.

**Czy czas podtrzymania jest gwarantowany?**

Nie. To szacunek na podstawie aktualnego obciążenia i skonfigurowanych lub zmierzonych danych magazynu. Zmiany obciążenia, zużycie baterii, temperatura, ustawienia rezerwy i zachowanie falownika mogą zmienić rzeczywisty czas podtrzymania.

**Nie dostaję powiadomień.**

Sprawdź nazwę usługi powiadomień, czy telefon jest zarejestrowany w aplikacji Home Assistant Companion i czy aplikacja ma zgodę na powiadomienia. Upewnij się, że stara automatyzacja nie wysyła równocześnie tych samych alertów.

**Czy mogę zmienić motyw?**

Tak. Wybierz Halcyon albo dowolny standardowy motyw Home Assistant. Karta zmienia wygląd od razu, bez przeładowania i ponownej konfiguracji.

**Czy Power Outages steruje falownikiem, baterią lub UPS?**

Nie. Integracja tylko odczytuje istniejące czujniki, zapisuje historię i — jeśli ją skonfigurujesz — wysyła powiadomienia.

**Gdzie jest zapisana historia?**

Automatycznie w pamięci Home Assistant. Pozostaje zachowana po restarcie, przeładowaniu i aktualizacji integracji.

## Aktualizacja

Zaktualizuj Power Outages przez HACS lub Home Assistant Marketplace albo zastąp folder integracji przy instalacji ręcznej. Uruchom ponownie Home Assistant, jeśli zostaniesz o to poproszony. Historia, ustawienia i identyfikatory encji są zachowywane między aktualizacjami; ponowne dodawanie integracji nie jest potrzebne. Migracja 2.1.0 zachowuje dotychczasowe ustawienia czasu podtrzymania w wpisie konfiguracji, dzięki czemu istniejący sensor `sensor.power_outages_battery_runtime` oraz stare karty bez sekcji `runtime` nadal działają, a jednocześnie usuwa ustawienia czasu podtrzymania z **Konfiguruj** (Options Flow). Istniejące karty nie są modyfikowane automatycznie. Aby korzystać z nowego obliczania per karta, otwórz każdą kartę w edytorze wizualnym, wybierz tryb w sekcji **Czas podtrzymania** (`Backup runtime`) i zapisz; karty pozostawione bez zmian nadal wyświetlają dotychczasowy sensor integracji.

## Podziękowania

- **Motyw Halcyon** autorstwa [M1ck0](https://github.com/M1ck0/halcyon). Zrzut ekranu w motywie Halcyon pokazuje ten osobny projekt razem z kartą Power Outages. Halcyon nie jest dołączony do tej integracji, nie jest przez nią modyfikowany ani nie jest wymagany do jej działania. Szczegóły atrybucji znajdziesz w [CREDITS.md](CREDITS.md).

## Licencja

[MIT](LICENSE) © 2026 Marcin Pasiut
