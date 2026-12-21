"""Run locally once with an OAuth desktop client from your Google Cloud project.

This helper requires: pip install google-auth-oauthlib
Never commit or upload the generated credential file.
"""
import json
import os
from pathlib import Path
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
]

def main():
    client_file = Path("client_secret.json")
    if not client_file.exists():
        raise SystemExit("Place the OAuth Desktop client JSON at client_secret.json.")
    credentials = InstalledAppFlow.from_client_secrets_file(
        str(client_file), SCOPES
    ).run_local_server(port=0, access_type="offline", prompt="consent")
    if not credentials.refresh_token:
        raise SystemExit("No refresh token returned. Re-authorize with offline consent.")
    target = Path("google_token.private.json")
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({
            "GOOGLE_CLIENT_ID": credentials.client_id,
            "GOOGLE_CLIENT_SECRET": credentials.client_secret,
            "GOOGLE_REFRESH_TOKEN": credentials.refresh_token,
        }, f, indent=2)
    os.chmod(target, 0o600)
    print("Saved private Google credentials locally: google_token.private.json")

if __name__ == "__main__":
    main()
