# Deploy Produzione

Questa versione e pensata per essere pubblicata su GitHub senza segreti e poi deployata su un server Linux dietro Cloudflare Tunnel.

## Architettura

- Flask servito da Gunicorn
- un solo worker Gunicorn
- scheduler integrato nell'app Flask
- Google Sheets come sorgente dati
- token pagina Facebook configurato tramite `.env`

## File da non versionare

Non pubblicare su GitHub:

- `.env`
- `creds.json`
- `cache.json`
- `scheduler_state.json`
- `*.log`
- virtualenv locali

La `.gitignore` inclusa copre gia questi casi.

## Layout consigliato server

```bash
/opt/facebook-app
```

## Setup server

```bash
sudo groupadd --system facebook
sudo useradd --system --gid facebook --home-dir /opt/facebook-app --create-home --shell /usr/sbin/nologin facebook
sudo mkdir -p /opt/facebook-app
sudo chown -R facebook:facebook /opt/facebook-app
sudo chmod 750 /opt/facebook-app
```

```bash
cd /opt/facebook-app
sudo -u facebook -H python3.12 -m venv .venv
sudo -u facebook -H bash -lc 'cd /opt/facebook-app && source .venv/bin/activate && pip install --upgrade pip && pip install -r requirements.txt'
```

## File sensibili sul server

Creare manualmente:

- `/opt/facebook-app/.env`
- `/opt/facebook-app/creds.json`

Nel repository e incluso `creds.example.json` come esempio di struttura. Usa quel file solo come riferimento e genera il vero `creds.json` dal tuo Google Cloud Service Account.

Permessi consigliati:

```bash
sudo chown facebook:facebook /opt/facebook-app/.env /opt/facebook-app/creds.json
sudo chmod 600 /opt/facebook-app/.env /opt/facebook-app/creds.json
```

## Avvio manuale

```bash
cd /opt/facebook-app
sudo -u facebook -H bash -lc 'cd /opt/facebook-app && source .venv/bin/activate && gunicorn --bind 127.0.0.1:8082 --workers 1 --timeout 120 wsgi:application'
```

## Service systemd

File sorgente nel repository:

- `deploy/systemd/facebook-app.service`

Installazione:

```bash
sudo cp deploy/systemd/facebook-app.service /etc/systemd/system/facebook-app.service
sudo systemctl daemon-reload
sudo systemctl enable facebook-app
sudo systemctl start facebook-app
```

Controlli:

```bash
sudo systemctl status facebook-app
sudo journalctl -u facebook-app -f
curl http://127.0.0.1:8082/health
```

## Cloudflared

Config esempio `/etc/cloudflared/config.yml`:

```yaml
tunnel: facebook-app
credentials-file: /etc/cloudflared/facebook-app.json

ingress:
  - hostname: social.example.com
    service: http://127.0.0.1:8082
  - service: http_status:404
```

## Nota importante

Lo scheduler e integrato nell'app, quindi questa configurazione va usata con `workers=1`.
