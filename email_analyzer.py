"""Email analysis and filtering module."""
from datetime import datetime, timedelta
from dateutil import parser
from collections import defaultdict
import base64
import re


class EmailAnalyzer:
    """Analyze and filter Gmail messages."""

    def __init__(self, service):
        """Initialize with Gmail service."""
        self.service = service

    def get_messages(self, max_results=500, query=''):
        """Fetch messages from Gmail.

        Args:
            max_results: Maximum number of messages to fetch (None for all)
            query: Gmail search query (optional)

        Returns:
            List of message objects
        """
        messages = []
        fetch_all = max_results is None
        page_size = 500  # Gmail API max per page

        try:
            response = self.service.users().messages().list(
                userId='me',
                maxResults=page_size,
                q=query
            ).execute()

            if 'messages' in response:
                messages.extend(response['messages'])

            # Continue fetching pages
            while 'nextPageToken' in response:
                # Check if we've reached the limit (if not fetching all)
                if not fetch_all and len(messages) >= max_results:
                    break

                page_token = response['nextPageToken']

                # Calculate how many more we need
                remaining = None
                if not fetch_all:
                    remaining = min(page_size, max_results - len(messages))
                else:
                    remaining = page_size

                response = self.service.users().messages().list(
                    userId='me',
                    maxResults=remaining,
                    pageToken=page_token,
                    q=query
                ).execute()

                if 'messages' in response:
                    messages.extend(response['messages'])

                # Progress update for large fetches
                if fetch_all and len(messages) % 1000 == 0:
                    print(f"Fetched {len(messages)} messages so far...")

        except Exception as e:
            print(f"Error fetching messages: {e}")

        # Return all messages if fetch_all, otherwise limit to max_results
        if fetch_all:
            return messages
        else:
            return messages[:max_results]

    def get_message_details(self, message_id):
        """Get full details of a message.

        Args:
            message_id: Gmail message ID

        Returns:
            Message details dict
        """
        try:
            message = self.service.users().messages().get(
                userId='me',
                id=message_id,
                format='full'
            ).execute()
            return message
        except Exception as e:
            print(f"Error fetching message {message_id}: {e}")
            return None

    def analyze_emails(self, messages):
        """Analyze a list of messages.

        Args:
            messages: List of message IDs

        Returns:
            Dict with analysis results
        """
        analysis = {
            'by_sender': defaultdict(lambda: {'count': 0, 'size': 0, 'ids': []}),
            'by_age': defaultdict(int),
            'large_emails': [],
            'old_emails': [],
            'newsletters': [],
            'total_size': 0,
            'total_count': len(messages)
        }

        print(f"Analyzing {len(messages)} emails...")

        for i, msg in enumerate(messages):
            if i % 50 == 0:
                print(f"Progress: {i}/{len(messages)}")

            details = self.get_message_details(msg['id'])
            if not details:
                continue

            headers = {h['name']: h['value'] for h in details['payload']['headers']}
            sender = headers.get('From', 'Unknown')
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
                    'size': size
                })

            if self._is_newsletter(sender, subject):
                analysis['newsletters'].append({
                    'id': msg['id'],
                    'from': sender,
                    'subject': subject
                })

        analysis['large_emails'].sort(key=lambda x: x['size'], reverse=True)
        analysis['old_emails'].sort(key=lambda x: x['age_days'], reverse=True)

        return analysis

    def _is_newsletter(self, sender, subject):
        """Detect if email is likely a newsletter.

        Args:
            sender: Email sender
            subject: Email subject

        Returns:
            True if likely a newsletter
        """
        newsletter_keywords = [
            'newsletter', 'digest', 'weekly', 'daily', 'unsubscribe',
            'subscription', 'noreply', 'no-reply', 'news@', 'info@'
        ]

        sender_lower = sender.lower()
        subject_lower = subject.lower()

        return any(keyword in sender_lower or keyword in subject_lower
                   for keyword in newsletter_keywords)

    def format_size(self, size_bytes):
        """Format byte size to human readable.

        Args:
            size_bytes: Size in bytes

        Returns:
            Formatted string
        """
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.2f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.2f} TB"

    def print_analysis(self, analysis):
        """Print analysis results.

        Args:
            analysis: Analysis dict from analyze_emails
        """
        print("\n" + "="*60)
        print("EMAIL ANALYSIS REPORT")
        print("="*60)

        print(f"\nTotal emails analyzed: {analysis['total_count']}")
        print(f"Total size: {self.format_size(analysis['total_size'])}")

        print("\n--- AGE DISTRIBUTION ---")
        for age_range, count in sorted(analysis['by_age'].items()):
            print(f"{age_range}: {count} emails")

        print("\n--- TOP 10 SENDERS BY EMAIL COUNT ---")
        sorted_senders = sorted(
            analysis['by_sender'].items(),
            key=lambda x: x[1]['count'],
            reverse=True
        )[:10]

        for sender, data in sorted_senders:
            print(f"{data['count']} emails - {self.format_size(data['size'])} - {sender}")

        print(f"\n--- LARGE EMAILS (>{self.format_size(5*1024*1024)}) ---")
        print(f"Found {len(analysis['large_emails'])} large emails")
        for email in analysis['large_emails'][:10]:
            print(f"  {self.format_size(email['size'])} - {email['subject'][:50]}")

        print(f"\n--- OLD EMAILS (>1 year) ---")
        print(f"Found {len(analysis['old_emails'])} old emails")
        for email in analysis['old_emails'][:10]:
            print(f"  {email['age_days']} days - {email['subject'][:50]}")

        print(f"\n--- NEWSLETTERS ---")
        print(f"Found {len(analysis['newsletters'])} potential newsletters")
        newsletter_senders = defaultdict(int)
        for email in analysis['newsletters']:
            newsletter_senders[email['from']] += 1

        for sender, count in sorted(newsletter_senders.items(),
                                    key=lambda x: x[1], reverse=True)[:10]:
            print(f"  {count} emails - {sender}")

        print("\n" + "="*60)
