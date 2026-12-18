# Telegram Online Connection Monitor

A small Python service that maintains an authorized Telegram client connection and exposes a health endpoint for monitoring.

## Important limitations

- A persistent connection does **not guarantee** Telegram will display the account as "online" continuously. Telegram controls presence and privacy behavior.
- Render's free web services can sleep and restart. External pings may reduce idle sleeping, but do not guarantee uninterrupted uptime.
- Do not commit Telegram session strings, API hashes, login codes, or passwords. Anyone with the session string may be able to access the account.
- Use this only with your own account and in line with Telegram's terms.

## Deploy

1. Create a Render Web Service from this repository.
2. Select the Free instance plan.
3. Build command: `pip install -r requirements.txt`
4. Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
5. Add environment variables in Render:
   - `API_ID`
   - `API_HASH`
   - `SESSION_STRING`

Create the Telegram session on a trusted device using Telethon's `StringSession` flow. Never send the session string to anyone or paste it into this repository.

## Monitoring

After deployment, the service health endpoint is:

`https://YOUR-SERVICE.onrender.com/health`

An UptimeRobot HTTP(s) monitor can check this URL. A successful health response means the Telegram client is connected at that moment; it does not guarantee permanent presence or prevent platform restarts.
