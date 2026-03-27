# Facebook Posting Dashboard

Dashboard Flask per gestire una lista di post Facebook salvati su Google Sheets, con pubblicazione manuale o automatica e rotazione automatica dei post gia condivisi.

## Funzioni principali

- dashboard web con login Basic Auth opzionale ma consigliato
- lista post letta da Google Sheets
- pubblicazione manuale su pagina Facebook
- pubblicazione automatica a orario configurabile
- reset automatico del ciclo quando tutti i post risultano condivisi
- cache locale per ridurre letture ripetute dal foglio
- scheduler in-app pensato per esecuzione con un solo worker Gunicorn

## Requisiti

- Python 3.12
- una pagina Facebook con token pagina valido
- un Google Service Account con accesso al foglio

## Configurazione

1. Copia `.env.example` in `.env`
2. Inserisci i valori reali per Facebook, Google Sheets e login dashboard
3. Usa `creds.example.json` come riferimento e crea il tuo `creds.json` reale
4. Copia `creds.json` nella root del progetto oppure usa un path assoluto nel `.env`

## Avvio locale

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
gunicorn --bind 127.0.0.1:8082 --workers 1 --timeout 120 wsgi:application
```

## Variabili principali

- `FB_PAGE_ACCESS_TOKEN`: token pagina Facebook
- `GOOGLE_CREDS_FILE`: path del file service account JSON
- `GOOGLE_SHEET_NAME`: nome del documento Google Sheets
- `ORA_PUBBLICAZIONE`: orario giornaliero formato `HH:MM`
- `AUTO_PUBLISH_ENABLED=1`: abilita autopublish
- `AUTO_RESET_PUBLISHED=1`: resetta i post a `ATTIVO` quando tutti risultano `CONDIVISO`
- `INAPP_SCHEDULER=1`: abilita lo scheduler interno
- `INAPP_SCHEDULER_INTERVAL=60`: intervallo di controllo in secondi

## Esempio credenziali Google

Nel repository trovi `creds.example.json` con la struttura attesa per un Google Service Account.

Non rinominare direttamente il file di esempio per usarlo in produzione: crea un vero `creds.json` con i valori reali scaricati da Google Cloud.

## Deploy

Vedi `DEPLOY_PRODUCTION.md` e i file sotto `deploy/`.

## Sicurezza

Il repository e gia ripulito da file sensibili e artefatti locali, ma prima di pubblicare verifica ancora di non includere:

- `.env`
- `creds.json`
- chiavi private Google reali
- token Facebook reali
- log e cache locali
