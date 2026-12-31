# Power Outages

Power Outages obserwuje zasilanie Twojego domu w Home Assistant. Zapisuje historię awarii, pokazuje dostępność zasilania w czasie, szacuje jak długo magazyn energii może jeszcze podtrzymać dom i może wysyłać powiadomienia na telefon.

![Karta Power Outages w motywie Halcyon](docs/images/power-outages-halcyon.png)

*Karta Power Outages w motywie [Halcyon](https://github.com/M1ck0/halcyon) (Halcyon Modern Dark). Zrzut ekranu używa syntetycznych danych demonstracyjnych. Halcyon jest opcjonalny.*

**English:** [README.md](README.md)

## Najważniejsze funkcje

- Korzysta z czujników, które już masz w Home Assistant — nie wymaga nowego sprzętu ani dodatkowych czujników.
- Zapisuje historię awarii wraz z początkiem, końcem i czasem trwania.
- Pokazuje aktualne źródło zasilania i informację o trwającej awarii, z wyróżnieniem kafelków przy pracy z magazynu energii oraz podczas awarii.
- Pokazuje kafelek **Czas podtrzymania** z szacowanym czasem zasilania domu przy obecnym obciążeniu — na podstawie istniejącego sensora czasu podtrzymania albo obliczony z poziomu naładowania magazynu, pojemności użytkowej i obciążenia domu.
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
- Opcjonalnie do kafelka czasu podtrzymania: istniejący sensor czasu podtrzymania albo sensor obciążenia domu, sensor poziomu naładowania magazynu i pojemność użytkowa magazynu. Szczegóły: [Czas podtrzymania](#czas-podtrzymania).

### HACS lub Home Assistant Marketplace

1. Otwórz **HACS → Integracje**, znajdź **Power Outages** (albo dodaj `https://github.com/marcpst/ha-power-outages` jako niestandardowe repozytorium typu *Integration*).
2. Zainstaluj wersję **2.0.0**.
3. Uruchom ponownie Home Assistant, jeśli zostaniesz o to poproszony.

### Instalacja ręczna

Skopiuj folder `custom_components/power_outages` do folderu `custom_components` w Home Assistant i uruchom ponownie Home Assistant. Karta jest instalowana razem z integracją.

## Konfiguracja

1. W Home Assistant otwórz **Ustawienia → Urządzenia i usługi → Dodaj integrację**.
2. Wyszukaj **Power Outages**.
3. Wybierz czujnik binarny dostępności sieci energetycznej.
4. Opcjonalnie wybierz czujnik binarny zasilania zapasowego. Może to być ten sam rodzaj czujnika, którego używasz do sprawdzania, czy dom pracuje z baterii.
5. Opcjonalnie wpisz usługę powiadomień, na przykład `notify.mobile_app_moj_telefon`. Pozostaw pole puste, aby wyłączyć powiadomienia z integracji Power Outages.
6. Opcjonalnie uzupełnij dane czasu podtrzymania opisane w sekcji [Czas podtrzymania](#czas-podtrzymania).
7. Zakończ konfigurację. Historia i encje są gotowe od razu.

Aby później zmienić te ustawienia, otwórz **Ustawienia → Urządzenia i usługi → Power Outages → Konfiguruj**. Zapis nie usuwa historii i nie wymaga usuwania ani ponownego dodawania integracji.

## Czas podtrzymania

Kafelek **Czas podtrzymania** (`Backup runtime` w wersji angielskiej) pokazuje, jak długo magazyn energii może podtrzymywać dom przy aktualnym obciążeniu. To szacunek pozostałego czasu przy obecnym poborze mocy, a nie gwarantowany czas pracy. Rzeczywisty czas zależy od zmian obciążenia, kondycji baterii, temperatury, ustawień rezerwy i zachowania falownika.

Integracja zasila kafelek w tej kolejności:

1. **Istniejący sensor czasu podtrzymania.** Jeśli wskażesz sensor, który już podaje czas podtrzymania całego domu (na przykład sensor czasu pracy baterii lub falownika z jednostką `s`, `min`, `h` lub `d`), integracja korzysta z niego i nie wykonuje drugiego szacowania. Wybieraj go tylko wtedy, gdy naprawdę opisuje podtrzymanie całego domu, a nie pojedynczego urządzenia ani UPS-a.
2. **Szacowanie z energii magazynu i obciążenia.** Bez sensora czasu podtrzymania integracja szacuje czas z bieżącego obciążenia domu w **W lub kW**, poziomu naładowania magazynu w **%**, pojemności użytkowej magazynu w **kWh** (podanej przez Ciebie — integracja nigdy jej nie zgaduje) oraz opcjonalnie:
   - **minimalnego SOC / rezerwy (%)** — części baterii, która nie powinna być używana; pozostaw puste dla 0 %;
   - **sprawności konwersji (%)** — stosowanej do energii zmagazynowanej; pozostaw puste dla 100 % (bez strat konwersji).

Szacunek to `dostępna energia [Wh] / aktualne obciążenie [W]`, gdzie dostępna energia to `pojemność użytkowa × (SOC − rezerwa) × sprawność`. Na przykład 16 kWh pojemności użytkowej przy 80 % SOC i 10 % rezerwy daje 11,2 kWh; przy obciążeniu 2 kW to około 5,6 godziny.

Gdy danych brakuje albo nie są wiarygodne, kafelek pokazuje **—** i komunikat **Brak danych**: np. gdy sensor obciążenia lub magazynu jest niedostępny albo podaje nieznaną wartość, jednostka nie jest obsługiwana, nie podano pojemności albo wartość jest poza zakresem. Przy zerowym obciążeniu domu kafelek pokazuje **Brak obciążenia**, a nie nieskończony czas. Integracja tworzy dodatkowy sensor `sensor.power_outages_battery_runtime`, który udostępnia tę samą wartość oraz atrybuty źródła i statusu; nie duplikuje Twojego istniejącego sensora czasu podtrzymania.

Sensory i pojemność ustawisz w **Ustawienia → Urządzenia i usługi → Power Outages → Konfiguruj** (Options Flow). Nie musisz usuwać ani ponownie dodawać integracji.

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

- **Tytuł i pastylka stanu.** Edytowalny tytuł jest wyrównany do lewej, bez ikony i podtytułu. Bezpośrednio pod nim pastylka **Praca z sieci** ma zieloną kropkę, gdy dom zasilany jest z sieci energetycznej; podczas pracy z magazynu zmienia się w pastylkę pracy z magazynu energii.
- **Kafelki źródła zasilania i awarii.** Dwa kafelki w jednym rzędzie. Kafelek źródła jest wyróżniony, gdy dom korzysta z magazynu energii, a kafelek awarii — gdy trwa awaria; po zakończeniu wracają do standardowego wyglądu. Usunięto starą pastylkę „Zasilanie zapasowe” i sekcję „Dostępność sieci”, bo te informacje niosą już kafelki.
- **Czas podtrzymania.** Kafelek na całą szerokość, wzorowany na kafelku czasu podtrzymania karty PowerWalker UPS: duży zegar `HH:MM:SS` z małymi etykietami `h / min / s` pod cyframi. Jest wyróżniony, gdy wartość jest dostępna, a przy braku danych pokazuje **—** i krótki komunikat.
- **Ostatnie awarie.** Panel w stylu sekcji „Diagnostyka”. Każde zdarzenie ma wiersz **Start** i wiersz **Stop** z datą i godziną wyrównanymi do lewej w tej samej kolumnie, czas trwania w formacie `HH:MM:SS` z etykietami `h / min / s` po prawej oraz pastylkę statusu.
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

Integracja nigdy nie wymyśla danych. Sensor obciążenia lub magazynu może być niedostępny albo nieznany, jednostka może być nieobsługiwana, może brakować pojemności albo wartość jest poza zakresem. Otwórz **Konfiguruj** i sprawdź wybrane encje oraz wartości.

**Kafelek czasu podtrzymania pokazuje „Brak obciążenia”.**

Sensor obciążenia domu podaje zero watów, więc nie ma aktualnego poboru, przez który można podzielić energię. Kafelek pokazuje **—** zamiast nieskończonego czasu.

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

Zaktualizuj Power Outages przez HACS lub Home Assistant Marketplace albo zastąp folder integracji przy instalacji ręcznej. Uruchom ponownie Home Assistant, jeśli zostaniesz o to poproszony. Historia, ustawienia i identyfikatory encji są zachowywane między aktualizacjami. Dotychczasowa konfiguracja działa po aktualizacji do wersji 2.0.0; opcjonalne dane czasu podtrzymania możesz dodać w dowolnym momencie w **Konfiguruj**.

## Podziękowania

- **Motyw Halcyon** autorstwa [M1ck0](https://github.com/M1ck0/halcyon). Zrzut ekranu w motywie Halcyon pokazuje ten osobny projekt razem z kartą Power Outages. Halcyon nie jest dołączony do tej integracji, nie jest przez nią modyfikowany ani nie jest wymagany do jej działania. Szczegóły atrybucji znajdziesz w [CREDITS.md](CREDITS.md).

## Licencja

[MIT](LICENSE) © 2026 Marcin Pasiut
