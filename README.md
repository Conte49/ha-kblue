# Kblue for Home Assistant

Unofficial Home Assistant integration for **Kblue Kosmos** devices, through the
same cloud service the official **Kblue MyHub** app uses.

> This project is not affiliated with, endorsed by or supported by Kblue or
> Würth. "Kblue", "Kosmos" and "MyHub" are trademarks of their owners and are
> used here only to say which devices the integration works with.

[Italiano più sotto](#italiano)

## What you get

| Kosmos function | Home Assistant entity | What you can do |
|---|---|---|
| Shutter / blind | `cover` | Position 0–100 (100 = open), open, close, stop, opening and closing state |
| Thermostat (probe) | `climate` | Setpoint, on / off, presets: automatic, manual, temporary manual, antifreeze |
| Thermostat (probe) | `sensor` | Measured temperature, with long-term statistics |
| Scene of the plant | `scene` | Run the scenes created in the app |

Each Kosmos becomes a device, placed in the room it has in the app. Each plant
(home) of the account becomes a device that groups its scenes.

## Requirements

- Home Assistant 2026.10 or newer.
- A Kblue MyHub account that already works in the official app, with the
  privacy policy accepted there.
- Internet access from Home Assistant to `services.kblue.cloud` (HTTPS).

## Installation

### With HACS (Marketplace)

1. Open **HACS**, menu (three dots) → **Custom repositories**.
2. Add `https://github.com/Conte49/ha-kblue` with type **Integration**.
3. Search for **Kblue**, download it and restart Home Assistant.

### Manual

Copy `custom_components/kblue` into the `custom_components` folder of your Home
Assistant configuration and restart.

## Configuration

**Settings → Devices & services → Add integration → Kblue**, then sign in with
the email and password of the Kblue MyHub app. If the password changes, Home
Assistant asks for the new one.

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
- Supported today: shutters, blinds, Kosmos thermostats and plant scenes. Relay
  (diverter), automation and hub-managed devices are not supported yet.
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
> "Kblue", "Kosmos" e "MyHub" sono marchi dei rispettivi proprietari e sono
> citati solo per indicare con quali dispositivi funziona l'integrazione.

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

Con HACS: **HACS** → menu (tre puntini) → **Archivi digitali personalizzati**,
aggiungi `https://github.com/Conte49/ha-kblue` come **Integrazione**, cerca
**Kblue**, scaricala e riavvia Home Assistant.

In alternativa copia `custom_components/kblue` nella cartella
`custom_components` della configurazione e riavvia.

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
- Supportati oggi: tapparelle, tende, termostati Kosmos e scenari. Relè,
  automazioni e dispositivi gestiti dall'hub non sono ancora supportati.
- I dispositivi aggiunti nell'app compaiono dopo aver ricaricato l'integrazione.
