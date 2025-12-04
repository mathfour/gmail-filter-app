# Gmail Filter App

A Python application to help you analyze and filter your Gmail messages to identify emails you might want to delete.

## Features

- Connect to Gmail using OAuth 2.0
- Analyze emails by sender, size, age, and other criteria
- Identify potential emails to delete (newsletters, old emails, large attachments)
- Generate reports on your email storage usage
- Safe deletion recommendations

## Setup

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Set up Google API credentials:**
   - Go to [Google Cloud Console](https://console.cloud.google.com/)
   - Create a new project
   - Enable the Gmail API
   - Create OAuth 2.0 credentials (Desktop app)
   - Download the credentials and save as `credentials.json` in the project root

3. **Run the application:**
   ```bash
   python main.py
   ```

## Usage

The app will:
1. Authenticate with your Gmail account
2. Analyze your emails
3. Show you statistics and suggestions for emails to delete
4. Allow you to review and confirm deletions

## Requirements

- Python 3.7+
- Gmail account
- Google Cloud Project with Gmail API enabled

## Security

- Your credentials are stored locally
- OAuth tokens are cached in `token.pickle`
- No email data is sent to external servers
- All processing happens locally

## License

MIT
