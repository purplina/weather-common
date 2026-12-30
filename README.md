# weather-common

Pobiera prognozę dla Polski raz, trzy razy na dobę, dla kilku serwisów.

```bash
python3 scripts/fetch.py      # zapisuje out/weather.json i out/grid.json
python3 -m pytest
```

Workflow `fetch.yml` publikuje oba pliki na gałęzi `data` (zawsze jeden,
nadpisywany commit), a potem wysyła `repository_dispatch: weather-updated` do
repozytoriów z listy `CONSUMERS`. Gdy pobieranie się nie uda, nic nie
publikuje i nie wysyła, więc serwisy zostają przy ostatniej wersji.

## Pliki

| Plik | Zawartość | Odbiorca |
|---|---|---|
| `weather.json` | 16 stolic województw, wiersz na godzinę, z astronomią | fishing-forecast |
| `grid.json` | siatka 13 x 15 punktów, kolumna na pole | biomet |

Układ `grid.json` opisuje `build_grid` w `weather_common/products.py`.
Czasy są lokalne (Europe/Warsaw), `fetched_at` w UTC.

Format jest kontraktem: pola wolno dodawać, nie wolno usuwać ani zmieniać im
znaczenia. Dostawcę danych zna tylko `weather_common/client.py`.

## Konfiguracja

- Repo publiczne: odbiorcy czytają gałąź `data` bez tokenu.
- Sekret `DISPATCH_TOKEN`: fine-grained PAT z prawem Contents: Read and write
  do repozytoriów z `CONSUMERS`.

Dane: [Open-Meteo.com](https://open-meteo.com/), CC BY 4.0, uzupełnione
o pola wyliczane.
