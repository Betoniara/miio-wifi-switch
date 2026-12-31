# miio-wifi-switch

Skrypt przełącza urządzenie Xiaomi lub Yeelight do innej sieci WiFi bez resetu i ponownego dodawania w aplikacji.

Wysyła przez sieć lokalną polecenie `miIO.config_router` z nową nazwą sieci i hasłem. Urządzenie musi działać i być dostępne w obecnej sieci.

> **Potwierdzone:** przełączenie poleceniem `miIO.config_router` zadziałało na `yeelink.light.ceiling15` (firmware 23). Inne modele nie były sprawdzone i mogą polecenia nie przyjąć.

## Wymagania

- Python 3.9 lub nowszy i biblioteka `cryptography`
- komputer, z którego widać urządzenie (UDP 54321)
- token urządzenia, np. z [Xiaomi Cloud Tokens Extractor](https://github.com/PiotrMachowski/Xiaomi-cloud-tokens-extractor)
- numer konta Xiaomi, do którego jest przypisane urządzenie; w Home Assistant widać go w nazwie wpisu integracji Xiaomi Home
- nowa sieć w paśmie obsługiwanym przez urządzenie, zwykle tylko 2,4 GHz, z WPA2

## Użycie

```
pip install -r requirements.txt
```

Sam odczyt: model, firmware i obecna sieć. Dobry pierwszy krok, bo sprawdza też token:

```
python miio_wifi_switch.py 192.0.2.10
```

Przełączenie:

```
python miio_wifi_switch.py 192.0.2.10 --ssid "NOWA_SIEC" --uid 1234567890
```

Skrypt pyta o token i dwa razy o hasło do nowej sieci, w ukrytych polach. Zmianę wysyła dopiero po wpisaniu `TAK`. Tokenu ani hasła nie zapisuje.

| Parametr | Znaczenie |
|---|---|
| `host` | adres IP urządzenia |
| `--ssid` | nowa sieć; bez niej tylko odczyt |
| `--uid` | numer konta Xiaomi, wymagany przy `--ssid` |
| `--wait` | ile sekund czekać na powrót urządzenia, domyślnie 60 |

| Kod wyjścia | Znaczenie |
|---|---|
| 0 | gotowe albo sam odczyt |
| 1 | sieć bez zmian |
| 2 | polecenie wysłane, ale powrotu nie potwierdzono |

## Ryzyko

- **Złe hasło lub nieobsługiwana sieć:** urządzenie może zniknąć z WiFi. Zostaje wtedy reset i ponowne dodanie w aplikacji.
- **Zły numer konta:** urządzenie może stracić powiązanie z aplikacją.
- **Nowy adres IP:** po zmianie sieci router może nadać inny. Skrypt sprawdza tylko stary adres, więc zakończy się kodem 2, choć urządzenie działa.
- **Osobna podsieć:** Home Assistant może wymagać nowego adresu i reguły w zaporze (Yeelight: TCP 55443, wykrywanie UDP 1982).

## Testy

```
python -m unittest discover tests
```
