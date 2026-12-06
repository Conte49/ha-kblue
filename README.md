# Kblue for Home Assistant

Unofficial Home Assistant integration for **Kblue Kosmos** devices, through the
same cloud service the official **Kblue MyHub** app uses.

> This project is not affiliated with, endorsed by or supported by Kblue or
> Würth. "Kblue", "Kosmos", "MyHub" and the Kblue logo are trademarks of their
> owners and are used here only to say which devices the integration works with.

[Italiano più sotto](#italiano)

## What you get

| Kosmos function | Home Assistant entity | What you can do |
|---|---|---|
| Shutter / blind | `cover` | Position 0–100 (100 = open), open, close, stop, opening and closing state |
| Thermostat (probe) | `climate` | Setpoint, on / off, presets: automatic, manual, temporary manual, antifreeze |
| Thermostat (probe) | `sensor` | Measured temperature, with long-term statistics |
| Thermostat (probe) | `select` | Active program (for example Winter, Summer, Program 1) |
| Thermostat (probe) | `number` | Temperature of each level: Comfort, Comfort+, Night, Economy, Economy+, Antifreeze |
| Thermostat (probe) | `sensor` | Level the weekly program asks for now, until when, and the whole week |
| Thermostat (probe) | action `kblue.set_schedule` | Change the time slots of one or more days of the active program |
| Scene of the plant | `scene` | Run the scenes created in the app |

Each Kosmos becomes a device, placed in the room it has in the app. Each plant
(home) of the account becomes a device that groups its scenes.

## Requirements

- Home Assistant 2026.10 or newer.
- A Kblue MyHub account that already works in the official app, with the
  privacy policy accepted there.
- Internet access from Home Assistant to `services.kblue.cloud` (HTTPS).

## Installation

### With the Marketplace (HACS)

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Conte49&repository=ha-kblue&category=integration)

Or by hand:

1. Open the **Marketplace** (HACS before Home Assistant 2026.11), menu (three dots) → **Custom repositories**.
2. Add `https://github.com/Conte49/ha-kblue` with type **Integration**.
3. Search for **Kblue**, download it and restart Home Assistant.

### Manual

Copy `custom_components/kblue` into the `custom_components` folder of your Home
Assistant configuration and restart.

## Configuration

**Settings → Devices & services → Add integration → Kblue**, then sign in with
the email and password of the Kblue MyHub app. If the password changes, Home
Assistant asks for the new one.

## Weekly program

Each day has up to 8 slots. A slot keeps its level until its end time, that
minute included; the first slot starts at 00:00, the last one ends at 23:59 and
each lasts at least 15 minutes, as in the app. Heating levels: `comfort`,
`comfort_plus`, `night`, `economy`, `economy_plus`, `antifreeze`. Cooling
levels: `comfort`, `comfort_plus`, `night`, `economy`.

```yaml
action: kblue.set_schedule
target:
  entity_id: climate.living_room_thermostat
data:
  days: [monday, tuesday, wednesday, thursday, friday]
  slots:
    - level: night
      until: "05:59"
    - level: comfort
      until: "08:29"
    - level: economy
      until: "16:59"
    - level: comfort
      until: "21:59"
    - level: night
      until: "23:59"
```

The action changes the active program; the days not listed stay as they are.
The scheduled level sensor uses the time zone of Home Assistant, which should be
the one of the thermostats. Temperatures of the cooling levels start disabled:
enable them in the entity settings if you use cooling.

## How it works

- Cloud polling: one request per plant every 30 seconds reads every device.
- Commands go to the cloud, which forwards them to the devices. A shutter
  reports its new position a few seconds after it stops.
- Changing the setpoint of a thermostat in automatic mode switches it to
  temporary manual, as the official app does.
- Heating or cooling follows the program active on the thermostat. To switch
  between them, change program in the app.

## Limitations

- Works only while the Kblue cloud is reachable: there is no local control.
- Supported today: shutters, blinds, Kosmos thermostats with their programs,
  and plant scenes. Relay (diverter), automation and hub-managed devices are
  not supported yet.
- Pairing new devices, Wi-Fi setup, LED colours, rooms, scenes and program
  names are managed in the official app.
- Devices added in the app appear after reloading the integration.
- Setpoint range: 5–35 °C (41–95 °F).

## Privacy

The email and password are stored in your Home Assistant configuration, like any
other cloud integration, and are sent only to the Kblue cloud over HTTPS.
Diagnostics downloads leave out credentials, identifiers and the names given in
the app.

## Issues

Report problems at <https://github.com/Conte49/ha-kblue/issues>. Please attach
the diagnostics of the integration and never post your credentials.

## License

[MIT](LICENSE)

---

## Italiano

Integrazione non ufficiale di Home Assistant per i dispositivi **Kblue Kosmos**,
attraverso lo stesso servizio cloud usato dall'app ufficiale **Kblue MyHub**.

> Questo progetto non è affiliato, approvato o supportato da Kblue o Würth.
> "Kblue", "Kosmos", "MyHub" e il logo Kblue sono marchi dei rispettivi
> proprietari e sono usati solo per indicare con quali dispositivi funziona
> l'integrazione.

### Cosa offre

| Funzione Kosmos | Entità Home Assistant | Cosa si può fare |
|---|---|---|
| Tapparella / tenda | `cover` | Posizione 0–100 (100 = aperta), apri, chiudi, stop, stato di apertura e chiusura |
| Termostato (sonda) | `climate` | Temperatura impostata, acceso / spento, modalità: automatico, manuale, manuale temporaneo, antigelo |
| Termostato (sonda) | `sensor` | Temperatura misurata, con statistiche a lungo termine |
| Scenario dell'impianto | `scene` | Avvio degli scenari creati nell'app |

Ogni Kosmos diventa un dispositivo, assegnato alla stanza che ha nell'app. Ogni
impianto dell'account diventa un dispositivo che raggruppa i suoi scenari.

### Requisiti

- Home Assistant 2026.10 o successivo.
- Un account Kblue MyHub già funzionante nell'app ufficiale, con l'informativa
  sulla privacy accettata.
- Accesso a internet da Home Assistant verso `services.kblue.cloud` (HTTPS).

### Installazione

Con il pulsante qui sopra, oppure dal **Marketplace** (HACS prima di Home Assistant 2026.11) → menu (tre puntini) → **Archivi digitali personalizzati**,
aggiungi `https://github.com/Conte49/ha-kblue` come **Integrazione**, cerca
**Kblue**, scaricala e riavvia Home Assistant.

In alternativa copia `custom_components/kblue` nella cartella
`custom_components` della configurazione e riavvia.

### Programmi

Per ogni termostato ci sono anche: il programma attivo (`select`), la
temperatura di ogni livello (`number`: Comfort, Comfort+, Notte, Economy,
Economy+, Antigelo), il livello richiesto ora dal programma (`sensor`, con la
settimana completa negli attributi) e l'azione `kblue.set_schedule` per
cambiare le fasce orarie dei giorni del programma attivo. Ogni giorno ha fino a
8 fasce; ogni fascia vale fino all'orario indicato, minuto compreso, l'ultima
finisce alle 23:59 e ognuna dura almeno 15 minuti, come nell'app. Le
temperature dei livelli di raffrescamento sono disattivate all'inizio:
attivale nelle impostazioni dell'entità se usi il raffrescamento.

### Configurazione

**Impostazioni → Dispositivi e servizi → Aggiungi integrazione → Kblue**, poi
accedi con email e password dell'app Kblue MyHub.

### Come funziona e limiti

- Lettura dal cloud ogni 30 secondi, con una richiesta per impianto.
- I comandi passano dal cloud. La tapparella comunica la nuova posizione pochi
  secondi dopo essersi fermata.
- Cambiare la temperatura di un termostato in automatico lo porta in manuale
  temporaneo, come nell'app ufficiale.
- Riscaldamento o raffrescamento dipendono dal programma attivo: per cambiarlo
  usa l'app.
- Senza cloud Kblue non funziona: non c'è controllo locale.
- Supportati oggi: tapparelle, tende, termostati Kosmos con i loro programmi e
  scenari. Relè, automazioni e dispositivi gestiti dall'hub non sono ancora
  supportati.
- Abbinamento di nuovi dispositivi, Wi-Fi, colori dei LED, stanze, scenari e
  nomi dei programmi si gestiscono nell'app ufficiale.
- I dispositivi aggiunti nell'app compaiono dopo aver ricaricato l'integrazione.
