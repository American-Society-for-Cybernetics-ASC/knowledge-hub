from fastapi import FastAPI

from settings import SETTINGS


def get_client_config(app: FastAPI):
    return {
        "web": {
            "client_id": SETTINGS.google_oauth_client_id,
            "client_secret": SETTINGS.google_oauth_client_secret,
            "redirect_uris": [
                SETTINGS.backend_domain + app.url_path_for("google_oauth_callback")
            ],
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://accounts.google.com/o/oauth2/token",
            "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
        }
    }
