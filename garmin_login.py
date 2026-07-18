"""One-time Garmin Connect login.

Prompts for your Garmin email and password, logs in (handling MFA if your
account has it), and saves OAuth tokens to ~/.garminconnect. The MCP server
reuses these tokens, so your password is never stored anywhere.

Tokens last about a year — just re-run this script if they expire.
"""

import getpass
import os

from garminconnect import Garmin

TOKEN_STORE = os.environ.get("GARMINTOKENS", "~/.garminconnect")


def main() -> None:
    email = input("Garmin Connect email: ").strip()
    password = getpass.getpass("Garmin Connect password: ")

    garmin = Garmin(email=email, password=password, return_on_mfa=True)
    result1, result2 = garmin.login()

    if result1 == "needs_mfa":
        mfa_code = input("MFA one-time code: ").strip()
        garmin.resume_login(result2, mfa_code)

    garmin.client.dump(os.path.expanduser(TOKEN_STORE))
    print(f"\nLogin successful. Tokens saved to {os.path.expanduser(TOKEN_STORE)}")
    print("You can now use the Garmin MCP server in Claude Desktop.")


if __name__ == "__main__":
    main()
