"""Gmail authentication module."""
import os.path
import pickle
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from flask import url_for

SCOPES = ['https://www.googleapis.com/auth/gmail.readonly',
          'https://www.googleapis.com/auth/gmail.modify']


def create_flow(redirect_uri=None):
    """Create OAuth flow for web-based authentication.

    Args:
        redirect_uri: The redirect URI for OAuth callback

    Returns:
        Flow object configured for web authentication
    """
    if not os.path.exists('credentials.json'):
        raise FileNotFoundError(
            "credentials.json not found. Please download it from "
            "Google Cloud Console and place it in the project root."
        )

    flow = Flow.from_client_secrets_file(
        'credentials.json',
        scopes=SCOPES,
        redirect_uri=redirect_uri
    )
    return flow


def get_gmail_service(token_file='token.pickle', force_new=False):
    """Authenticate and return Gmail API service.

    Args:
        token_file: Path to the token file for this account
        force_new: If True, force new authentication even if token exists

    Returns:
        Gmail API service object and email address
    """
    creds = None

    if os.path.exists(token_file) and not force_new:
        with open(token_file, 'rb') as token:
            creds = pickle.load(token)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            # Save refreshed credentials
            with open(token_file, 'wb') as token:
                pickle.dump(creds, token)
        else:
            # For web deployment, we can't use run_local_server
            # This will be handled by the Flask routes
            raise ValueError("Authentication required - please use web OAuth flow")

    service = build('gmail', 'v1', credentials=creds)

    # Get the email address
    try:
        profile = service.users().getProfile(userId='me').execute()
        email = profile.get('emailAddress', 'Unknown')
    except:
        email = 'Unknown'

    return service, email


def get_gmail_service_from_credentials(creds, token_file='token.pickle'):
    """Create Gmail service from existing credentials.

    Args:
        creds: OAuth credentials object
        token_file: Path to save the token file

    Returns:
        Gmail API service object and email address
    """
    # Save credentials
    with open(token_file, 'wb') as token:
        pickle.dump(creds, token)

    service = build('gmail', 'v1', credentials=creds)

    # Get the email address
    try:
        profile = service.users().getProfile(userId='me').execute()
        email = profile.get('emailAddress', 'Unknown')
    except:
        email = 'Unknown'

    return service, email
