# Power Outages

Power Outages obserwuje zasilanie domu w Home Assistant. Zapisuje historię awarii, oblicza dostępność i statystyki zasilania, szacuje czas pracy domu z magazynu energii przy bieżącym obciążeniu oraz wysyła powiadomienia o awarii, powrocie zasilania i spadku poziomu baterii.

![Dialog historii średniej Power Outages 3.2.0 w motywie Halcyon](docs/images/power-outages-3.2.0-average-dialog.png)

*Karta Power Outages z motywem [Halcyon](https://github.com/M1ck0/halcyon) (Halcyon Modern Dark) i syntetycznymi danymi demonstracyjnymi. Halcyon jest opcjonalny.*

**English:** [README.md](README.md)

## Najważniejsze funkcje

- Korzysta z istniejących encji Home Assistant — bez nowego sprzętu, integracji producenta, profili urządzeń ani usług chmurowych.
- Wykrywa potwierdzoną utratę i powrót zasilania z jednego czujnika binarnego, traktując `unknown` i `unavailable` jako brak potwierdzenia awarii.
- Prowadzi archiwum awarii z początkiem, końcem, czasem trwania i statusem oraz oblicza uptime, downtime, liczbę awarii, łączny i średni czas dla dnia, miesiąca, roku i całego okresu.
- Pokazuje źródło zasilania, status awarii oraz kafelek **Czas podtrzymania** z zegarem `HH:MM:SS` i rozwijanymi parametrami w dwóch kolumnach: pojemność, SOC i obciążenie domu po lewej, dostępna energia i zakres SOC po prawej. Zegar odlicza lokalnie co sekundę bez przebudowy karty i bez ponownego pobierania danych runtime.
- Pokazuje historię ostatnich awarii jako jeden panel ze wspólnym nagłówkiem kafelka, zwijanym nagłówkiem i trwałym stanem rozwinięcia/zwinięcia dla każdej instancji karty; dostępność zasilania to kafelek z podziałem wykres/legenda 50:50, pierścieniami dzisiaj/miesiąc/rok od wewnętrznego do zewnętrznego w jednym kolorze akcentu z trzema intensywnościami, scalonymi zlokalizowanymi podpisami i wzajemnym wyróżnianiem hover/klawiatura; statystyki awarii to trzy równe niezależne kafelki w układzie 2 + 1 z wykresem średniej kroczącej.
- Obsługuje istniejący sensor runtime dla zgodności oraz prosty model ręczny/encje: pojemność magazynu (`Wh`/`kWh` z encji lub ręcznie), bieżący SOC z encji, bieżące obciążenie domu z encji (`W`/`kW`), minimalny SOC i maksymalny SOC (encja lub wartość ręczna).
- Wysyła konfigurowalne powiadomienia o awarii i powrocie zasilania oraz trwałe powiadomienia progowe SOC, wyłącznie podczas potwierdzonej pracy z magazynu.
- Rozszerza dotychczasowe 23 encje, usługi, format archiwum i mechanizm notify, nie zastępując ich.
- Nie steruje urządzeniami: tylko odczytuje wybrane encje i wywołuje skonfigurowaną usługę powiadomień.

## Instalacja

### Wymagania

- Home Assistant **2026.10.0** lub nowszy. Instalacja przez Home Assistant Marketplace wymaga wersji wymaganej przez ten sklep.
- Binarny sensor dostępności sieci (`on` = zasilanie obecne, `off` = awaria). Sensor mocy ani energii nie jest odpowiedni jako encja sieci.
- Opcjonalnie: binarny sensor pracy z baterii lub zasilania zapasowego.
- Opcjonalnie: usługa powiadomień, np. `notify.mobile_app_my_phone`.
- Opcjonalnie do czasu zasilania z magazynu: istniejący sensor runtime albo bieżące obciążenie domu w `W`/`kW`, bieżący SOC baterii w `%`, pojemność w `Wh`/`kWh` (encja lub wartość ręczna) oraz minimalny/maksymalny SOC (encja lub wartość ręczna). Parametry konfiguruje się w edytorze karty Lovelace; selektory encji są wyszukiwalne, a każdą proponowaną wartość można zmienić. Szczegóły: [Czas podtrzymania](#czas-podtrzymania).

### HACS lub Home Assistant Marketplace

1. Otwórz **HACS → Integracje**, wyszukaj **Power Outages** (lub dodaj `https://github.com/marcpst/ha-power-outages` jako repozytorium niestandardowe typu *Integration*).
2. Zainstaluj wersję **3.2.0**.
3. Uruchom ponownie Home Assistant, gdy zostaniesz o to poproszony.

### Instalacja ręczna

Skopiuj katalog `custom_components/power_outages` do `custom_components` w konfiguracji Home Assistant i uruchom ponownie Home Assistant. Karta jest instalowana razem z integracją.

## Konfiguracja

1. W Home Assistant otwórz **Ustawienia → Urządzenia i usługi → Dodaj integrację**.
2. Wyszukaj **Power Outages**.
3. Wybierz binarny sensor obecności zasilania z sieci. `ON` oznacza obecność zasilania, `OFF` brak zasilania.
4. Opcjonalnie wybierz binarny sensor zasilania zapasowego.
5. Opcjonalnie podaj istniejącą usługę powiadomień, np. `notify.mobile_app_my_phone`. Pozostaw puste, aby wyłączyć powiadomienia push.
6. Zakończ konfigurację. Encje integracji i historia są gotowe od razu.

Czas podtrzymania nie jest tam konfigurowany. Przepływ opcji integracji zarządza monitorowanymi encjami sieci/backupu oraz usługą powiadomień; konfiguracja czasu pracy z magazynu i reguł powiadomień znajduje się w edytorze karty. Zapis opcji zachowuje historię i nie wymaga ponownego dodawania integracji. Selektory encji są wyszukiwalne. Wybrana tutaj usługa notify jest używana zarówno przez powiadomienia legacy, jak i przez reguły skonfigurowane w karcie; edytor karty odwzorowuje ustawienia runtime i powiadomień w integracji, aby alerty SOC działały bez otwartej przeglądarki.

## Czas podtrzymania

Kafelek **Czas podtrzymania** (`Battery backup time` po angielsku) szacuje, jak długo magazyn energii może zasilać dom przy bieżącym obciążeniu. To estymacja, a nie gwarancja: obciążenie, temperatura, starzenie baterii i zachowanie falownika zmieniają rzeczywisty czas pracy. Model jest uniwersalny i niezależny od producenta: Power Outages nie rozpoznaje producentów ani modeli falowników/baterii, nie prowadzi bazy profili urządzeń i nie zgaduje pojemności ani rezerwy.

Parametry runtime są edytowane w wizualnym edytorze karty w sekcji **Czas podtrzymania** i zapisywane dla każdej karty w YAML pod `runtime:`. Integracja wykonuje walidację i obliczenia w operacji WebSocket `power_outages/runtime_calculate`; karta wysyła tylko sześć ustawień i prezentuje strukturalny wynik.

W edytorze dostępnych jest sześć parametrów:

- **Stan zasilania z sieci** (`grid_entity`): binarny sensor decydujący o zasilaniu z sieci. Steruje istniejącym wykrywaniem i potwierdzaniem awarii; `unknown`/`unavailable` nigdy nie rozpoczynają awarii.
- **Pojemność magazynu** (`capacity_source: manual` z `capacity_value` i `capacity_unit` `kWh`/`Wh` albo `capacity_source: entity` z `capacity_entity`): całkowita pojemność użytkowa większa od zera. Jednostka jest prezentowana obok pola, nie wpisywana w wartość. Pojemność nie jest wyliczana z napięcia, prądu, SOC, liczników energii ani liczby modułów.
- **Aktualny SOC baterii** (`soc_entity`, obowiązkowa dynamiczna encja Home Assistant w `%`, zakres 0–100): brak ręcznego trybu SOC.
- **Minimalny SOC** (`min_soc_source: manual` z `min_soc`, domyślnie 10 %, albo `min_soc_source: entity` z `min_soc_entity`): rezerwa, poniżej której nie zakładamy dalszego korzystania z energii.
- **Maksymalny SOC** (`max_soc_source: manual` z `max_soc`, domyślnie 100 %, albo `max_soc_source: entity` z `max_soc_entity`): limit ładowania. Pozostaw 100 %, jeśli nie ma limitu; ogranicza SOC od góry i nie jest odejmowany drugi raz.
- **Aktualne obciążenie domu** (`load_entity`, obowiązkowa dynamiczna encja Home Assistant w `W`/`kW`): chwilowa moc pobierana przez dom. Energia skumulowana w `kWh`, import dzienny, import z sieci (obejmujący też ładowanie baterii) ani pojedyncza faza nie są automatycznie podstawiane; wybierz świadomie encję łącznej mocy domu. Encja energii/`total_increasing` zostanie odrzucona nawet z błędnie opisaną jednostką.

W uproszczonym modelu nie ma parametru sprawności: brak ręcznej/domyślnej wartości 95 % i brak encji sprawności.

Wzór backendu: `effective_soc = min(current_soc, max_soc)`; `available_soc = max(0, effective_soc - min_soc)`; `available_energy_kwh = capacity_kwh * available_soc / 100`; `runtime_hours = available_energy_kwh / load_kw`.

Wynik jest prezentowany jako `HH:MM:SS`. Przykład: pojemność 16 kWh, SOC 80 %, minimalny SOC 10 %, maksymalny 100 % i obciążenie 2 kW dają 11,2 kWh dostępnej energii oraz **05:36:00**. Przy zasilaniu z sieci kafelek pozostaje na standardowej powierzchni karty i pokazuje hipotetyczny czas podtrzymania przy bieżącym obciążeniu bez dodatkowej etykiety; podczas potwierdzonej awarii przechodzi w dotychczasowy styl highlight Halcyon i pokazuje szacowany pozostały czas. Strefa zegara w stylu PowerWalker zachowuje dotychczasowy rozmiar czcionki i automatyczne marginesy góra/dół. Poniżej subtelna pozioma linia z tokenów motywu przechodzi przez wyśrodkowany przycisk ze strzałką, który rozwija lub zwija dodatkowe parametry: pojemność, SOC i bieżące obciążenie w lewej kolumnie oraz dostępną energię i zakres min–max SOC w prawej. Parametry pozostają w dwóch kolumnach od 390 px (stosują się w jedną kolumnę dopiero poniżej 340 px szerokości karty); stan zwinięcia jest lokalny dla instancji karty i nie jest zapisywany w konfiguracji.

Walidacja i stany: wartości ujemne, nienumeryczne, `unknown`/`unavailable`, błędne jednostki, liczniki energii jako obciążenie, SOC poza 0–100 %, pojemność ≤ 0, minimalny SOC ≥ maksymalny, SOC poniżej minimum oraz dane starsze niż 5 minut nigdy nie dają czasu. Kafelek pokazuje **— / Brak danych** dla brakujących, niedostępnych, nieaktualnych, błędnych lub niekompletnych danych, **— / Brak obciążenia** dla zerowego obciążenia (nigdy nieskończoności) i `HH:MM:SS` tylko dla poprawnej estymacji. Rozwijana siatka parametrów pokazuje pojemność, SOC, obciążenie, dostępną energię i zakres min–max SOC z jednostkami; jeśli dotychczasowy sensor runtime udostępnia zgodne atrybuty, trafiają one do tej samej siatki. Etykieta **Szacunek** została usunięta w 3.1.0.

Kafelek jest renderowany, gdy funkcja jest włączona i oczekuje na dane lub je ma. Karty ze starszą konfiguracją wyłączoną `runtime: {mode: disabled}` (lub `{disabled: true}`) nie renderują kafelka, nie pokazują placeholdera i nie wykonują obliczeń WebSocket. Karty bez sekcji `runtime` nadal korzystają z dotychczasowego sensora integracji `sensor.power_outages_battery_runtime`. Stary YAML `runtime: {mode: sensor, runtime_entity: ...}` pozostaje akceptowany dla istniejących dashboardów; dawne pola profili/obliczeń/sprawności nie mają odpowiednika i nie są przenoszone do nowego modelu.

## Dodanie karty do dashboardu

1. Otwórz dashboard i wybierz **Edytuj** (ikona ołówka).
2. Wybierz **Dodaj kartę**, wyszukaj **Power Outages** i wybierz ją.
3. W edytorze ustaw opcjonalny tytuł, język, liczbę wierszy historii, widoczność historii i kompaktowy układ.
4. W sekcji **Czas podtrzymania** wybierz mierzone encje i wartości magazynu. Kolejność formularza: **Karta Power Outages → Czas podtrzymania → Dane pomiarowe → Magazyn energii → Powiadomienia → Widoczność i kolejność**. Każde pole ma jedną widoczną etykietę i jeden krótki opis. Selektory encji są natywnymi, wyszukiwalnymi komponentami `ha-entity-picker`, gdy Home Assistant je udostępnia; w innym środowisku używany jest bezpieczny wybór listy.
5. Dostosuj reguły w sekcji **Powiadomienia** i zapisz dashboard. Zmiany od razu trafiają do konfiguracji karty, a ustawienia runtime i powiadomień są odwzorowywane w integracji przez administracyjne wywołanie WebSocket, dzięki czemu alerty działają autonomicznie.

Zaawansowani użytkownicy mogą dodać ten sam model w YAML:

```yaml
type: custom:power-outages-card
title: Power outages
language: auto        # auto | en | pl
show_history: true
history_limit: 5      # 1–25 rows
compact: false
grid_entity: binary_sensor.mains_power
layout:
  order: [power_source, outage_status, battery_runtime, history, availability, statistics]
  hidden: []             # np. [availability], aby ukryć sekcję
runtime:
  capacity_source: manual   # manual | entity
  capacity_value: 16        # total usable capacity, > 0
  capacity_unit: kWh        # kWh | Wh
  soc_entity: sensor.battery_soc
  min_soc_source: manual    # manual | entity
  min_soc: 10               # default 10 %
  max_soc_source: manual    # manual | entity
  max_soc: 100              # default 100 %
  load_entity: sensor.house_load_power
# Entity capacity example: capacity_source: entity + capacity_entity: sensor.battery_capacity_kwh
# Entity limits example: min_soc_source: entity + min_soc_entity: number.min_soc
# Legacy sensor compatibility: runtime: {mode: sensor, runtime_entity: sensor.power_outages_battery_runtime}
# Legacy hidden tile: runtime: {mode: disabled}
```

## Wygląd

Halcyon jest głównym systemem projektowym: karta i edytor korzystają z jednej warstwy tokenów — najpierw prawdziwe tokeny Halcyon, potem standardowe tokeny Home Assistant, na końcu bezpieczne fallbacki. Nie ma osobnej wersji UI tylko dla Halcyon ani wykrywania motywu w JavaScript. Halcyon jest opcjonalny; w standardowym jasnym i ciemnym motywie Home Assistant wszystkie komponenty pozostają czytelne i funkcjonalne.

Karta zachowuje nagłówek w stylu PowerWalker UPS: edytowalny tytuł wyrównany do lewej, pastylkę pracy z sieci z zieloną kropką bezpośrednio pod tytułem i odstępy Halcyon między nagłówkiem a kolejną sekcją. Wszystkie główne kafelki — para **Źródło zasilania** / **Awaria zasilania**, **Czas podtrzymania**, **Ostatnie awarie**, **Dostępność** oraz trzy kafelki statystyk — korzystają z jednego tokenu odstępów Halcyon `--po-gap`, więc sąsiednie odstępy są równe na każdej szerokości. Kafelki **Źródło zasilania** i **Awaria zasilania** zachowują geometrię kafelka PowerWalker: okrągły pojemnik ikony 40 px z etykietą po prawej, odstęp 8 px skalowany, padding 10/12 px i minimalną wysokość 84 px, z wartością wyrównaną do pojemnika ikony. Pełnoszerokościowy kafelek **Czas podtrzymania** zachowuje standardową powierzchnię przy zasilaniu z sieci, wyróżnienie tylko podczas potwierdzonej awarii, lokalny zegar `HH:MM:SS`, poziomą linię z wyśrodkowanym przyciskiem oraz dwukolumnową siatkę parametrów. **Ostatnie awarie** to jeden panel o jednolitym tle, którego nagłówek używa dokładnie wspólnego wzorca `.po-tile-head`, okrągłego `.po-icon-well` 40 px, ikony `mdi:history` 18 px i typografii `.po-tile-name` z tym samym wyciszonym kolorem, odstępem 10 px skalowanym i paddingiem 10/12 px co pozostałe kafelki. Cały nagłówek zwija i rozwija sekcję strzałką skierowaną w górę po rozwinięciu i płynnie obracaną w dół po zwinięciu, z `aria-expanded`, obsługą klawiatury, widocznym focusem i `prefers-reduced-motion`, bez ponownego pobierania historii i utraty wierszy. Stan jest przechowywany dla każdej karty w `localStorage` (`power-outages-card.ui.v1.<instance_id>.history`) i przetrwa odświeżenie oraz zmianę widoku; wyczyszczenie danych przeglądarki przywraca rozwinięcie. **Dostępność** zachowuje podział 50:50, wcięty separator `--po-line-soft`, promienie i kolejność pierścieni (dzisiaj wewnętrzny, miesiąc środkowy, rok zewnętrzny) oraz scalone podpisy, np. `Dzisiaj (0 awarii)`, `Styczeń (2 awarie)`, `2027 (6 awarii)`. Wnętrze używa symetrycznych odstępów Halcyon `var(--po-panel-pad-block) var(--po-panel-pad-inline)` bez dawnego zmniejszonego dolnego tokenu. Wszystkie trzy łuki korzystają z dokładnie tego samego `--po-ring-color` (`--halcyon-accent` → `--primary-color` → `--accent-color` → fallback lokalny), a tory z jednego wspólnego odcienia akcentu; nie ma drabinki intensywności per okres. Najechanie na pierścień lub wiersz legendy albo focus klawiatury na wierszu legendy wyróżnia pasujący pierścień przez `--po-ring-highlight` (jaśniejszy wariant tego samego akcentu), wycisza pozostałe pierścienie do 55% krycia i podświetla wartość/podpis legendy; dekoracyjny SVG pozostaje `aria-hidden`. **Statystyki awarii** to trzy równe, niezależne kafelki `.po-stat` z własnym tłem `--po-surface-tile`, promieniem, cieniem, wspólnym paddingiem i nagłówkiem (`mdi:calendar-clock`, `mdi:timer-outline`, `mdi:counter`). Jawna siatka dwukolumnowa układa **Ostatnio** i **Średnio** obok siebie; **Łącznie** jest jednym równym kafelkiem wyrównanym do lewej w drugim rzędzie z pustą drugą komórką i nigdy nie zajmuje obu kolumn. **Ostatnio** pokazuje wyraźną datę, rzeczywiste godziny rozpoczęcia i zakończenia w jednej linii z separatorem `·` (`HH:MM:SS · HH:MM:SS`, z zapisanego zdarzenia zakończenia) oraz czas trwania poniżej; aktywna awaria pokazuje `start · Trwa` bez fikcyjnej godziny zakończenia, a pusty archiwum zachowuje myślnik. **Średnio** to natywny `<button>` (wizualnie identyczny z pozostałymi kafelkami statystyk), który otwiera natywny `<dialog>` historii ze wykresem średniej kroczącej: kompaktowa bieżąca wartość `HH:MM:SS` nad SVG `100×40` z linią akcentu 2 px i polem 18% akcentu, przycinanym do powierzchni i zaokrąglonych narożników kafelka jak wykres temperatury PowerWalker UPS. Dialog pokazuje bieżącą średnią, liczbę uwzględnionych zakończonych awarii, szczegółowy wykres z siatką, znacznikami punktów oraz rzeczywistymi osiami wartości i czasu, a także chronologiczną listę punktów z wartością średniej i liczbą zdarzeń w oknie. Każdy punkt to zakończona awaria, a wartość to średnia z ostatnich maksymalnie pięciu zakończonych awarii w kolejności chronologicznej. Aktywna awaria oraz brakujące/błędne zdarzenia są pomijane; pusta historia lub pojedynczy punkt pokazują uczciwy stan ograniczonych danych bez fikcyjnych punktów, a średnia integracji pozostaje bez zmian. Dialog zamyka przycisk lub Escape, utrzymuje focus Tab wewnątrz i przywraca go do kafelka Średnio; historia nie jest pobierana ponownie. Wszystkie dotychczasowe wartości, okresy, wiersze, etykiety, powiadomienia, funkcje edytora i kontrakty pozostają nienaruszone.

Edytor wizualny korzysta ze spójnego systemu formularzy Halcyon/HA: fieldset z legendą w układzie block, która nie nachodzi na zawartość, pojedyncze etykiety nad natywnymi selektorami, jednostka obok pola, komunikaty błędów inline, przyciski główne/krytyczne oraz jedna kolumna na telefonie. Screeny przedstawiają syntetyczne dane w Halcyonie ciemnym/jasnym, standardowym HA ciemnym/jasnym, edytor desktop/mobile i konfigurację powiadomień.

**Widoczność i kolejność.** Sekcja edytora **Widoczność i kolejność** zawiera sześć konfigurowalnych elementów: źródło zasilania, awaria zasilania, czas podtrzymania, ostatnie awarie, dostępność zasilania i statystyki awarii. Każdy wiersz ma checkbox widoczności i selektor pozycji — bez drag-and-drop i bez wielopoziomowego układu. Ustawienie jest zapisywane dla każdej karty osobno w YAML jako `layout: {order: [...], hidden: [...]}` i jest niezależne między kartami. Zmiana pozycji przewidywalnie przesuwa pozostałe elementy bez duplikatów; ukryty element zachowuje zapamiętaną pozycję i po ponownym włączeniu wraca na nią, jeśli nie zajął jej inny element. Dotychczasowe konfiguracje bez `layout` zachowują poprzedni układ i widoczność, a stary zapis `show_history: false` jest mapowany na ukrycie elementu historii.

**Ikona integracji.** Oryginalna ikona jest dostarczana lokalnie dla Home Assistant 2026.3+ (`brand/icon.png` 256×256 oraz `brand/icon@2x.png` 512×512). Źródło wektorowe to [docs/branding/power-outages-icon.svg](docs/branding/power-outages-icon.svg), plik główny [docs/branding/power-outages-icon-1024.png](docs/branding/power-outages-icon-1024.png), a podgląd jasny/ciemny [docs/images/power-outages-icon-preview.png](docs/images/power-outages-icon-preview.png). Ścieżka Marketplace `brands.home-assistant.io/marketplace/power_outages/icon.png` jest zapełniana z wydań GitHub przez Home Assistant; dla obsługiwanych wersji nie jest potrzebny osobny PR do repozytorium brands.

![Karta Power Outages w standardowym ciemnym motywie Home Assistant](docs/images/power-outages-3.2.0-ha-default-dark.png)

*Ta sama karta w standardowym jasnym motywie Home Assistant z syntetycznymi danymi demonstracyjnymi.*

## Powiadomienia

Powiadomienia są opcjonalne. Wybierz usługę powiadomień w opcjach integracji; edytor karty konfiguruje reguły i odwzorowuje je w integracji. Dotychczasowy mechanizm notify i domyślne powiadomienia legacy pozostają zgodne. Jeśli niestandardowe ustawienia nie zostały jeszcze zapisane, stare alerty nadal działają.

- **Powiadomienie o awarii:** wysyłane raz po potwierdzonym przejściu sieci `ON → OFF`, z konfigurowalnym włączeniem, tytułem, treścią, ikoną i priorytetem.
- **Powiadomienie o powrocie zasilania:** wysyłane raz po potwierdzonym `OFF → ON`, jeśli wcześniej zarejestrowano awarię. Start integracji przy obecnym zasilaniu nie wysyła alertu powrotu.
- **Powiadomienia o progach SOC:** dowolna liczba progów 0–100 %, każdy ze stabilnym ID, opcjonalną nazwą, tytułem, treścią, ikoną, priorytetem i flagą włączenia. Lista jest sortowana malejąco; edytor blokuje duplikaty progów. Alert jest wysyłany przy przekroczeniu progu w dół podczas potwierdzonej awarii i rzeczywistej pracy z magazynu, również gdy jedna aktualizacja SOC przeskoczy kilka progów. Każdy próg wysyła się najwyżej raz w cyklu awarii; obsłużone progi i identyfikacja cyklu są zapisywane trwale i przetrwają restart Home Assistant. Nowa awaria rozpoczyna nowy cykl.

Dostępne zmienne to `{soc}`, `{threshold}`, `{duration}`, `{load}`, `{runtime}`, `{capacity}` i `{name}`. Nieznane placeholdery pozostają bez zmian i nigdy nie przerywają integracji. Opcjonalne metadane powiadomienia (ikona/priorytet) są wysyłane, gdy usługa je obsługuje; jeśli usługa odrzuci rozszerzony payload, Power Outages bezpiecznie ponawia samo tytuł i treść. Treść powiadomień nie trafia do logów.

## Najczęstsze pytania i rozwiązywanie problemów

**Nie widzę karty Power Outages na liście.** Uruchom ponownie Home Assistant po instalacji, odśwież przeglądarkę i spróbuj ponownie. Kartę można też dodać przez YAML powyżej.

**Sensor nie jest akceptowany jako encja sieci.** Wybierz istniejący binary_sensor ze stanami `on`/`off` opisującymi obecność zasilania z sieci. Sensor mocy, napięcia ani energii nie jest encją sieci.

**Kafelek pokazuje „Brak danych”.** Sprawdź, czy encje SOC i obciążenia istnieją i podają bieżące wartości liczbowe `%` oraz `W`/`kW`, pojemność jest większa od zera z poprawną jednostką `Wh`/`kWh` lub wartością ręczną, minimalny SOC jest mniejszy niż maksymalny, a dane obciążenia/SOC nie są starsze niż 5 minut. Panel źródeł parametrów w edytorze pokazuje rzeczywiste źródło, bieżącą wartość i jednostkę. Surowe statusy backendu nie są wyświetlane.

**Kafelek pokazuje „Brak obciążenia”.** Wybrany sensor obciążenia domu podaje zero mocy; nie ma obciążenia do podziału, więc nie jest wyświetlany nieskończony czas.

**Dlaczego nie wybierać „Import energii dzisiaj” jako obciążenia?** Import energii to skumulowana energia w `kWh`, a nie chwilowa moc w `W`/`kW`. Import z sieci może też ładować baterię i nie jest równy całkowitemu obciążeniu domu podczas pracy PV lub magazynu. Wybierz świadomie encję chwilowej mocy pobieranej przez dom. Power Outages nie podstawia automatycznie importu z sieci ani jednej fazy.

**Jak ukryć kafelek czasu podtrzymania?** Karty zmigrowane ze starszych wersji z `runtime: {mode: disabled}` pozostają ukryte i nie wykonują obliczeń. W edytorze odznacz **Czas podtrzymania** w sekcji **Widoczność i kolejność**, aby ukryć kafelek bez wyłączania obliczeń backendu; ukryta lub wyłączona funkcja nie renderuje placeholdera. Istniejące karty z sensorem runtime pozostają zgodne przez `runtime: {mode: sensor, runtime_entity: ...}`.

**Nie otrzymuję powiadomień.** Sprawdź usługę notify w opcjach integracji, rejestrację telefonu i zgodę na powiadomienia oraz czy reguła i próg są włączone. Alerty SOC są wysyłane tylko podczas potwierdzonej awarii z zasilaniem z magazynu; nie są wysyłane przy sieci, nieznanym/niedostępnym stanie sieci ani bez potwierdzonej pracy z baterii.

**Czy czas pracy z magazynu jest gwarantowany?** Nie. To estymacja na podstawie bieżącego obciążenia i bieżących/skonfigurowanych danych magazynu, a nie gwarancja BMS ani pomiar falownika.

**Czy mogę zmienić motyw?** Tak. Wybierz Halcyon lub dowolny motyw Home Assistant; karta aktualizuje się bez przeładowania i rekonfiguracji.

**Czy Power Outages steruje falownikiem, baterią lub BMS?** Nie. Tylko odczytuje istniejące encje Home Assistant, przechowuje historię i wysyła powiadomienia.

**Gdzie jest przechowywana historia?** W magazynie Home Assistant; przetrwa restarty, przeładowania, zmiany opcji i aktualizacje. Format archiwum, identyfikatory encji i unique_id pozostają bez zmian w wersjach 3.0.0–3.2.0. Preferencja rozwinięcia/zwinięcia **Ostatnich awarii** to ustawienie interfejsu przeglądarki dla konkretnej karty, przechowywane wyłącznie w `localStorage` (przestrzeń kluczy `power-outages-card.ui.v1.`); nie jest to historia, nie jest zapisywane w Home Assistant i wraca do stanu rozwiniętego po wyczyszczeniu danych przeglądarki lub gdy magazyn jest niedostępny.

## Aktualizacja

Zaktualizuj integrację przez HACS lub ręcznie, a następnie w razie potrzeby uruchom ponownie Home Assistant. Wersja **3.2.0** to frontendowa aktualizacja wizualno-funkcjonalna 3.1.5: **Dostępność** ma symetryczny padding wnętrza i wszystkie trzy pierścienie w dokładnie tym samym wspólnym akcencie `--po-ring-color`, z jaśniejszym wyróżnieniem hover/focus tego samego akcentu i wyciszonymi pozostałymi pierścieniami; kafelek **Średnio** jest natywnym przyciskiem otwierającym pełny dialog historii ze szczegółowym wykresem średniej kroczącej, rzeczywistymi czasami zdarzeń, wartościami punktów i liczbą próbek okna, pułapką focusu Tab, przywracaniem focusu i obsługą reduced-motion, a podgląd wykresu jest przycinany do zaokrąglonego kafelka jak wykres temperatury PowerWalker UPS. Backend, wykrywanie awarii, format archiwum, definicje uptime/downtime, obliczenia statystyk, formuły runtime/SOC (Czas podtrzymania), 23 encje, usługi, zdarzenia, powiadomienia, migracje i zgodność konfiguracji pozostają bez zmian; backend ani dane produkcyjne nie są modyfikowane. Wersja **3.1.5** była wyłącznie frontendowym dopracowaniem wizualnym 3.1.4: nagłówek **Ostatnich awarii** korzysta ze wspólnego wzorca nagłówka kafelka, strzałka wskazuje w górę po rozwinięciu i płynnie obraca się w dół po zwinięciu z zapisanym stanem; wszystkie główne odstępy kafelków używają jednego tokenu `--po-gap`; Dostępność ma optycznie wyrównany dolny padding i trzy pierścienie w jednym akcencie Halcyon z najsilniejszym wewnętrznym; **Ostatnio** używa `mdi:calendar-clock` i pokazuje rzeczywistą godzinę zakończenia (`HH:MM:SS · HH:MM:SS`) z czasem trwania poniżej oraz jawny stan aktywny; **Średnio** staje się wykresem średniej kroczącej w stylu Halcyon z zakończonej historii (okno do pięciu, minimum dwa punkty, wartości czasu `HH:MM:SS`, bez fikcyjnych danych); a **Łącznie** jest równym kafelkiem wyrównanym do lewej w drugim rzędzie z pustą drugą komórką. Backend, wykrywanie awarii, format archiwum, definicje uptime/downtime, obliczenia statystyk, formuły runtime/SOC (Czas podtrzymania), 23 encje, usługi, zdarzenia, powiadomienia, migracje i zgodność konfiguracji pozostają bez zmian; backend ani dane produkcyjne nie są modyfikowane. Wersja **3.1.4** ujednoliciła nagłówek Dostępności, scaliła podpisy i przebudowała statystyki na niezależne kafelki; **3.1.2** dodała trwały stan nagłówka historii, wspólne tło ikony historii, lokalny zegar runtime i koncentryczne pierścienie dostępności; **3.1.0** przebudowała kafelek runtime, ujednoliciła panele i dodała konfigurację **Widoczność i kolejność** per karta. Stare karty bez `runtime` nadal korzystają z sensora integracji, a stary YAML `sensor`/`disabled` pozostaje akceptowany. Szczegóły: [docs/MIGRATION.md](docs/MIGRATION.md) i [docs/TECHNICAL.md](docs/TECHNICAL.md).

## Podziękowania

- **Motyw Halcyon** autorstwa [M1ck0](https://github.com/M1ck0/halcyon). Screen Halcyon przedstawia ten osobny projekt razem z Power Outages. Halcyon nie jest dołączony do integracji, nie jest przez nią modyfikowany ani wymagany. Szczegóły w [CREDITS.md](CREDITS.md).

## Licencja

[MIT](LICENSE) © 2026 Marcin Pasiut
