# Power Outages

Power Outages to integracja oraz karta Lovelace dla Home Assistant do monitorowania awarii zasilania i dostępności energii. Korzysta wyłącznie z encji wybranych w Home Assistant i nigdy nie steruje falownikiem, baterią ani BMS.

![Przegląd Power Outages w motywie Halcyon Dark](assets/screenshots/pl/overview.png)

*Przegląd z syntetycznymi danymi demonstracyjnymi w opcjonalnym motywie [Halcyon](https://github.com/M1ck0/halcyon) Dark — rzeczywisty render Firefoksa w wspólnym mockupie blueprint.*

**English:** [README.md](README.md)

## Funkcje

- Wykrywa potwierdzoną utratę i powrót zasilania z sieci; stany `unknown` i `unavailable` nigdy nie rozpoczynają awarii.
- Zapisuje historię awarii z czasem rozpoczęcia, zakończenia, czasem trwania i statusem; historia przetrwa restarty, aktualizacje i zmiany opcji.
- Pokazuje dostępność zasilania i statystyki awarii dla dzisiaj, miesiąca, roku i całego okresu, w tym uptime, downtime, liczbę awarii, łączny i średni czas. Kafelek **Średnio** i jego dialog historii pokazują, jak zmienia się średni czas trwania maksymalnie pięciu ostatnich zakończonych awarii.
- Wysyła konfigurowalne powiadomienia o utracie i powrocie zasilania.
- Wysyła powiadomienia o progach SOC baterii podczas potwierdzonej awarii, gdy dom pracuje z magazynu energii.
- Szacuje czas podtrzymania w formacie `HH:MM:SS` na podstawie bieżącego obciążenia domu, SOC baterii i pojemności użytkowej albo korzysta z istniejącego sensora czasu podtrzymania. Wynik jest szacunkiem, a nie gwarancją.
- Pamięta stan rozwinięcia parametrów **Czasu podtrzymania** osobno dla każdej karty w przeglądarce, tak jak **Ostatnie awarie**.
- Pozwala ręcznie wybrać wszystkie encje Home Assistant oraz zarządzać widocznością i kolejnością sekcji karty bezpośrednio: przyciskami **Ukryj / Pokaż**, **w górę / w dół** i przeciąganiem w edytorze, z natychmiastowym podglądem.

## Galeria

Rzeczywista karta i edytor wyrenderowane w Firefoksie w mobilnym viewporcie 390 px na deterministycznych danych syntetycznych (bez połączenia z produkcyjnym Home Assistant). Wartości są spójne z szacowanym czasem podtrzymania: 16 kWh pojemności użytkowej, 78% SOC, 10% rezerwy i obciążenie 1,85 kW dają 10,88 kWh energii dostępnej oraz **05:52:52** szacowanego czasu podtrzymania.

**Potwierdzona awaria — praca z magazynu energii**
![Awaria i stan baterii w motywie Halcyon Dark](assets/screenshots/pl/outage.png)

**Czas podtrzymania — rozwinięte parametry**
![Kafelek czasu podtrzymania w motywie Halcyon Dark](assets/screenshots/pl/runtime.png)

**Dostępność zasilania — pierścienie uptime i liczba awarii**
![Pierścienie dostępności w motywie Halcyon Dark](assets/screenshots/pl/availability.png)

**Historia awarii i statystyki**
![Ostatnie awarie i statystyki w motywie Halcyon Dark](assets/screenshots/pl/statistics.png)

**Szablon powiadomienia o awarii w edytorze karty**
![Konfiguracja powiadomienia o awarii w edytorze](assets/screenshots/pl/notifications.png)

**Edytor widoczności i kolejności**
![Sterowanie widocznością i kolejnością w edytorze](assets/screenshots/pl/configuration.png)

## Instalacja

Wymagania: Home Assistant 2026.10.0 lub nowszy oraz binarny sensor zasilania z sieci (`on` = zasilanie obecne, `off` = awaria). Opcjonalnie można wskazać binarny sensor pracy z magazynu i usługę powiadomień, np. `notify.mobile_app_my_phone`.

### HACS lub Home Assistant Marketplace

1. Otwórz **HACS → Integracje**, wyszukaj **Power Outages** lub dodaj `https://github.com/marcpst/ha-power-outages` jako repozytorium niestandardowe typu *Integration*.
2. Zainstaluj wersję **3.3.2**.
3. Uruchom ponownie Home Assistant, jeśli zostaniesz o to poproszony.

### Instalacja ręczna

Skopiuj katalog `custom_components/power_outages` do katalogu `custom_components` w Home Assistant i uruchom ponownie Home Assistant. Karta jest dostarczana razem z integracją.

## Konfiguracja

1. Otwórz **Ustawienia → Urządzenia i usługi → Dodaj integrację**, wyszukaj **Power Outages** i wskaż binarny sensor zasilania z sieci, opcjonalny binarny sensor pracy z magazynu oraz opcjonalną usługę powiadomień. Możesz je później zmienić w opcjach integracji; historia zostanie zachowana.
2. Dodaj kartę w edytorze pulpitu (**Dodaj kartę → Power Outages**). Edytor wizualny konfiguruje tytuł, język, liczbę wierszy historii, tryb kompaktowy, czas podtrzymania, powiadomienia oraz widoczność i kolejność sekcji dla karty. Selektory encji są wyszukiwalne, a każdą proponowaną encję można zmienić.
3. Zapisz pulpit. Wykrywanie awarii i powiadomienia działają w integracji również przy zamkniętej przeglądarce.

### Czas podtrzymania

Czas podtrzymania może korzystać z istniejącego sensora czasu podtrzymania, z automatycznego obliczenia na podstawie encji Home Assistant albo być wyłączony — wtedy kafelek nie jest renderowany. Automatyczne obliczenie używa bieżącej chwilowej mocy pobieranej przez dom w `W` lub `kW`, SOC baterii w `%`, pojemności użytkowej w `Wh` lub `kWh` oraz minimalnego SOC. Skumulowana energia, np. dzisiejszy import energii, nie jest mocą obciążenia; należy jawnie wskazać encję chwilowej mocy odbiorników domu.

Power Outages nie rozpoznaje producentów falowników ani baterii, nie zgaduje brakującej pojemności ani rezerwy i nie modyfikuje urządzeń. Błędne, nieaktualne lub brakujące dane pokazują **— / Brak danych**; zerowe obciążenie pokazuje **— / Brak obciążenia** zamiast nieskończonego czasu.

Opcjonalny przykład YAML:

```yaml
type: custom:power-outages-card
title: Power outages
grid_entity: binary_sensor.mains_power
runtime:
  capacity_source: manual
  capacity_value: 16
  capacity_unit: kWh
  soc_entity: sensor.battery_soc
  min_soc: 10
  load_entity: sensor.house_load_power
```

### Powiadomienia

Powiadomienia o awarii, powrocie zasilania i dowolnej liczbie progów SOC konfiguruje się w edytorze karty, a ustawienia są odwzorowywane w integracji. Alerty SOC są wysyłane wyłącznie podczas potwierdzonej awarii przy zasilaniu z baterii, a każdy próg maksymalnie raz na awarię. W szablonach można użyć `{soc}`, `{threshold}`, `{duration}`, `{load}`, `{runtime}`, `{capacity}` i `{name}`.

## Dokumentacja

- [Dokumentacja techniczna](docs/TECHNICAL.md) — model encji, usługi, obliczenia czasu podtrzymania i szczegóły karty.
- [Przewodnik migracji](docs/MIGRATION.md) — przejście ze starego archiwum i informacje o zgodności.
- [Historia zmian](CHANGELOG.md) — najważniejsze zmiany w kolejnych wersjach.
- [Podziękowania](CREDITS.md) — motywy i screenshoty podmiotów trzecich.

Aktualizuj przez HACS lub ręcznie, a następnie w razie potrzeby uruchom ponownie Home Assistant. Format historii, identyfikatory encji i unique_id pozostają zgodne między aktualizacjami; instalacja aktualizacji nie zmienia konfiguracji produkcyjnej.

## Podziękowania

- **Motyw Halcyon** autorstwa [M1ck0](https://github.com/M1ck0/halcyon). Halcyon jest opcjonalny, niezależny od Power Outages i nie jest dołączony do integracji. Szczegóły: [CREDITS.md](CREDITS.md).

## Licencja

[MIT](LICENSE) © 2026 Marcin Pasiut
