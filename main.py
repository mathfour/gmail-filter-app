"""Main application script for Gmail Filter App."""
import sys
import os
import glob
from gmail_auth import get_gmail_service
from email_analyzer import EmailAnalyzer


def select_account():
    """Let user select an existing account or add a new one.

    Returns:
        tuple: (token_file, email_address, is_new)
    """
    # Find existing token files
    token_files = glob.glob('token_*.pickle')

    if token_files:
        print("\nExisting accounts found:")
        accounts = []
        for i, token_file in enumerate(token_files, 1):
            # Extract email from filename (token_email@example.com.pickle)
            email = token_file.replace('token_', '').replace('.pickle', '')
            accounts.append((token_file, email))
            print(f"{i}. {email}")

        print(f"{len(accounts) + 1}. Use a different account")

        try:
            choice = input(f"\nSelect an account (1-{len(accounts) + 1}): ").strip()
            choice_num = int(choice)

            if 1 <= choice_num <= len(accounts):
                token_file, email = accounts[choice_num - 1]
                return token_file, email, False
        except (ValueError, IndexError):
            pass

    # New account
    return None, None, True


def run_analysis(service, email):
    """Run email analysis for a given service.

    Args:
        service: Gmail API service
        email: Email address being analyzed
    """
    analyzer = EmailAnalyzer(service)

    print("\nHow many emails would you like to analyze?")
    print("(Note: More emails = longer processing time)")
    print("Recommended: 500-1000 for initial analysis")
    print("Enter 'all' to analyze ALL emails in your account")

    user_input = input("Number of emails (default 500, or 'all'): ").strip().lower()

    if user_input == 'all':
        print("\nFetching ALL emails (this may take a while)...")
        max_emails = None  # None means fetch all
        messages = analyzer.get_messages(max_results=max_emails)
    else:
        try:
            max_emails = int(user_input or "500")
        except ValueError:
            print("Invalid input, using default of 500")
            max_emails = 500

        print(f"\nFetching up to {max_emails} emails...")
        messages = analyzer.get_messages(max_results=max_emails)

    if not messages:
        print("No messages found.")
        return

    print(f"Fetched {len(messages)} messages")

    analysis = analyzer.analyze_emails(messages)

    analyzer.print_analysis(analysis)

    print("\n--- DELETION CANDIDATES ---")
    print("\nBased on the analysis, consider reviewing:")
    print(f"1. Old emails (>1 year): {len(analysis['old_emails'])} emails")
    print(f"2. Large emails: {len(analysis['large_emails'])} emails")
    print(f"3. Newsletters: {len(analysis['newsletters'])} emails")

    potential_savings = sum(e['size'] for e in analysis['old_emails'][:100])
    potential_savings += sum(e['size'] for e in analysis['large_emails'][:50])

    print(f"\nPotential space savings: {analyzer.format_size(potential_savings)}")

    print("\n" + "="*60)
    print("Analysis complete!")
    print("\nNext steps:")
    print("1. Review the senders with high email counts")
    print("2. Consider unsubscribing from unwanted newsletters")
    print("3. Delete old emails you no longer need")
    print("4. Archive or download large emails before deleting")
    print("\nNote: This tool provides analysis only.")
    print("Use Gmail's web interface to delete emails safely.")


def main():
    """Main application entry point."""
    while True:
        print("\nGmail Filter App")
        print("=" * 60)

        try:
            # Account selection
            token_file, email, is_new = select_account()

            if is_new:
                print("\nAuthenticating with Gmail...")
                service, email = get_gmail_service(force_new=True)
                print(f"Authentication successful! Connected to: {email}")

                # Save token with email in filename
                safe_email = email.replace('@', '_at_').replace('.', '_')
                token_file = f"token_{safe_email}.pickle"

                # Rename the default token.pickle to the email-specific one
                if os.path.exists('token.pickle'):
                    os.rename('token.pickle', token_file)
            else:
                print(f"\nUsing saved credentials for: {email}")
                service, email = get_gmail_service(token_file=token_file)
                print("Authentication successful!")

            # Run analysis
            run_analysis(service, email)

            # Ask if user wants to continue
            print("\n" + "="*60)
            print("\nWhat would you like to do?")
            print("1. Analyze another account")
            print("2. Run another analysis on this account")
            print("3. Exit")

            choice = input("\nEnter your choice (1-3): ").strip()

            if choice == '1':
                continue
            elif choice == '2':
                service, email = get_gmail_service(token_file=token_file)
                run_analysis(service, email)
            else:
                print("\nGoodbye!")
                break

        except FileNotFoundError as e:
            print(f"\nError: {e}")
            print("\nSetup instructions:")
            print("1. Go to https://console.cloud.google.com/")
            print("2. Create a new project")
            print("3. Enable the Gmail API")
            print("4. Create OAuth 2.0 credentials (Desktop app)")
            print("5. Download credentials as 'credentials.json'")
            print("6. Place credentials.json in the project root directory")
            sys.exit(1)

        except KeyboardInterrupt:
            print("\n\nInterrupted by user. Goodbye!")
            sys.exit(0)

        except Exception as e:
            print(f"\nAn error occurred: {e}")
            print("\nReturning to main menu...")
            continue


if __name__ == '__main__':
    main()
