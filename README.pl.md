# Power Outages

Niezależna integracja Home Assistant wraz z dedykowaną kartą Lovelace do monitorowania awarii
zasilania, rejestracji historii, obliczania statystyk dostępności oraz opcjonalnych powiadomień.
Projekt przenosi i modernizuje sprawdzone lokalne rozwiązanie archiwum awarii do kompletnej
integracji gotowej do publikacji w Home Assistant Marketplace, bez zależności od prywatnych
repozytoriów ani urządzeń.

**English:** [README.md](README.md) · **Przewodnik migracji:** [docs/MIGRATION.md](docs/MIGRATION.md)

## Funkcje

- Monitoruje **istniejące** sensory binarne Home Assistant — jeden sensor dostępności sieci i
  opcjonalny sensor zasilania zapasowego. Nie tworzy sensorów źródłowych i nie steruje
  falownikiem, magazynem energii, UPS-em ani przekaźnikami.
- Rejestruje zdarzenia z zachowaniem dotychczasowych zasad czasu i schematu JSON: 10 s
  potwierdzenia początku, opcjonalne 30 s potwierdzenia zasilania zapasowego, 10 s
  potwierdzenia powrotu, obsługa krótkich zaników i uzgodnienie po restarcie.
- Przechowuje historię w pamięci Home Assistant i zachowuje ją po restarcie, przeładowaniu
  oraz zmianie opcji.
- Udostępnia źródło zasilania, dostępność sieci, status zasilania zapasowego, bieżący czas
  trwania, ostatnią awarię, liczniki, czasy awarii, średni czas, uptime dzienny/miesięczny/roczny
  oraz sensor historii zgodny z dotychczasowymi atrybutami.
- Wysyła opcjonalne powiadomienia przez dowolną usługę `notify`; dla aplikacji Companion
  stosuje krytyczny poziom przerwania.
- Zawiera dedykowaną, tylko-odczytową kartę Lovelace (`custom:power-outages-card`) z czytelną
  hierarchią informacji, interfejsem polskim/angielskim i opcjonalnym stylem Halcyon.
- Importuje istniejące archiwum zdarzeń w sposób idempotentny z zachowaniem identyfikatorów
  i znaczników czasu oraz eksportuje dane do JSON/CSV.
- Brak zewnętrznych zależności Pythona i JavaScript.

## Wymagania

- Home Assistant **2026.10.0** lub nowszy (testowane z Home Assistant 2026.10.4 w harnessie
  deweloperskim; natywny Marketplace wymaga Home Assistant 2026.12 lub nowszego).
- Istniejący `binary_sensor` dostępności sieci (`on` = sieć obecna, `off` = awaria).
- Opcjonalnie istniejący `binary_sensor` zasilania zapasowego (`on` = praca z baterii lub
  zasilania zapasowego).
- Opcjonalnie usługa `notify`, np. `notify.mobile_app_example_phone`.

## Instalacja

### Home Assistant Marketplace / HACS (zalecane)

1. Repozytorium musi być opublikowane jako `marcpst/ha-power-outages` (GitHub Releases,
   `hacs.json`, `manifest.json` i `custom_components/power_outages` w katalogu głównym).
2. W Home Assistant otwórz **Ustawienia → Urządzenia i usługi → Dodaj integrację** i wybierz
   wpis **Power Outages** z Marketplace (lub dodaj
   `https://github.com/marcpst/ha-power-outages` jako własne repozytorium w HACS, kategoria
   *Integracja*).
3. Zainstaluj wersję **1.0.0**, uruchom ponownie Home Assistant, jeśli zostaniesz o to
   poproszony, a następnie wybierz **Dodaj integrację → Power Outages**.

### Instalacja ręczna

Skopiuj `custom_components/power_outages` do `/config/custom_components/power_outages` i
uruchom ponownie Home Assistant. Karta jest automatycznie serwowana pod adresem
`/power_outages/frontend/power-outages-card.js?v=1.0.0` i rejestrowana jako dodatkowy moduł
frontendu — ręczny zasób Lovelace nie jest potrzebny. Jeśli konfiguracja blokuje dodatkowe
moduły, dodaj zasób typu JavaScript z tym adresem ręcznie.

### Aktualizacja

Zainstaluj nową wersję przez Marketplace/HACS (lub podmień katalog integracji), uruchom ponownie
Home Assistant i w razie potrzeby przeładuj integrację. Archiwum w `.storage` i identyfikatory
encji pozostają zachowane.

## Konfiguracja

Konfiguracja odbywa się w interfejsie:

1. **Ustawienia → Urządzenia i usługi → Dodaj integrację → Power Outages**.
2. Wskaż encję sieci — istniejący `binary_sensor` ze stanem `on` przy dostępnej sieci i `off`
   podczas awarii.
3. Opcjonalnie wskaż encję zasilania zapasowego (`on` podczas pracy z baterii). Służy ona do
   potwierdzenia początku awarii i określenia źródła zasilania.
4. Opcjonalnie podaj usługę powiadomień, np. `notify.mobile_app_example_phone`. Puste pole
   wyłącza powiadomienia integracji (dotychczasowe automatyzacje mogą wysyłać własne).

Przycisk **Konfiguruj** pozwala zmienić encje lub usługę powiadomień. Zapis przeładowuje wpis
i zachowuje archiwum. Integracja odrzuca encje nieistniejące, niebinarne lub o nieobsługiwanym
stanie oraz tę samą encję jako potwierdzenie zasilania zapasowego. Jedna encja sieci może być
monitorowana tylko przez jeden wpis. Konfiguracja jest przyjmowana, gdy encja jest chwilowo
`unavailable`.

## Encje

Wszystkie encje mają `has_entity_name`, kanoniczne identyfikatory oraz `unique_id` w postaci
`<config_entry_id>_<key>`.

| Encja | Typ / jednostka | Opis |
|---|---|---|
| `binary_sensor.power_outages_ongoing` | binarny, `problem` | Włączony, gdy w archiwum jest otwarte zdarzenie awarii. |
| `binary_sensor.power_outages_grid_available` | binarny, `power` | Dostępność sieci odwzorowana z monitorowanego sensora (`unavailable`, gdy brak odczytu). |
| `binary_sensor.power_outages_backup_power` | binarny | Stan opcjonalnej encji zasilania zapasowego; `unavailable`, gdy nie skonfigurowano. |
| `sensor.power_outages_power_source` | enum: `grid`, `battery`, `unknown` | Bieżące źródło zasilania. Atrybuty zawierają stan sieci i zasilania zapasowego. |
| `sensor.power_outages_status` | enum: `none`, `ongoing` | Status awarii wraz z atrybutami początku i czasu trwania. |
| `sensor.power_outages_current_duration` | czas, `s` | Bieżący czas awarii aktualizowany co 5 s; atrybut `hms`. |
| `sensor.power_outages_last_start` | znacznik czasu | Początek ostatniej awarii. |
| `sensor.power_outages_last_end` | znacznik czasu | Koniec ostatniej zakończonej awarii. |
| `sensor.power_outages_last_duration` | czas, `s` | Czas ostatniej awarii (na żywo, gdy trwa). |
| `sensor.power_outages_count_today` | licznik | Awarie rozpoczęte dzisiaj. |
| `sensor.power_outages_count_month` | licznik | Awarie rozpoczęte w bieżącym miesiącu. |
| `sensor.power_outages_count_year` | licznik | Awarie rozpoczęte w bieżącym roku. |
| `sensor.power_outages_count_total` | licznik | Łączna liczba awarii w archiwum. |
| `sensor.power_outages_time_today` | czas, `s` | Czas awarii przycięty do dzisiaj (czas pracy na zasilaniu zapasowym). |
| `sensor.power_outages_time_month` | czas, `s` | Czas awarii w bieżącym miesiącu. |
| `sensor.power_outages_time_year` | czas, `s` | Czas awarii w bieżącym roku. |
| `sensor.power_outages_time_total` | czas, `s` | Łączny czas awarii. |
| `sensor.power_outages_average_duration` | czas, `s` | Średni czas zakończonych awarii; atrybut `sample_size`. |
| `sensor.power_outages_uptime_today` | `%` | Dostępność dzisiaj wraz z tekstem, czasem awarii, liczbą i ostrzeżeniami. |
| `sensor.power_outages_uptime_month` | `%` | Dostępność w bieżącym miesiącu. |
| `sensor.power_outages_uptime_year` | `%` | Dostępność w bieżącym roku. |
| `sensor.power_outages_history` | licznik | Łączna liczba zdarzeń z listą `events`/`last_events`, statystykami i obiektem `uptime`. |

Sensory czasu mają `device_class: duration` i wartość w sekundach; atrybut `hms` zachowuje
format `X godz. Y min Z sek.`. Sensory uptime i czasu okresowego stają się niedostępne, gdy
archiwum nie może być bezpiecznie ocenione — nigdy nie zwracają wymyślonej wartości.

## Karta dashboardu

Karta `custom:power-outages-card` jest dostarczana przez integrację, widoczna w wyborze kart
Lovelace i automatycznie odnajduje encje po kanonicznym identyfikatorze lub rejestrze encji
(`platform: power_outages`). Jest wyłącznie do odczytu: nie wykonuje połączeń sieciowych ani
wywołań usług.

```yaml
type: custom:power-outages-card
title: Awarie zasilania
language: auto        # auto | en | pl
show_history: true
history_limit: 5      # 1..25 wierszy
compact: false
```

Karta prezentuje:

- **Status zasilania:** źródło zasilania, status awarii z licznikiem, dostępność sieci i status
  zasilania zapasowego.
- **Statystyki awarii:** ostatnia awaria (początek i czas), średni czas oraz łączna liczba
  awarii i łączny czas.
- **Dostępność zasilania:** dzisiaj, ten miesiąc i ten rok — procent dostępności, pasek,
  liczba awarii i czas awarii; ostrzeżenia i błędy są widoczne przy braku danych.
- **Ostatnie awarie:** początek, koniec, czas i status, zwijane do opisanych wierszy na
  wąskich kartach.

Przy wielu wpisach integracji podaj jawne nadpisania w `entities` (role: `power_source`,
`status`, `ongoing`, `current_duration`, `last_start`, `last_end`, `last_duration`,
`count_today`, `count_month`, `count_year`, `count_total`, `time_today`, `time_month`,
`time_year`, `time_total`, `average_duration`, `uptime_today`, `uptime_month`, `uptime_year`,
`history`, `grid_available`, `backup_power`).

Edytor wizualny karty pozwala zmienić tytuł, język, limit wierszy historii, widoczność historii
i kompaktowe odstępy. Karta ma semantykę dostępności, respektuje `prefers-reduced-motion` i
korzysta z lokalnych zapytań kontenera CSS.

## Usługi

- `power_outages.start_outage` — ręcznie otwiera zdarzenie (`start`, `source`, `note`); nic nie
  robi, gdy zdarzenie już istnieje; nie wysyła powiadomień.
- `power_outages.end_outage` — zamyka najstarsze otwarte zdarzenie (`end`, `source`, `note`).
- `power_outages.import_events` — importuje rekordy z listy `events` lub pliku `path` w
  katalogu konfiguracji Home Assistant; pomija duplikaty identyfikatorów i czasu początku oraz
  raportuje rekordy nieprawidłowe. Ścieżka poza katalogiem konfiguracji i pliki powyżej 10 MiB
  są odrzucane.
- `power_outages.export_events` — zwraca archiwum jako JSON (tablica zgodna z legacy) lub CSV
  (dotychczasowe kolumny) bez zapisu na dysku.

Wszystkie usługi przyjmują opcjonalne `entry_id` (wymagane przy kilku wpisach).

```yaml
action: power_outages.import_events
data:
  path: pge_outages/events.json
```

Zdarzenia magistrali: `power_outages_power_lost`, `power_outages_power_restored` (z
`recorded: true|false`), `power_outages_outage_started`, `power_outages_outage_finished`,
`power_outages_events_imported`. Każdy ładunek zawiera `entry_id`.

## Jak działa wykrywanie

Integracja rozdziela **dostępność sieci** (encja sieci) od **pracy z zasilania zapasowego**
(opcjonalna encja backupu), tak jak rozwiązanie źródłowe:

1. **Alert zaniku:** przejście sieci `on → off` lub `unavailable → off` przy braku otwartej
   awarii natychmiast wysyła opcjonalne powiadomienie (krytyczny priorytet dla `mobile_app_*`).
2. **Potwierdzenie początku:** sieć musi pozostać `off` przez 10 s. Przy skonfigurowanym
   backupie integracja czeka do 30 s na stan `on`; w przeciwnym razie start jest przerywany.
   Początek to znacznik przejścia sieci w `off` (`last_changed`), źródło `live` lub
   `recovered` po przejściu z `unavailable`/`unknown`.
3. **Potwierdzenie powrotu:** sieć musi pozostać `on` przez 10 s. Koniec to moment włączenia
   sieci; `end_source` to `live` lub `recovered` po powrocie z `unavailable`/`unknown`.
4. **Krótki zanik:** powrót przed potwierdzeniem początku nie tworzy zdarzenia; po 10 s
   przywróconej sieci wysyłane jest powiadomienie o krótkim powrocie.
5. **Restart Home Assistant:** otwarte zdarzenie pozostaje otwarte, gdy sieć nadal jest `off`;
   gdy przy starcie sieć jest już `on`, zdarzenie jest zamykane bieżącym czasem ze źródłem
   `startup` i wysyłane jest powiadomienie startowe. Start z siecią `off` zapisuje początek
   `recovered` po potwierdzeniu.
6. **Bieżący czas:** podczas awarii sensory odświeżają się co 5 s; timer północy aktualizuje
   statystyki zależne od dnia.

Zdarzenia zapisywane są atomowo; start jest ignorowany, gdy istnieje już otwarte zdarzenie.

## Opcjonalny styl Halcyon

Karta odczytuje rzeczywiste zmienne CSS Halcyon, gdy motyw je dostarcza, i reaguje na zmianę
motywu automatycznie — bez wykrywania motywu w JavaScript i bez modyfikacji plików Halcyon.

Halcyon jest opcjonalny.

Halcyon is optional. Power Outages Card works without Halcyon and uses Home Assistant-compatible fallback styles.

Wykorzystywane tokeny (każdy z fallbackiem po przecinku): powierzchnie i tekst
(`--halcyon-surface`, `--halcyon-surface-2`, `--halcyon-text`, `--halcyon-strong`,
`--halcyon-text-2`, `--halcyon-muted`, `--halcyon-faint`), linie, kształt i głębia
(`--halcyon-line`, `--halcyon-line-width`, `--halcyon-tile-shadow`, `--halcyon-well-shadow`,
`--halcyon-blur`, `--halcyon-round`, `--halcyon-pill`), typografia (`--halcyon-font`,
`--halcyon-font-display`, `--halcyon-label-font`, `--halcyon-number-font`/`--halcyon-num-font`,
`--halcyon-number-weight`/`--halcyon-num-weight`, `--halcyon-weight-shift`,
`--halcyon-display-spacing`, `--halcyon-num-spacing`, `--halcyon-label-spacing`,
`--halcyon-label-case`), akcenty i interakcja (`--halcyon-accent`, `--halcyon-accent-text`,
`--halcyon-on`, `--halcyon-on-ink`, `--halcyon-on-shadow`, `--hx-g`), kolory semantyczne
(`--halcyon-blue`, `--halcyon-yellow`/`--halcyon-warn`, `--halcyon-red`, `--halcyon-green`,
`--halcyon-muted`) oraz gęstość i zoom (`--halcyon-pad`, `--halcyon-gap`, `--halcyon-zoom`).

Fallbacki prowadzą do zmiennych Home Assistant (`--ha-card-background`, `--primary-text-color`,
`--secondary-text-color`, `--ha-card-border-color`, `--divider-color`,
`--ha-card-border-radius`, `--ha-font-family-*`, `--ha-font-weight-*`, `--ha-font-size-*`,
`--primary-color`, `--state-active-color`, `--success-color`, `--warning-color`,
`--error-color`), a następnie do wartości lokalnych i `Canvas`/`CanvasText`. Dzięki temu karta
jest czytelna w jasnych i ciemnych motywach bez Halcyon. Karta jest lokalnym kontenerem zapytań
z breakpointami `@container po-card` 560 px i 420 px; `zoom` używa `var(--halcyon-zoom, 1)`.

## Powiadomienia i zdarzenia

Powiadomienia są opcjonalne. Integracja wywołuje `notify.<usługa>` z tytułem i treścią:

- zanik zasilania: `⚡ ZANIK ZASILANIA` / `⚡ POWER OUTAGE` — natychmiast; usługi Companion App
  otrzymują `data.push.interruption-level: critical`;
- powrót zasilania: `✅ POWRÓT ZASILANIA` / `✅ POWER RESTORED` — po 10 s od powrotu, z czasem
  początku, powrotu i pracy z magazynu;
- krótki powrót: `✅ POWRÓT ZASILANIA` / `✅ POWER RESTORED` — dla niearchiwizowanych zaników;
- powrót wykryty po restarcie: `✅ POWRÓT ZASILANIA` / `✅ POWER RESTORED` — gdy otwarte
  zdarzenie jest zamykane przy starcie z obecną siecią.

Treści są lokalizowane językiem Home Assistant (polski/angielski). Brak usługi lub błąd
powiadomienia jest logowany i nie przerywa wykrywania. Usługi ręczne i import nie wysyłają
powiadomień.

## Bezpieczeństwo i prywatność

- Integracja tylko odczytuje wybrane encje i przechowuje zdarzenia w lokalnym `.storage`.
  Nie wykonuje połączeń zewnętrznych ani nie zbiera telemetrii.
- Jest wyłącznie systemem monitorującym: nie steruje falownikiem, baterią, UPS ani przekaźnikami;
  jedyne wywołanie usługi to opcjonalny `notify`.
- Nie wymaga ani nie przechowuje poświadczeń. Diagnostyka zawiera konfigurację, archiwum i
  statystyki, bez sekretów.
- Repozytorium zawiera wyłącznie syntetyczne dane przykładowe. Mapowanie encji, procedurę
  przełączenia i wycofania opisuje [docs/MIGRATION.md](docs/MIGRATION.md).

## Rozwiązywanie problemów

- **Encja odrzucona w konfiguracji:** musi istnieć, być `binary_sensor` i mieć stan `on`,
  `off`, `unavailable` lub `unknown`. Wybierz sensor dostępności sieci, nie sensor mocy/energii.
- **Źródło zasilania Nieznane:** źródło pokazuje „Magazyn energii” tylko gdy backup jest `on`,
  „Sieć” gdy sieć jest `on`. Gdy sieć jest niedostępna, a backup wyłączony/nieznany, źródło
  pozostaje nieznane.
- **Brak powiadomienia:** puste pole usługi wyłącza powiadomienia integracji; sprawdź, czy
  `notify.<nazwa>` istnieje. Przy równoległych automatyzacjach wyłącz jedną ścieżkę.
- **Uptime Niedostępne:** archiwum jest nieczytelne lub zawiera wyłącznie błędne rekordy;
  atrybuty zawierają `error` i `warnings`, które karta wyświetla zamiast 100%. Sprawdź
  diagnostykę.
- **Karta niewidoczna:** zrestartuj Home Assistant po instalacji, aby zarejestrować
  `/power_outages/frontend/power-outages-card.js?v=1.0.0`; sprawdź konsolę przeglądarki i
  diagnostykę integracji.

## Rozwój i testy

```bash
python3.14 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
ruff check custom_components/power_outages tests scripts/validate_distribution.py
ruff format --check custom_components/power_outages tests scripts/validate_distribution.py
python scripts/validate_distribution.py
pytest -q
npm run check
```

Testy Pythona korzystają z `pytest-homeassistant-custom-component` (Home Assistant 2026.10.4):
testy jednostkowe, integracyjne w pamięci Home Assistant, parzystość z `tests/legacy_reference.py`,
restarty, duplikaty, migracja/import i powiadomienia. Testy Node sprawdzają ponad 280 asercji
modelu widoku, renderowania, escapowania, edytora i kontraktu motywu. Wszystkie dane testowe są
syntetyczne. GitHub Actions uruchamia zadania integracji i karty dla każdego pusha na `main` i PR.

## Licencja

[MIT](LICENSE) © 2026 Marcin Pasiut
