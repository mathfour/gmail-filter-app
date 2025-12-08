"""Flask web application for Gmail Filter App."""
import os
import json
import threading
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from gmail_auth import get_gmail_service, create_flow, get_gmail_service_from_credentials
from email_analyzer import EmailAnalyzer
import glob

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY') or os.urandom(24)
app.config['SESSION_TYPE'] = 'filesystem'

# Global progress tracker
progress_data = {}

# Excluded senders file
EXCLUDED_SENDERS_FILE = 'excluded_senders.json'

def load_excluded_senders():
    """Load excluded senders from file."""
    if os.path.exists(EXCLUDED_SENDERS_FILE):
        with open(EXCLUDED_SENDERS_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_excluded_senders(excluded):
    """Save excluded senders to file."""
    with open(EXCLUDED_SENDERS_FILE, 'w') as f:
        json.dump(excluded, f, indent=2)


@app.route('/')
def index():
    """Main page - account selection."""
    # Get list of saved accounts
    token_files = glob.glob('token_*.pickle')
    accounts = []
    for token_file in token_files:
        safe_email = token_file.replace('token_', '').replace('.pickle', '')
        # Convert safe email format back to actual email
        email = safe_email.replace('_at_', '@').replace('_', '.')
        accounts.append({'email': email, 'token_file': token_file})

    return render_template('index.html', accounts=accounts)


@app.route('/select_account', methods=['POST'])
def select_account():
    """Select or add an account."""
    data = request.json
    account_type = data.get('type')

    if account_type == 'existing':
        email = data.get('email')
        token_file = data.get('token_file')
        session['email'] = email
        session['token_file'] = token_file
        return jsonify({'success': True, 'redirect': '/analyze'})
    else:
        # New account - need to authenticate
        return jsonify({'success': True, 'redirect': '/auth'})


@app.route('/auth')
def auth():
    """Start OAuth authentication flow."""
    try:
        # Create OAuth flow with redirect to oauth2callback
        flow = create_flow(redirect_uri=url_for('oauth2callback', _external=True))

        # Generate authorization URL
        authorization_url, state = flow.authorization_url(
            access_type='offline',
            include_granted_scopes='true',
            prompt='consent'
        )

        # Store state in session for validation
        session['state'] = state

        # Redirect user to Google's OAuth page
        return redirect(authorization_url)
    except Exception as e:
        return render_template('error.html', error=str(e))


@app.route('/oauth2callback')
def oauth2callback():
    """Handle OAuth callback from Google."""
    try:
        # Verify state to prevent CSRF
        state = session.get('state')
        if not state:
            return render_template('error.html', error='Invalid session state')

        # Create flow with same redirect URI
        flow = create_flow(redirect_uri=url_for('oauth2callback', _external=True))
        flow.state = state

        # Exchange authorization code for credentials
        authorization_response = request.url
        flow.fetch_token(authorization_response=authorization_response)

        # Get credentials
        creds = flow.credentials

        # Create temporary token file to get email
        temp_token = 'token_temp.pickle'
        service, email = get_gmail_service_from_credentials(creds, temp_token)

        # Save token with email-specific filename
        safe_email = email.replace('@', '_at_').replace('.', '_')
        token_file = f"token_{safe_email}.pickle"

        # Rename temp file to proper name
        if os.path.exists(temp_token):
            if os.path.exists(token_file):
                os.remove(token_file)
            os.rename(temp_token, token_file)

        session['email'] = email
        session['token_file'] = token_file

        return redirect(url_for('analyze'))
    except Exception as e:
        return render_template('error.html', error=str(e))


@app.route('/analyze')
def analyze():
    """Analysis page."""
    email = session.get('email', 'Unknown')
    return render_template('analyze.html', email=email)


def run_analysis_thread(session_id, token_file, max_emails):
    """Run analysis in background thread."""
    try:
        progress_data[session_id] = {'status': 'fetching', 'message': 'Authenticating...', 'progress': 0}

        service, email = get_gmail_service(token_file=token_file)

        # Load excluded senders for this user
        excluded_senders = load_excluded_senders()
        user_excluded = excluded_senders.get(session_id, [])

        progress_data[session_id] = {'status': 'fetching', 'message': 'Fetching emails...', 'progress': 0}

        analyzer = EmailAnalyzer(service)

        # Custom fetch with progress
        messages = []
        page_size = 500
        fetch_all = max_emails is None

        try:
            response = service.users().messages().list(userId='me', maxResults=page_size).execute()
            if 'messages' in response:
                messages.extend(response['messages'])
                progress_data[session_id] = {
                    'status': 'fetching',
                    'message': f'Fetched {len(messages)} messages...',
                    'progress': 0
                }

            while 'nextPageToken' in response:
                if not fetch_all and len(messages) >= max_emails:
                    break

                page_token = response['nextPageToken']
                remaining = page_size if fetch_all else min(page_size, max_emails - len(messages))

                response = service.users().messages().list(
                    userId='me',
                    maxResults=remaining,
                    pageToken=page_token
                ).execute()

                if 'messages' in response:
                    messages.extend(response['messages'])
                    if len(messages) % 1000 == 0 or not fetch_all:
                        progress_data[session_id] = {
                            'status': 'fetching',
                            'message': f'Fetched {len(messages)} messages so far...',
                            'progress': 0
                        }
        except Exception as e:
            progress_data[session_id] = {'status': 'error', 'error': str(e)}
            return

        if not fetch_all:
            messages = messages[:max_emails]

        if not messages:
            progress_data[session_id] = {'status': 'error', 'error': 'No messages found'}
            return

        progress_data[session_id] = {
            'status': 'analyzing',
            'message': f'Fetched {len(messages)} messages. Starting analysis...',
            'progress': 0,
            'total': len(messages)
        }

        # Analyze with progress
        analysis = {
            'by_sender': {},
            'by_age': {},
            'large_emails': [],
            'old_emails': [],
            'newsletters': [],
            'total_size': 0,
            'total_count': len(messages)
        }

        from collections import defaultdict
        from dateutil import parser
        from datetime import datetime

        analysis['by_sender'] = defaultdict(lambda: {'count': 0, 'size': 0, 'ids': []})
        analysis['by_age'] = defaultdict(int)

        for i, msg in enumerate(messages):
            if i % 50 == 0:
                progress_data[session_id] = {
                    'status': 'analyzing',
                    'message': f'Progress: {i}/{len(messages)}',
                    'progress': i,
                    'total': len(messages)
                }

            details = analyzer.get_message_details(msg['id'])
            if not details:
                continue

            headers = {h['name']: h['value'] for h in details['payload']['headers']}
            sender = headers.get('From', 'Unknown')

            # Skip excluded senders
            if sender in user_excluded:
                continue

            subject = headers.get('Subject', 'No Subject')
            date_str = headers.get('Date', '')

            size = int(details.get('sizeEstimate', 0))
            analysis['total_size'] += size

            analysis['by_sender'][sender]['count'] += 1
            analysis['by_sender'][sender]['size'] += size
            analysis['by_sender'][sender]['ids'].append(msg['id'])

            if date_str:
                try:
                    date = parser.parse(date_str)
                    age_days = (datetime.now(date.tzinfo) - date).days

                    if age_days > 365:
                        analysis['by_age']['1+ years'] += 1
                        analysis['old_emails'].append({
                            'id': msg['id'],
                            'from': sender,
                            'subject': subject,
                            'age_days': age_days,
                            'size': size
                        })
                    elif age_days > 180:
                        analysis['by_age']['6-12 months'] += 1
                    elif age_days > 90:
                        analysis['by_age']['3-6 months'] += 1
                    else:
                        analysis['by_age']['0-3 months'] += 1
                except:
                    pass

            if size > 5 * 1024 * 1024:
                analysis['large_emails'].append({
                    'id': msg['id'],
                    'from': sender,
                    'subject': subject,
                    'size': size,
                    'date': date_str
                })

            newsletter_keywords = [
                'newsletter', 'digest', 'weekly', 'daily', 'unsubscribe',
                'subscription', 'noreply', 'no-reply', 'news@', 'info@'
            ]
            sender_lower = sender.lower()
            subject_lower = subject.lower()
            if any(keyword in sender_lower or keyword in subject_lower for keyword in newsletter_keywords):
                analysis['newsletters'].append({
                    'id': msg['id'],
                    'from': sender,
                    'subject': subject
                })

        analysis['large_emails'].sort(key=lambda x: x['size'], reverse=True)
        analysis['old_emails'].sort(key=lambda x: x['age_days'], reverse=True)

        # Helper function to format size
        def format_size(size_bytes):
            for unit in ['B', 'KB', 'MB', 'GB']:
                if size_bytes < 1024.0:
                    return f"{size_bytes:.2f} {unit}"
                size_bytes /= 1024.0
            return f"{size_bytes:.2f} TB"

        # Format the results for JSON
        result = {
            'success': True,
            'total_count': analysis['total_count'],
            'total_size': format_size(analysis['total_size']),
            'total_size_bytes': analysis['total_size'],
            'age_distribution': dict(analysis['by_age']),
            'top_senders': [
                {
                    'sender': sender,
                    'count': data['count'],
                    'size': format_size(data['size'])
                }
                for sender, data in sorted(
                    analysis['by_sender'].items(),
                    key=lambda x: x[1]['count'],
                    reverse=True
                )[:10]
            ],
            'large_emails': [
                {
                    'from': email['from'],
                    'subject': email['subject'][:50],
                    'size': format_size(email['size']),
                    'date': email['date']
                }
                for email in analysis['large_emails'][:10]
            ],
            'old_emails': [
                {
                    'from': email['from'],
                    'subject': email['subject'][:50],
                    'age_days': email['age_days']
                }
                for email in analysis['old_emails'][:10]
            ],
            'newsletters': len(analysis['newsletters']),
            'newsletter_senders': [
                {'sender': sender, 'count': count}
                for sender, count in sorted(
                    {email['from']: analysis['newsletters'].count(email)
                     for email in analysis['newsletters']}.items(),
                    key=lambda x: x[1],
                    reverse=True
                )[:10]
            ],
            'deletion_candidates': {
                'old_emails_count': len(analysis['old_emails']),
                'large_emails_count': len(analysis['large_emails']),
                'newsletters_count': len(analysis['newsletters'])
            }
        }

        # Store result and mark as complete
        progress_data[session_id] = {'status': 'complete', 'result': result}

    except Exception as e:
        progress_data[session_id] = {'status': 'error', 'error': str(e)}


@app.route('/run_analysis', methods=['POST'])
def run_analysis():
    """Start email analysis in background thread."""
    try:
        data = request.json
        max_emails = data.get('max_emails')

        # Convert 'all' to None
        if max_emails == 'all':
            max_emails = None
        else:
            max_emails = int(max_emails)

        token_file = session.get('token_file', 'token.pickle')
        session_id = session.get('email', 'default')

        # Start analysis in background thread
        thread = threading.Thread(target=run_analysis_thread, args=(session_id, token_file, max_emails))
        thread.daemon = True
        thread.start()

        return jsonify({'success': True, 'session_id': session_id})

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@app.route('/progress/<session_id>')
def get_progress(session_id):
    """Get progress of ongoing analysis."""
    if session_id in progress_data:
        return jsonify(progress_data[session_id])
    return jsonify({'status': 'not_found'})


@app.route('/excluded_senders', methods=['GET'])
def get_excluded_senders():
    """Get excluded senders for current user."""
    email = session.get('email', 'default')
    excluded_senders = load_excluded_senders()
    return jsonify({'excluded': excluded_senders.get(email, [])})


@app.route('/excluded_senders', methods=['POST'])
def add_excluded_sender():
    """Add a sender to exclusion list."""
    try:
        data = request.json
        sender = data.get('sender')
        email = session.get('email', 'default')

        excluded_senders = load_excluded_senders()
        if email not in excluded_senders:
            excluded_senders[email] = []

        if sender not in excluded_senders[email]:
            excluded_senders[email].append(sender)
            save_excluded_senders(excluded_senders)

        return jsonify({'success': True, 'excluded': excluded_senders[email]})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@app.route('/excluded_senders/<path:sender>', methods=['DELETE'])
def remove_excluded_sender(sender):
    """Remove a sender from exclusion list."""
    try:
        email = session.get('email', 'default')
        excluded_senders = load_excluded_senders()

        if email in excluded_senders and sender in excluded_senders[email]:
            excluded_senders[email].remove(sender)
            save_excluded_senders(excluded_senders)

        return jsonify({'success': True, 'excluded': excluded_senders.get(email, [])})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@app.route('/privacy')
def privacy():
    """Privacy policy page."""
    return render_template('privacy.html')


@app.route('/logout')
def logout():
    """Clear session and return to home."""
    session.clear()
    return redirect(url_for('index'))


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5001))
    debug = os.environ.get('DEBUG', 'False').lower() == 'true'
    app.run(host='0.0.0.0', port=port, debug=debug)
