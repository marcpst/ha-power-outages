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
- Opcjonalnie do kafelka czasu podtrzymania: istniejący sensor czasu podtrzymania albo sensor obciążenia domu, sensor poziomu naładowania magazynu i pojemność użytkowa magazynu. Jednoznaczna para sensorów obciążenia i SOC falownika Deye jest proponowana automatycznie w krokach szacowania; każdą propozycję można zmienić. Szczegóły: [Czas podtrzymania](#czas-podtrzymania).

### HACS lub Home Assistant Marketplace

1. Otwórz **HACS → Integracje**, znajdź **Power Outages** (albo dodaj `https://github.com/marcpst/ha-power-outages` jako niestandardowe repozytorium typu *Integration*).
2. Zainstaluj wersję **2.0.1**.
3. Uruchom ponownie Home Assistant, jeśli zostaniesz o to poproszony.

### Instalacja ręczna

Skopiuj folder `custom_components/power_outages` do folderu `custom_components` w Home Assistant i uruchom ponownie Home Assistant. Karta jest instalowana razem z integracją.

## Konfiguracja

1. W Home Assistant otwórz **Ustawienia → Urządzenia i usługi → Dodaj integrację**.
2. Wyszukaj **Power Outages**.
3. Wybierz czujnik binarny dostępności sieci energetycznej.
4. Opcjonalnie wybierz czujnik binarny zasilania zapasowego. Może to być ten sam rodzaj czujnika, którego używasz do sprawdzania, czy dom pracuje z baterii.
5. Opcjonalnie wpisz usługę powiadomień, na przykład `notify.mobile_app_moj_telefon`. Pozostaw pole puste, aby wyłączyć powiadomienia z integracji Power Outages.
6. Wybierz tryb czasu podtrzymania: **istniejący sensor**, **automatyczne szacowanie** lub **wyłączone**. Kolejne kroki pokazują tylko pola wymagane w wybranym trybie; opis w sekcji [Czas podtrzymania](#czas-podtrzymania).
7. Zakończ konfigurację. Historia i encje są gotowe od razu.

Aby później zmienić te ustawienia, otwórz **Ustawienia → Urządzenia i usługi → Power Outages → Konfiguruj**. Zapis nie usuwa historii i nie wymaga usuwania ani ponownego dodawania integracji. Options Flow prowadzi przez te same kroki trybu i sekcji: tryb pracy, obciążenie domu, magazyn energii i parametry obliczeń.

## Czas podtrzymania

Kafelek **Czas podtrzymania** (`Backup runtime` w wersji angielskiej) pokazuje, jak długo magazyn energii może podtrzymywać dom przy aktualnym obciążeniu. To szacunek przy obecnym poborze mocy, a nie gwarantowany czas pracy: zmiany obciążenia, zużycie baterii, temperatura, ustawienia rezerwy i zachowanie falownika mogą zmienić rzeczywisty czas.

W **Ustawienia → Urządzenia i usługi → Power Outages → Konfiguruj** (Options Flow) lub podczas dodawania integracji wybierz jeden z trzech trybów:

1. **Istniejący sensor czasu podtrzymania.** Wskaż sensor, który już podaje czas podtrzymania całego domu (jednostki `s`, `min`, `h` lub `d`). W tym trybie pokazywane jest tylko pole sensora czasu podtrzymania; pola obciążenia, SOC, pojemności i parametrów obliczeń są ukryte. Wartość jest prezentowana bez przeliczania, a kafelek nie ma etykiety szacunku. Wybieraj tylko sensor czasu podtrzymania całego domu, a nie pojedynczego UPS-a ani urządzenia.
2. **Automatyczne obliczanie.** Integracja oblicza czas podtrzymania z bieżącego obciążenia domu w **W lub kW**, poziomu naładowania magazynu w **%**, **pojemności użytkowej w kWh** podanej przez Ciebie oraz parametrów obliczeń:
   - **minimalny SOC / rezerwa (%)** — część baterii wyłączona z energii dostępnej (0–100 %, puste lub `0` oznacza brak rezerwy; nigdy nie jest odczytywana z ustawień falownika),
   - **sprawność przetwarzania energii (%)** — straty konwersji energii użytkowej (`> 0` i `≤ 100 %`; puste lub `100` oznacza brak strat).

   Konfiguracja jest podzielona na osobne kroki: tryb pracy, obciążenie domu, magazyn energii i parametry obliczeń; każde pole ma krótkie wyjaśnienie, a ukryte pola innych trybów nie są wymagane. Dla falownika Deye/Solarman integracja ostrożnie proponuje łączny sensor **Load Power** (`sensor.deye_falownik_load_power`, W, `power`, `measurement`) oraz główny sensor **Battery** SOC (`sensor.deye_falownik_battery`, %, `battery`, `measurement`), gdy każdy z nich można jednoznacznie zidentyfikować. Nigdy nie proponuje energii skumulowanej, importu z sieci, wyjścia UPS, mocy pojedynczych faz, sensorów tylko jednego modułu baterii ani niejednoznacznych sensorów z wielu falowników; każdą propozycję można zmienić.
3. **Wyłączone.** Kafelek nie jest w ogóle renderowany, nie pojawia się komunikat „Brak danych”, a integracja nie subskrybuje wejść czasu podtrzymania, nie planuje sprawdzeń aktualności i nie oblicza szacunków.

**Obliczenia.** `energia dostępna [kWh] = pojemność użytkowa × (SOC − rezerwa) / 100 × sprawność / 100`, następnie `czas [h] = energia dostępna / bieżące obciążenie [kW]`, prezentowany jako `HH:MM:SS`. Przykład: 16 kWh, 80 % SOC, 10 % rezerwy i 95 % sprawności dają `16 × 70 / 100 × 0,95 = 10,64 kWh`; przy 2 kW to `5,32 h` = **05:19:12**. Szacunek używa tylko bieżących wartości i nie zakłada stałego obciążenia w przyszłości. Pojemność nigdy nie jest zgadywana: wartości Deye w Ah, napięcie nominalne ani szacunek kWh `Battery Capacity` (liczony tylko podczas ładowania/rozładowania) nie są wiarygodną pojemnością użytkową, a wiarygodna encja bezpośredniej energii dostępnej nie jest używana.

**Sensory Deye.** Do obciążenia domu używaj łącznego sensora chwilowej mocy **Load Power** (`sensor.deye_falownik_load_power`). **Nie** używaj `Today Energy Import` ani żadnego sensora energii w kWh jako obciążenia: energia skumulowana to nie moc. **Nie** zakładaj, że import z sieci równa się obciążeniu domu — `Grid Power` zawiera też ładowanie baterii — i nie używaj `Load UPS Power` (tylko wyjście backup) ani sensorów faz. Używaj głównego sensora SOC baterii (`sensor.deye_falownik_battery`), a nie sensorów pojedynczych modułów. Przykład na danych syntetycznych: obciążenie 1,504 kW, SOC 80 % i 16 kWh pojemności użytkowej — szacunek zmienia się automatycznie wraz ze zmianą obciążenia lub SOC.

**Aktualność i brak danych.** Bieżące obciążenie i SOC muszą mieć raport z ostatnich **5 minut**; starsze dane są nieaktualne i dają brak wartości. Brakujące, nieznane, niedostępne, ujemne, poza zakresem, źle otagowane jednostkowo lub nieaktualne dane pokazują **—** i **Brak danych**. Zerowe obciążenie domu pokazuje **Brak obciążenia** zamiast nieskończonego czasu. Integracja nigdy nie wymyśla pojemności ani rezerwy. Tworzy jeden sensor `sensor.power_outages_battery_runtime` z atrybutami `mode`, `enabled`, `source`, `status`, `estimate` i danymi wejściowymi; nie duplikuje istniejącego sensora.

**Praca z sieci i z magazynu.** Gdy dom pracuje z sieci, obliczona wartość to hipotetyczny czas podtrzymania przy bieżącym obciążeniu i jest wyraźnie oznaczona **Szacunek**, a nie rzeczywistym pozostałym czasem pracy. Gdy dom pracuje z magazynu, kafelek pokazuje szacowany pozostały czas wynikający z energii dostępnej. Istniejący sensor czasu podtrzymania jest pokazywany bez etykiety szacunku. Po wyłączeniu funkcji kafelek i jego etykieta nie są renderowane.

## Dodanie karty do dashboardu

1. Otwórz dashboard i wybierz **Edytuj** (ikonę ołówka).
2. Wybierz **Dodaj kartę**, wyszukaj **Power Outages** i wybierz ją.
3. Dostosuj opcjonalne ustawienia w edytorze wizualnym: tytuł, język, liczbę wierszy historii, widoczność historii i kompaktowe odstępy.
4. Zapisz dashboard.

Zaawansowani użytkownicy mogą dodać kartę także w YAML:

```yaml
type: custom:power-outages-card
title: Awarie zasilania
language: auto        # auto | en | pl
show_history: true
history_limit: 5      # od 1 do 25 wierszy
compact: false
```

Jeśli masz więcej niż jedną integrację Power Outages, zobacz [docs/TECHNICAL.md](docs/TECHNICAL.md), aby ustawić własne encje.

## Wygląd

Podstawowym wyglądem jest Halcyon: karta używa jego kolorów, powierzchni, cieni, zaokrągleń, odstępów i typografii, a zmiana motywu działa od razu — bez przeładowania strony i bez ponownej konfiguracji karty.

Karta jest jednym, czytelnym układem w stylu karty PowerWalker UPS:

- **Tytuł i pastylka stanu.** Edytowalny tytuł jest wyrównany do lewej, bez ikony i podtytułu. Bezpośrednio pod nim pastylka **Praca z sieci** ma zieloną kropkę, gdy dom zasilany jest z sieci energetycznej; podczas pracy z magazynu zmienia się w pastylkę pracy z magazynu energii. Marginesy nagłówka, odstęp tytuł–pastylka i odstęp od kolejnej sekcji wynikają ze wzorca nagłówka karty PowerWalker UPS oraz tokenów odstępów Halcyon z fallbackami Home Assistant.
- **Kafelki źródła zasilania i awarii.** Dwa kafelki w jednym rzędzie. Kafelek źródła jest wyróżniony, gdy dom korzysta z magazynu energii, a kafelek awarii — gdy trwa awaria; po zakończeniu wracają do standardowego wyglądu. Usunięto starą pastylkę „Zasilanie zapasowe” i sekcję „Dostępność sieci”, bo te informacje niosą już kafelki.
- **Czas podtrzymania.** Kafelek na całą szerokość, wzorowany na kafelku czasu podtrzymania karty PowerWalker UPS: duży zegar `HH:MM:SS` z małymi etykietami `h / min / s` pod cyframi. Jest wyróżniony, gdy wartość jest dostępna, przy braku danych pokazuje **—** i krótki komunikat, a po wyłączeniu funkcji nie jest renderowany.
- **Ostatnie awarie.** Jeden panel na jednolitym tle z ikoną historii (bez znaku zachęty terminala). Klikalny nagłówek rozwija i zwija sekcję: animowana strzałka wskazuje w dół przy rozwiniętej sekcji i w górę przy zwiniętej, stan początkowy jest rozwinięty, obsługiwane są Enter/Spacja i widoczny fokus klawiatury, atrybuty `aria-expanded`/`aria-controls`, a `prefers-reduced-motion` wyłącza animację. Zwinięcie ukrywa tylko zawartość i zachowuje wczytane dane. Każde zdarzenie zachowuje wiersz **Start** i **Stop** z datami wyrównanymi do lewej w tej samej kolumnie, czas trwania `HH:MM:SS` z etykietami `h / min / s` po prawej oraz pastylkę statusu.
- **Dostępność zasilania.** Trzy kafelki: dzisiaj, bieżący miesiąc i bieżący rok (nazwy zmieniają się dynamicznie), z podsumowaniem awarii i kolorową kropką statusu. Usunięto poziome paski postępu.
- **Statystyki awarii.** Trzy kafelki: ostatnia awaria (data i godzina w osobnych wierszach), średni czas (`HH:MM:SS` z etykietami jednostek) oraz łącznie awarie z łącznym czasem pod liczbą.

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

Integracja nigdy nie wymyśla danych. Sensor obciążenia lub magazynu może być niedostępny albo nieznany, jednostka może być nieobsługiwana, może brakować pojemności, wartość może być poza zakresem albo raport obciążenia/SOC może być starszy niż 5 minut (nieaktualny). Otwórz **Konfiguruj** i sprawdź wybrane encje oraz wartości. Jeśli kafelek w ogóle się nie pojawia, tryb czasu podtrzymania jest **Wyłączony** — włącz istniejący sensor albo automatyczne obliczanie w **Konfiguruj**.

**Kafelek czasu podtrzymania pokazuje „Brak obciążenia”.**

Sensor obciążenia domu podaje zero watów, więc nie ma aktualnego poboru, przez który można podzielić energię. Kafelek pokazuje **—** zamiast nieskończonego czasu.

**Które sensory Deye wybrać do szacowania?**

Użyj `sensor.deye_falownik_load_power` dla obciążenia domu (łączna moc W wszystkich faz, `measurement`) oraz `sensor.deye_falownik_battery` dla SOC (%, `battery`, `measurement`). Nie używaj `today_energy_import` ani innych sensorów energii w kWh jako obciążenia, importu z sieci (obejmuje też ładowanie baterii), `load_ups_power` (tylko wyjście backup) ani sensorów pojedynczych modułów, np. `battery_1`. Pojemność użytkową w kWh wpisz samodzielnie. W **Konfiguruj → Automatyczne obliczanie** jednoznaczne sensory Deye obciążenia i SOC są proponowane automatycznie; każde pole możesz zmienić.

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

Zaktualizuj Power Outages przez HACS lub Home Assistant Marketplace albo zastąp folder integracji przy instalacji ręcznej. Uruchom ponownie Home Assistant, jeśli zostaniesz o to poproszony. Historia, ustawienia i identyfikatory encji są zachowywane między aktualizacjami. Istniejąca konfiguracja jest automatycznie migrowana do wersji 2.0.1: wpis z sensorem czasu podtrzymania nadal go używa, wpis z danymi szacowania nadal szacuje, a wpis bez konfiguracji czasu podtrzymania przechodzi w tryb **Wyłączony** (kafelek ukryty). Tryb możesz zmienić w dowolnym momencie w **Konfiguruj**, bez usuwania integracji.

## Podziękowania

- **Motyw Halcyon** autorstwa [M1ck0](https://github.com/M1ck0/halcyon). Zrzut ekranu w motywie Halcyon pokazuje ten osobny projekt razem z kartą Power Outages. Halcyon nie jest dołączony do tej integracji, nie jest przez nią modyfikowany ani nie jest wymagany do jej działania. Szczegóły atrybucji znajdziesz w [CREDITS.md](CREDITS.md).

## Licencja

[MIT](LICENSE) © 2026 Marcin Pasiut
