"""Run locally on a trusted terminal. Prints only the Render invitation digest."""
import getpass
import hashlib
import hmac
import sys
import warnings


def main():
    if not sys.stdin.isatty():
        sys.exit("Run in an interactive terminal.")
    warnings.simplefilter("error", getpass.GetPassWarning)
    secret = getpass.getpass("Paste a random 43–128 character password-manager invitation (hidden): ")
    if not secret.isascii() or not 43 <= len(secret) <= 128 or any(
        c.isspace() or not c.isprintable() for c in secret
    ):
        sys.exit("Use 43–128 random printable ASCII characters without spaces.")
    confirm = getpass.getpass("Repeat invitation (hidden): ")
    if not hmac.compare_digest(secret.encode(), confirm.encode()):
        sys.exit("Invitations do not match.")
    print("ALPHA_INVITE_SHA256=" + hashlib.sha256(secret.encode()).hexdigest())


if __name__ == "__main__":
    main()
