from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    database_url: str = "postgresql+psycopg://jobhunter:jobhunter@127.0.0.1:5433/jobhunter"

    france_travail_client_id: SecretStr | None = None
    france_travail_client_secret: SecretStr | None = None
    france_travail_token_url: str = (
        "https://entreprise.francetravail.fr/connexion/oauth2/access_token?realm=%2Fpartenaire"
    )
    france_travail_api_url: str = "https://api.francetravail.io/partenaire/offresdemploi/v2"

    prim_api_key: SecretStr | None = None
    prim_journeys_url: str = "https://prim.iledefrance-mobilites.fr/marketplace/v2/navitia/journeys"
    commute_origin_insee: str = "92044"  # Levallois-Perret (centre de la commune)
    commute_daily_budget: int = 300  # appels PRIM max par exécution (quota gratuit : 1 000/jour)

    # Dédoublonnage approché (cahier §6.2)
    dedup_title_similarity: float = 0.6
    dedup_description_similarity: float = 0.5
    dedup_window_days: int = 14


settings = Settings()
