# Power Outages

Power Outages obserwuje zasilanie Twojego domu w Home Assistant. Zapisuje historię awarii, pokazuje dostępność zasilania w czasie i może wysyłać powiadomienia na telefon.

![Karta Power Outages w motywie Halcyon](docs/images/power-outages-halcyon.png)

*Karta Power Outages w motywie [Halcyon](https://github.com/M1ck0/halcyon) (Halcyon Modern Dark). Zrzut ekranu używa syntetycznych danych demonstracyjnych. Halcyon jest opcjonalny.*

**English:** [README.md](README.md)

## Najważniejsze funkcje

- Korzysta z czujników, które już masz w Home Assistant — nie wymaga nowego sprzętu ani dodatkowych czujników.
- Zapisuje historię awarii wraz z początkiem, końcem i czasem trwania.
- Pokazuje aktualne źródło zasilania, dostępność sieci i stan zasilania zapasowego.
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

### HACS lub Home Assistant Marketplace

1. Otwórz **HACS → Integracje**, znajdź **Power Outages** (albo dodaj `https://github.com/marcpst/ha-power-outages` jako niestandardowe repozytorium typu *Integration*).
2. Zainstaluj wersję **1.1.0**.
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

Aby później zmienić te ustawienia, otwórz **Ustawienia → Urządzenia i usługi → Power Outages → Konfiguruj**. Zapis nie usuwa historii.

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

Halcyon jest opcjonalny. Bez niego karta korzysta ze standardowego motywu Home Assistant, w tym z jasnego i ciemnego wariantu. Każdy styl Halcyon ma odpowiednik w standardowym motywie Home Assistant, więc karta pozostaje czytelna z dowolnym motywem.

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

Wybierz istniejący czujnik binarny, który przyjmuje wartości `on` lub `off` i informuje o dostępności sieci. Czujnik podający waty, wolty lub kWh nie może być użyty jako czujnik sieci.

**Karta pokazuje „Nieznane” lub „Niedostępne”.**

Sprawdź, czy wybrane czujniki są dostępne w Home Assistant. Jeśli historii nie da się odczytać, karta pokaże wyjaśnienie zamiast wymyślonych wartości.

**Nie dostaję powiadomień.**

Sprawdź nazwę usługi powiadomień, czy telefon jest zarejestrowany w aplikacji Home Assistant Companion i czy aplikacja ma zgodę na powiadomienia. Upewnij się, że stara automatyzacja nie wysyła równocześnie tych samych alertów.

**Czy mogę zmienić motyw?**

Tak. Wybierz Halcyon albo dowolny standardowy motyw Home Assistant. Karta zmienia wygląd od razu, bez przeładowania i ponownej konfiguracji.

**Czy Power Outages steruje falownikiem, baterią lub UPS?**

Nie. Integracja tylko odczytuje istniejące czujniki, zapisuje historię i — jeśli ją skonfigurujesz — wysyła powiadomienia.

**Gdzie jest zapisana historia?**

Automatycznie w pamięci Home Assistant. Pozostaje zachowana po restarcie, przeładowaniu i aktualizacji integracji.

## Aktualizacja

Zaktualizuj Power Outages przez HACS lub Home Assistant Marketplace albo zastąp folder integracji przy instalacji ręcznej. Uruchom ponownie Home Assistant, jeśli zostaniesz o to poproszony. Historia, ustawienia i identyfikatory encji są zachowywane między aktualizacjami.

## Podziękowania

- **Motyw Halcyon** autorstwa [M1ck0](https://github.com/M1ck0/halcyon). Zrzut ekranu w motywie Halcyon pokazuje ten osobny projekt razem z kartą Power Outages. Halcyon nie jest dołączony do tej integracji, nie jest przez nią modyfikowany ani nie jest wymagany do jej działania. Szczegóły atrybucji znajdziesz w [CREDITS.md](CREDITS.md).

## Licencja

[MIT](LICENSE) © 2026 Marcin Pasiut
