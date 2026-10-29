from fastapi import APIRouter, FastAPI, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
import google_auth_oauthlib.flow  # type: ignore
import google.oauth2.credentials
import googleapiclient.discovery

from database import with_transaction
from database.model import GoogleOauthGrant
from settings import SETTINGS
from utils.google_oauth import get_client_config


oauth_router = APIRouter(prefix="/oauth", tags=["oauth"])


SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/userinfo.email",
    "openid"
]


@oauth_router.get("/google_begin", response_class=RedirectResponse)
def google_oauth_begin(request: Request, response: Response):
    app: FastAPI = request.app

    client_config = get_client_config(app)
    flow = google_auth_oauthlib.flow.Flow.from_client_config(
        client_config,
        scopes=SCOPES,
        redirect_uri=SETTINGS.backend_domain
        + app.url_path_for("google_oauth_callback"),
    )
    authorization_url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent"
    )

    response.set_cookie(
        key="google_oauth_state",
        value=state,
        httponly=True,
        secure=True,
    )
    response.set_cookie(
        key="google_oauth_code_verifier",
        value=flow.code_verifier,
        httponly=True,
        secure=True,
    )

    return authorization_url


@oauth_router.get("/google_callback")
def google_oauth_callback(request: Request):
    state = request.cookies.get("google_oauth_state")
    code_verifier = request.cookies.get("google_oauth_code_verifier")

    app: FastAPI = request.app
    client_config = get_client_config(app)

    flow = google_auth_oauthlib.flow.Flow.from_client_config(
        client_config,
        scopes=SCOPES,
        state=state,
        redirect_uri=SETTINGS.backend_domain
        + app.url_path_for("google_oauth_callback"),
        code_verifier=code_verifier,
    )
    flow.fetch_token(authorization_response=str(request.url))

    credentials = flow.credentials
    credentials = google.oauth2.credentials.Credentials(
        refresh_token=credentials.refresh_token,
        scopes=credentials.scopes,
        token=credentials.token,
        client_id=SETTINGS.google_oauth_client_id,
        client_secret=SETTINGS.google_oauth_client_secret,
        token_uri="https://oauth2.googleapis.com/token",
    )

    service = googleapiclient.discovery.build('oauth2', 'v2', credentials=credentials)
    user_info = service.userinfo().get().execute()
    google_username = user_info['email']

    session = flow.authorized_session()
    google_username = session.get("https://www.googleapis.com/userinfo/v2/me").json()["email"]

    with with_transaction() as session:
        grant = GoogleOauthGrant(
            google_username=google_username,
            refresh_token=credentials.refresh_token,
            token=credentials.token,
            scopes=credentials.scopes
        )
        session.add(grant)

    content = (
"""
Success. You can close this tab now.
<script>
    window.close();
</script>
"""
    )
    return HTMLResponse(content=content)