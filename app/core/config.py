from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_USER: str
    DATABASE_PASSWORD: str
    DATABASE_HOST: str
    DATABASE_PORT: int
    DATABASE_NAME: str
    GEMINI_API_KEY: str
    EMBEDDING_MODEL: str
    EMBEDDING_DIMENSIONS: int
    LLM_MODEL: str
    REDIS_URL: str = "redis://localhost:6379/0"
    ADMIN_API_KEY: str

    @property
    def SQL_ALCHEMY_URL(self) -> str:
        return f"postgresql+asyncpg://{self.DATABASE_USER}:{self.DATABASE_PASSWORD}@{self.DATABASE_HOST}:{self.DATABASE_PORT}/{self.DATABASE_NAME}"

    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()
