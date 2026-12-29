import argparse
import os
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

from connectors.google_drive import DRIVE_SCOPE


def main():
    parser = argparse.ArgumentParser(description="Authorize a local read-only Drive connection.")
    parser.add_argument("--credentials", type=Path, default=Path("credentials.json"))
    parser.add_argument("--token", type=Path, default=Path("token.json"))
    options = parser.parse_args()

    if options.token.exists():
        parser.error("The token file already exists. Reuse it or choose a new --token path.")

    flow = InstalledAppFlow.from_client_secrets_file(
        str(options.credentials), scopes=[DRIVE_SCOPE], autogenerate_code_verifier=True
    )
    credentials = flow.run_local_server(host="127.0.0.1", port=0)
    descriptor = os.open(options.token, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as target:
        target.write(credentials.to_json())
    print("Saved local read-only OAuth token.")


if __name__ == "__main__":
    main()
