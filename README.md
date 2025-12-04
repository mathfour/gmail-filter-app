# Bon's Gmail Analyzer App

A web application to help you analyze your Gmail messages and identify emails you might want to delete. Features a beautiful pink-themed UI with real-time progress tracking.

## Features

- **Web Interface**: Easy-to-use Flask-based web UI
- **Multi-Account Support**: Analyze multiple Gmail accounts
- **Real-time Progress**: Live updates during email fetching and analysis
- **Smart Analysis**: Identify old emails, large emails, and newsletters
- **Sender Exclusion**: Exclude specific senders from future analyses
- **Copy to Clipboard**: Easy copying of email addresses and subjects
- **Persistent Preferences**: Your exclusions are saved between sessions

## Local Setup

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Set up Google API credentials:**
   - Go to [Google Cloud Console](https://console.cloud.google.com/)
   - Create a new project
   - Enable the Gmail API
   - Create OAuth 2.0 credentials (Web application type for deployment, or Desktop app for local)
   - Download the credentials and save as `credentials.json` in the project root

3. **Run locally:**
   ```bash
   ./run_web.sh
   # Or: python app.py
   ```

   Open your browser to `http://localhost:5001`

## Deploy to Heroku

### Prerequisites
- [Heroku CLI](https://devcenter.heroku.com/articles/heroku-cli) installed
- Git installed
- Heroku account (free tier works)

### Deployment Steps

1. **Login to Heroku:**
   ```bash
   heroku login
   ```

2. **Create a new Heroku app:**
   ```bash
   heroku create your-app-name
   # Or let Heroku generate a name:
   # heroku create
   ```

3. **Set environment variables:**
   ```bash
   # Generate a secret key
   python -c "import secrets; print(secrets.token_hex(32))"

   # Set it on Heroku
   heroku config:set SECRET_KEY="your-generated-secret-key"
   ```

4. **Update Google OAuth credentials:**
   - Go to [Google Cloud Console](https://console.cloud.google.com/)
   - Edit your OAuth 2.0 Client
   - Add authorized redirect URI: `https://your-app-name.herokuapp.com/`
   - If using Desktop app credentials, change to Web application type
   - Download the updated `credentials.json`

5. **Add credentials.json to your repo:**
   ```bash
   # Make sure credentials.json is in your project root
   git add credentials.json
   git commit -m "Add credentials for deployment"
   ```

6. **Deploy to Heroku:**
   ```bash
   git push heroku master
   ```

7. **Open your app:**
   ```bash
   heroku open
   ```

### Important Security Notes for Deployment

- **SECRET_KEY**: Always set a strong secret key via environment variable
- **credentials.json**: Your OAuth client credentials need to be in the repo for Heroku deployment
- **User tokens**: Are stored per-session on the server (isolated per user)
- **Session cleanup**: Consider adding periodic cleanup of old token files and sessions
- **HTTPS**: Heroku provides HTTPS automatically
- **OAuth Redirect**: Make sure to add your Heroku app URL to authorized redirect URIs

### Monitoring and Logs

```bash
# View logs
heroku logs --tail

# Check dyno status
heroku ps

# Restart app
heroku restart
```

## Requirements

- Python 3.13+
- Gmail account
- Google Cloud Project with Gmail API enabled

## Security

- **Local Mode**: Tokens stored locally in `token_*.pickle` files
- **Deployed Mode**: Tokens stored on server, isolated per user session
- OAuth 2.0 authentication with Google
- No email content is permanently stored
- All analysis happens in real-time

## Usage

1. Visit the app (locally or on Heroku)
2. Select an existing account or add a new one
3. Authenticate with your Gmail account
4. Choose how many emails to analyze (or analyze all)
5. View detailed analysis with statistics
6. Exclude senders you don't want to see in future analyses
7. Copy email addresses/subjects to search in Gmail

## License

MIT
