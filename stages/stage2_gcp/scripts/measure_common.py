"""Sign-in helpers shared by the measurement scripts."""
import subprocess

from idp_users import USERS, admin, api_key, sign_in


def login() -> dict[str, str]:
    with admin() as c:
        key = api_key(c)
    return {u: sign_in(key, u)["idToken"] for u in USERS}


def caller() -> str:
    """My own Google identity, for Cloud Run IAM."""
    return subprocess.check_output(["gcloud", "auth", "print-identity-token"], text=True).strip()
