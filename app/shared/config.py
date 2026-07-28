# External dependencies
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from functools import lru_cache


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # Cube settings
    SSAS_ADOMD_DLL_PATH: str = Field(
        ..., description="Path to Microsoft.AnalysisServices.AdomdClient.dll"
    )
    SSAS_SERVER: str = Field(..., description="SSAS server address, e.g. host:port")
    SSAS_MODEL: str = Field(..., description="SSAS model / initial catalog name")

    # Ryler settings
    DATABASE_SERVER: str = Field(..., description="Server that has the database")
    DATABASE_NAME: str = Field(..., description="Database containing the case threads")


@lru_cache
def get_settings():
    return Settings()  # type: ignore
