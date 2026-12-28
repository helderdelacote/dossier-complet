"""Réglages lus dans l'environnement ou dans le fichier .env."""

from datetime import date
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

DONNEES = Path(__file__).parent.parent / "donnees"


class Settings(BaseSettings):
    """Tout ce qui change d'une installation à l'autre."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore", env_ignore_empty=True)

    server_name: str = "dossier-complet"
    server_version: str = "0.1.0"
    # « simulation » : aucun appel dehors, aucune clé. Sinon, un nom de modèle Gemini.
    modele: str = "gemini-3.1-flash-lite"
    google_api_key: SecretStr | None = None
    base_sqlite: Path = Path("dossier-complet.db")
    # Fige la date pour une démonstration ou une évaluation reproductible.
    date_du_jour: date | None = None

    def aujourdhui(self) -> date:
        return self.date_du_jour or date.today()


@lru_cache
def get_settings() -> Settings:
    return Settings()
