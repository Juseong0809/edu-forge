from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # OpenAI
    openai_api_key: str = ""
    openai_model: str = "gpt-4o"

    # Semantic Scholar
    s2_api_key: str = ""

    # Server
    host: str = "0.0.0.0"
    port: int = 8000

    # Paths
    upload_dir: Path = Path("uploads")
    output_dir: Path = Path("outputs")
    knowledge_base_dir: Path = Path("knowledge_base")

    # Processing
    max_validation_retries: int = 3
    validation_threshold: float = 0.85
    marker_use_llm: bool = False

    def ensure_dirs(self) -> None:
        
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.knowledge_base_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()
