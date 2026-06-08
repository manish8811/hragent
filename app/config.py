from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "HRagent"
    company_name: str = "Acme Inc."
    database_url: str = "sqlite:///./data/hragent.db"

    google_client_secrets: str = "./secrets/google_client_secret.json"
    google_token_file: str = "./secrets/google_token.json"
    google_calendar_id: str = "primary"
    gmail_label: str = "INBOX"

    # Sign-in (Google OIDC, separate from the Gmail/Calendar OAuth client).
    google_oidc_client_id: str = ""
    google_oidc_client_secret: str = ""
    google_oidc_redirect_uri: str = "http://localhost:8000/auth/callback"

    # Comma-separated list of emails permitted to sign in.
    admin_allowlist: str = ""

    # Signs the session cookie. Replace before deploying.
    session_secret: str = "change-me-dev-secret"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def allowlisted_emails(self) -> set[str]:
        return {e.strip().lower() for e in self.admin_allowlist.split(",") if e.strip()}


settings = Settings()
