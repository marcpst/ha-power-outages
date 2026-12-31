# Power Outages

Power Outages obserwuje zasilanie Twojego domu w Home Assistant. Zapisuje historię awarii, pokazuje dostępność zasilania w czasie, szacuje jak długo magazyn energii może jeszcze podtrzymać dom i może wysyłać powiadomienia na telefon.

![Karta Power Outages w motywie Halcyon](docs/images/power-outages-halcyon.png)

*Karta Power Outages w motywie [Halcyon](https://github.com/M1ck0/halcyon) (Halcyon Modern Dark). Zrzut ekranu używa syntetycznych danych demonstracyjnych. Halcyon jest opcjonalny.*

**English:** [README.md](README.md)

## Najważniejsze funkcje

- Korzysta z czujników, które już masz w Home Assistant — nie wymaga nowego sprzętu ani dodatkowych czujników.
- Zapisuje historię awarii wraz z początkiem, końcem i czasem trwania.
- Pokazuje aktualne źródło zasilania i informację o trwającej awarii, z wyróżnieniem kafelków przy pracy z magazynu energii oraz podczas awarii.
- Pokazuje kafelek **Czas podtrzymania** z szacowanym czasem zasilania domu przy obecnym obciążeniu — na podstawie istniejącego sensora czasu podtrzymania albo obliczony przez integrację z bieżącego obciążenia domu, SOC magazynu i pojemności ze wskazanego źródła (profil urządzenia, encja pojemności, obliczenie z danych BMS lub ręczna pojemność kWh), albo całkowicie ukryty po wyłączeniu funkcji.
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
- Opcjonalnie do kafelka czasu podtrzymania: istniejący sensor czasu podtrzymania albo sensor obciążenia domu, źródło SOC magazynu i źródło pojemności (profil magazynu, encja pojemności, obliczenie z danych BMS lub ręczna pojemność kWh). Czas podtrzymania konfiguruje się osobno dla każdej karty w edytorze karty Lovelace; gdy istnieją jednoznaczne sensory obciążenia i SOC falownika Deye, są one proponowane jako wartości początkowe, a każdą opcję można zmienić. Szczegóły: [Czas zasilania z magazynu](#czas-zasilania-z-magazynu).

### HACS lub Home Assistant Marketplace

1. Otwórz **HACS → Integracje**, znajdź **Power Outages** (albo dodaj `https://github.com/marcpst/ha-power-outages` jako niestandardowe repozytorium typu *Integration*).
2. Zainstaluj wersję **2.2.1**.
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

Options Flow integracji zarządza wyłącznie monitorowanymi encjami sieci i zasilania zapasowego oraz usługą powiadomień. **Czas podtrzymania nie jest tam konfigurowany**: każda karta Lovelace ma własne ustawienia czasu podtrzymania w edytorze karty (zobacz [Czas zasilania z magazynu](#czas-zasilania-z-magazynu)). Aby później zmienić encje integracji, otwórz **Ustawienia → Urządzenia i usługi → Power Outages → Konfiguruj**. Zapis zachowuje historię i nie wymaga usuwania ani ponownego dodawania integracji.

## Czas zasilania z magazynu

Kafelek **Czas podtrzymania** pokazuje, jak długo domowy magazyn energii może zasilać dom przy bieżącym obciążeniu. To szacunek oparty na aktualnych danych, a nie gwarantowany czas pracy: zmiany obciążenia, starzenie baterii, temperatura, rezerwa i zachowanie falownika mogą zmienić rzeczywisty czas.

Konfiguracja czasu podtrzymania należy do **każdej instancji karty osobno** i jest edytowana w edytorze wizualnym Lovelace w sekcji **Czas zasilania z magazynu** (`Battery backup time`) lub w YAML pod kluczem `runtime:`. Ten sam model danych obsługuje edytor i YAML. Zmiana trybu, źródeł, profilu lub wartości w jednej karcie nie zmienia innych kart. Całe rozpoznawanie modelu, walidację i obliczenia wykonuje integracja przez dedykowaną operację WebSocket `power_outages/runtime_calculate`: karta wysyła wyłącznie ustawienia tej instancji, a backend odczytuje bieżące stany i zwraca wynik wraz z informacją o źródłach parametrów. W JavaScript nie ma drugiego kalkulatora, integracja nie tworzy globalnego sensora dla kart ani nie modyfikuje dashboardów.

**Trzy tryby pracy.** Wszystkie są dostępne w edytorze karty; przełączanie trybów ukrywa nieistotne pola, nie usuwając zapisanych wartości:

1. **Istniejący sensor** (`mode: sensor`). Wybierz istniejącą encję podającą czas podtrzymania całego domu (jednostki `s`, `min`, `h` lub `d`, np. `sensor.power_outages_battery_runtime`). Widoczne jest tylko pole sensora. Wartość jest pokazywana bez przeliczania i bez etykiety „Szacunek”. Dane niedostępne, nieprawidłowe lub nieaktualne pokazują brak danych.
2. **Automatyczne obliczanie** (`mode: calculated`). Edytor dzieli się na **Dane pomiarowe**, **Magazyn energii** i **Parametry zaawansowane**. Każde pole ma krótkie wyjaśnienie, a każdy parametr ma jednoznacznie określone źródło:
   - **Obciążenie domu** (`load_entity`) — encja chwilowej mocy w `W` lub `kW` z `device_class: power`. Energia skumulowana (`kWh`), import z sieci (`grid_power` obejmuje też ładowanie baterii), moc baterii, wyjście UPS/backup i pojedyncze fazy nie są akceptowane jako zamiennik; backend odrzuca liczniki energii nawet przy błędnej jednostce. Wybrana jawnie encja mocy jest akceptowana tylko wtedy, gdy naprawdę reprezentuje obciążenie domu.
   - **Aktualny SOC** — `soc_source: entity` z wyszukiwalnym selektorem SOC (preferowane; `%`, `0–100`, odczyt na bieżąco) albo `soc_source: manual` ze statyczną wartością `soc_value` (`0–100 %`). Ręczny SOC jest wyraźnie oznaczony jako statyczna wartość awaryjna, nie odczyt BMS, i nie zmienia się podczas rozładowywania.
   - **Źródło pojemności** (`capacity_source`) — jedno z:
     - `auto` — automatyczne rozpoznanie profilu urządzenia. Integracja przegląda Device Registry, Entity Registry, encje BMS i ich atrybuty w poszukiwaniu jednoznacznego modelu baterii i dopasowuje go do własnej bazy profili. Rozpoznanie modelu falownika **nigdy** nie oznacza automatycznie modelu baterii. Profil można też wybrać jawnie: `profile: deye_se_f16_c_lv`; edytor pokazuje rozpoznanego producenta, model, pojemność nominalną, użytkową, katalogową, pojemność przyjętą do obliczeń, liczbę modułów i źródło. Liczba modułów pochodzi z BMS, jeśli jest dostępna; w przeciwnym razie z profilu (jeden kompletny moduł) lub z jawnego pola `modules` — nigdy nie jest liczona podwójnie.
     - `entity` — bezpośrednia encja pojemności w `kWh` lub `Wh` (`capacity_entity`). SOC, napięcie, prąd, moc i liczniki narastające energii są odrzucane; wartość encji jest używana bez mnożenia przez liczbę modułów.
     - `calculated` — pojemność obliczana z kilku danych BMS (`capacity_calculation: voltage_ah` albo `modules_x_energy`). `modules_x_energy` mnoży liczbę identycznych modułów przez energię jednego modułu (`module_energy_entity` lub `module_energy_kwh`); `voltage_ah` mnoży napięcie nominalne przez pojemność w Ah (`nominal_voltage_entity`/`nominal_voltage_v` oraz `capacity_ah_entity`/`capacity_ah`). Domyślny zakres Ah to cały magazyn (`capacity_ah_scope: bank`) — całkowita pojemność z BMS nie jest ponownie mnożona przez moduły. Dla `capacity_ah_scope: module` poprawnie uwzględniana jest liczba modułów i topologia (`parallel` lub `series`). Akceptowane jest tylko napięcie nominalne; chwilowy sensor napięcia BMS jest odrzucany. Sprzeczne wartości encji i wartości ręcznych są odrzucane, nie zgadywane.
     - `manual` — pojemność awaryjna `capacity_kwh` (`> 0`, `≤ 1000 kWh`), gdy nie ma rozpoznawalnego profilu ani odpowiednich encji.
   - **Parametry zaawansowane** są domyślnie zwinięte i nie wymagają potwierdzania: minimalny SOC / rezerwa to **10 %** (`min_soc_source: default`, `manual` z `min_soc` albo `entity` z `min_soc_entity`), a sprawność to **95 %** (`efficiency_source: default`, `manual` z `efficiency` albo `entity` z `efficiency_entity`). Wartość 95 % jest założeniem do estymacji, a **nie** pomiarem falownika. Encja sprawności jest opcjonalna i nigdy nie jest sztucznie tworzona; ustawienia sprawności ładowania Deye nie są traktowane jako sprawność obiegu ani proponowane automatycznie.
3. **Wyłączone** (`mode: disabled`). Kafelek i jego etykieta nie są renderowane, nie pojawia się komunikat „Brak danych”, a karta nie wykonuje żadnych wywołań backendu, subskrypcji ani obliczeń. Wybranie **Wyłączone** ukrywa wszystkie pozostałe pola; ukryte wartości są zachowane tylko po to, aby powrót do trybu przywrócił ustawienia.

**Źródła parametrów i przejrzystość.** Odpowiedź backendu wskazuje źródło każdego parametru — profil urządzenia (`Profil urządzenia`), encję Home Assistant (`Encja Home Assistant`), obliczenie z danych BMS (`Obliczenie na podstawie danych BMS`), wartość ręczną (`Wartość ręczna`) lub wartość domyślną (`Wartość domyślna`) — zarówno w podglądzie edytora, jak i w danych diagnostycznych zwracanych karcie. Wartości domyślne nigdy nie są przedstawiane jako pomiary, a wartości profilu jako odczyt BMS. Kafelek ma niewidoczne atrybuty `data-*` oraz podpowiedź z rozpoznanym profilem/źródłem, zachowując dotychczasowy wygląd zegara.

**Wbudowany profil Deye.** Pierwszy obsługiwany profil magazynu to **Deye SE-F16-C LV**: LiFePO4, napięcie nominalne 51,2 V, pojemność nominalna 314 Ah, energia nominalna ok. 16,08 kWh, pojemność katalogowa 16 kWh. Dokumentacja Deye podaje zalecaną głębokość rozładowania 90 % i 14,4 kWh energii użytkowej przy tym DoD; profil przechowuje obie wartości osobno. Obliczenia używają **16 kWh energii nominalnej** producenta i odejmują skonfigurowany minimalny SOC raz (domyślnie 10 %), co przy SOC 100 % daje dokładnie 14,4 kWh przed sprawnością; 90 % DoD **nie** jest stosowane jako drugi mnożnik. Dla kilku identycznych jednostek SE-F16-C LV połączonych równolegle pojemność rośnie z liczbą modułów; połączenie szeregowe kompletnych pakietów 51,2 V jest dla tego profilu odrzucane.

**Rzeczywiste ograniczenia Deye.** Integracja używa tylko informacji, które integracja falownika i BMS rzeczywiście udostępniają w Home Assistant. W audytowanej instalacji urządzenie falownika to `Deye` / `SG0*LP3`, oddzielne urządzenie baterii/BMS to `Deye` **bez modelu**, a BMS udostępnia SOC pakietu, pojemność 314 Ah, SOH i dane ogniw, ale nie udostępnia modelu baterii, liczby modułów ani wiarygodnej encji sprawności systemu. Automatyczne rozpoznanie profilu nie może więc na podstawie tych danych wybrać `SE-F16-C LV`; edytor informuje, że model nie został rozpoznany, i pozwala wybrać profil `Deye SE-F16-C LV`, użyć encji/obliczenia pojemności albo wpisać kWh ręcznie. Nie zakładaj, że model falownika określa model baterii.

**Sensory Deye.** Do obciążenia domu używaj łącznego sensora chwilowej mocy **Load Power** (`sensor.deye_falownik_load_power`, W, `power`, `measurement`), a do SOC głównego sensora baterii (`sensor.deye_falownik_battery`, %, `battery`, `measurement`). **Nie** używaj `Today Energy Import` ani innych sensorów energii w kWh jako obciążenia: energia skumulowana to nie moc. **Nie** zakładaj, że import z sieci równa się obciążeniu domu — `Grid Power` zawiera też ładowanie baterii — i nie używaj `Load UPS Power` (tylko wyjście backup) ani sensorów faz. Niestabilny szacunek kWh `Battery Capacity` (liczony tylko podczas ładowania/rozładowania), chwilowe napięcie/prąd i SOC pojedynczego pakietu nie są automatycznie podstawiane za pojemność ani główny SOC. Zgodna encja pojemności Ah (np. `sensor.deye_falownik_battery_1_capacity`, 314 Ah) może być użyta tylko przez jawne obliczenie `voltage_ah` razem z wartością napięcia nominalnego i poprawnym zakresem Ah; nie jest po cichu mnożona przez chwilowe napięcie.

**Obliczenia.** Jeden wspólny algorytm backendu w `custom_components/power_outages/runtime.py` to `energia dostępna [Wh] = pojemność [kWh] × 1000 × max(0, (SOC − minimalny SOC) / 100) × sprawność / 100` oraz `czas [s] = energia dostępna [Wh] / bieżące obciążenie [W] × 3600`; wynik jest zwracany w sekundach i prezentowany jako `HH:MM:SS`. Przykład: 16 kWh, 80 % SOC, 10 % rezerwy, 95 % sprawności i 2 kW dają `16 × (80 − 10) / 100 × 0,95 = 10,64 kWh`; `10,64 / 2 = 5,32 h` = **05:19:12**. Szacunek używa tylko bieżących wartości i nie zakłada stałego obciążenia w przyszłości. Żadna niepodana pojemność, rezerwa ani sprawność nie jest zgadywana; jeśli bezpośrednia encja energii dostępnej nie istnieje (jak w audytowanej instalacji Deye), integracja używa wspólnego wzoru zamiast ją wymyślać.

**Walidacja, aktualność i brak danych.** Backend waliduje każdy parametr i stan encji: obciążenie musi być nieujemną liczbą skończoną w `W`/`kW` z `device_class: power` (liczniki energii i nieobsługiwane jednostki są odrzucane); SOC `0–100 %`; pojemność `> 0` i `≤ 1000 kWh`; liczba modułów całkowita `1–64`; minimalny SOC `0–100 %`; sprawność `> 0` i `≤ 100 %`. Wartości `unknown`, `unavailable`, `none`, nieliczbowe, ujemne, poza zakresem, sprzeczne lub z błędną jednostką nigdy nie dają czasu. Nierozpoznany/niejednoznaczny model baterii zwraca `unknown_device`/`unknown_battery_model`/`ambiguous`, brak pojemności `missing_capacity`, a surowe wyjątki backendu nigdy nie trafiają do karty. Raporty obciążenia i żywego SOC starsze niż **5 minut** są nieaktualne (`stale_data`); karta planuje odświeżenie w chwili wygaśnięcia ważności i czyści starą wartość. Ręczny SOC jest statyczny i nie wygasa, ale nieaktualne obciążenie nadal unieważnia wynik. Stany kafelka: `HH:MM:SS` dla poprawnego wyniku, **— / Brak obciążenia** dla zerowego obciążenia (nigdy `Infinity` ani `NaN`), **— / Nie skonfigurowano** dla niekompletnej konfiguracji oraz **— / Brak danych** dla danych niedostępnych, nieprawidłowych, nierozpoznanego modelu, braku pojemności, nieaktualnych lub błędu komunikacji. Dotychczasowy sensor `sensor.power_outages_battery_runtime` zostaje zachowany dla kompatybilności: działa z ustawieniami z wersji 2.0.1 i może być wybrany w trybie **Istniejący sensor**.

**Kompatybilność wsteczna.** Karty i YAML z wersji 2.1.0 (ręczne `capacity_kwh`, `min_soc`, `efficiency` z encjami obciążenia i SOC) działają bez zmian: takie żądania są traktowane jako zgodny schemat 2.1 z dotychczasowymi domyślnymi wartościami przy pominiętych polach. Otwarcie starszej karty w edytorze 2.2 mapuje zapisane wartości ręczne na jawne źródła, nie usuwając ich. Karty bez sekcji `runtime` nadal korzystają z dotychczasowego sensora integracji, a dashboardy nie są modyfikowane automatycznie.

**Praca z sieci i z magazynu.** Gdy dom pracuje z sieci, obliczona wartość to hipotetyczny czas podtrzymania przy bieżącym obciążeniu i jest wyraźnie oznaczona **Szacunek**, a nie rzeczywistym pozostałym czasem pracy. Gdy dom pracuje z magazynu, kafelek pokazuje szacowany pozostały czas wynikający z energii dostępnej. Istniejący sensor czasu podtrzymania jest pokazywany bez etykiety szacunku.

## Dodanie karty do dashboardu

1. Otwórz dashboard i wybierz **Edytuj** (ikonę ołówka).
2. Wybierz **Dodaj kartę**, wyszukaj **Power Outages** i wybierz ją.
3. Dostosuj opcjonalne ustawienia w edytorze wizualnym: tytuł, język, liczbę wierszy historii, widoczność historii i kompaktowe odstępy.
4. W sekcji **Czas zasilania z magazynu** (`Battery backup time`) wybierz tryb. W **Automatycznym obliczaniu** wskaż encje obciążenia i SOC oraz źródło pojemności: automatyczny profil, encję pojemności, obliczenie z danych BMS albo ręczną pojemność kWh; liczbę modułów oraz zaawansowane minimalny SOC/sprawność zmieniaj tylko w razie potrzeby. Selektory encji są wyszukiwalne, pola liczbowe mają jednostki i walidację, integracja pokazuje podgląd rozpoznanego profilu i źródeł parametrów, a zmiany zapisują się od razu bez dodatkowego zatwierdzania. Ponowne otwarcie edytora przywraca zapisane wartości.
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
  soc_source: entity  # entity | manual (dla manual dodaj soc_value: 80)
  soc_entity: sensor.deye_falownik_battery
  capacity_source: auto  # auto | entity | calculated | manual
  profile: deye_se_f16_c_lv  # opcjonalny jawny profil; pomiń, aby integracja rozpoznała baterię
  min_soc_source: default  # default (10 %) | manual | entity
  efficiency_source: default  # default (95 %) | manual | entity
# Przykłady awaryjne:
# capacity_source: manual, capacity_kwh: 16, min_soc: 10, efficiency: 95
# capacity_source: entity, capacity_entity: sensor.battery_capacity_kwh
# capacity_source: calculated, capacity_calculation: voltage_ah, capacity_ah_entity: sensor.battery_capacity_ah, nominal_voltage_v: 51.2, capacity_ah_scope: bank, modules: 1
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

Wybierz istniejący czujnik binarny, który przyjmuje wartości `on` lub `off` i informuje o dostępności sieci. Czujnik podający waty, wolty lub kWh nie może być użyty jako czujnik sieci. Do czasu podtrzymania wybierz istniejące sensory z jednostkami `W`/`kW` (obciążenie, `device_class: power`), `%` (poziom naładowania), zgodną encję pojemności (`kWh`/`Wh`) lub `s`/`min`/`h`/`d` (czas podtrzymania).

**Karta pokazuje „Brak danych” lub „—”.**

Sprawdź, czy wybrane czujniki są dostępne w Home Assistant i podają wartości liczbowe. Dla kafelka czasu podtrzymania sprawdź źródło pojemności: wybierz profil lub wpisz pojemność kWh, gdy model baterii nie jest rozpoznany, i upewnij się, że jednostki oraz `device_class` pasują do wybranego źródła. Jeśli historii nie da się odczytać, karta pokaże wyjaśnienie zamiast wymyślonych wartości.

**Kafelek czasu podtrzymania pokazuje „Brak danych” zamiast czasu.**

Backend nigdy nie wymyśla danych. Sensor obciążenia lub baterii może być niedostępny albo nieznany, jednostka lub `device_class` mogą być nieobsługiwane, model baterii może nie być rozpoznany, może brakować pojemności, wartość może być poza zakresem, dane mogą być sprzeczne, minimalny SOC może przekraczać bieżący SOC albo raport obciążenia/SOC może być starszy niż 5 minut (nieaktualny). Otwórz edytor karty, sekcję **Czas zasilania z magazynu** (`Battery backup time`), i sprawdź źródła, encje oraz parametry tej karty. Jeśli kafelek w ogóle się nie pojawia, tryb jest **Wyłączony** — wybierz **Istniejący sensor** albo **Automatyczne obliczanie**. Dla `unknown_battery_model`/`unknown_device` wybierz pasujący profil z listy albo podaj pojemność z encji lub ręcznie; dla **Nie skonfigurowano** uzupełnij wymagane pola.

**Kafelek czasu podtrzymania pokazuje „Brak obciążenia”.**

Sensor obciążenia domu podaje zero watów, więc nie ma aktualnego poboru, przez który można podzielić energię. Kafelek pokazuje **—** zamiast nieskończonego czasu.

**Które sensory Deye wybrać do szacowania?**

Użyj `sensor.deye_falownik_load_power` dla obciążenia domu (łączna moc W wszystkich faz, `measurement`) oraz `sensor.deye_falownik_battery` dla SOC (%, `battery`, `measurement`). Nie używaj `today_energy_import` ani innych sensorów energii w kWh jako obciążenia, importu z sieci (obejmuje też ładowanie baterii), `load_ups_power` (tylko wyjście backup) ani sensorów pojedynczych modułów, np. `battery_1`. Rzeczywista integracja Deye udostępnia urządzenie falownika jako `SG0*LP3`, ale oddzielne urządzenie baterii/BMS nie ma modelu; automatyczne rozpoznanie profilu nie może więc wybrać `SE-F16-C LV` na podstawie nazwy falownika. W edytorze wybierz profil **Deye SE-F16-C LV** ręcznie, wskaż encję pojemności, użyj obliczenia z napięcia nominalnego i Ah albo wpisz pojemność kWh ręcznie. Minimalny SOC domyślnie wynosi 10 %, a sprawność 95 %; obie wartości są założeniami, chyba że podasz wiarygodną encję.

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

Zaktualizuj Power Outages przez HACS lub Home Assistant Marketplace albo zastąp folder integracji przy instalacji ręcznej. Uruchom ponownie Home Assistant, jeśli zostaniesz o to poproszony. Historia, ustawienia i identyfikatory encji są zachowywane między aktualizacjami; ponowne dodawanie integracji nie jest potrzebne. Wersja 2.2.1 to poprawka kompatybilności dla odbiorców legacy’owego runtime: `sensor.power_outages_battery_runtime`, tryb `sensor` starego API i stary payload obliczeniowy 2.1 ponownie zwracają status `stale` dla nieaktualnych danych, a nowy model 2.2 nadal zwraca `stale_data`. Zachowuje też migrację wpisu konfiguracji z 2.1.0 (dotychczasowe ustawienia czasu podtrzymania pozostają w `entry.data`, istniejący sensor `sensor.power_outages_battery_runtime` oraz stare karty bez sekcji `runtime` nadal działają, a **Konfiguruj** nadal zarządza tylko encjami sieci/backupu i usługą powiadomień). Dashboardy nie są modyfikowane automatycznie. Starszy YAML konfiguracji per karta działa bez zmian; otwórz edytor karty, aby użyć nowej sekcji **Czas zasilania z magazynu** (`Battery backup time`). Karty pozostawione bez zmian zachowują dotychczasową konfigurację.

## Podziękowania

- **Motyw Halcyon** autorstwa [M1ck0](https://github.com/M1ck0/halcyon). Zrzut ekranu w motywie Halcyon pokazuje ten osobny projekt razem z kartą Power Outages. Halcyon nie jest dołączony do tej integracji, nie jest przez nią modyfikowany ani nie jest wymagany do jej działania. Szczegóły atrybucji znajdziesz w [CREDITS.md](CREDITS.md).

## Licencja

[MIT](LICENSE) © 2026 Marcin Pasiut
