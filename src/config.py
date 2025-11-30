"""Configuration loader for AppGen."""

import os
from pathlib import Path
from dataclasses import dataclass
import yaml


@dataclass
class ModelsConfig:
    code_gen: str
    journey_gen: str
    judge: str
    fast: str
    image_gen: str = "imagen-4.0-generate-001"


@dataclass
class GenerationConfig:
    max_iterations: int


@dataclass
class ServerConfig:
    host: str
    port: int


@dataclass
class StorageConfig:
    database: str
    chroma: str
    generated: str


@dataclass
class Config:
    models: ModelsConfig
    generation: GenerationConfig
    server: ServerConfig
    storage: StorageConfig

    @classmethod
    def load(cls, path: str = None) -> "Config":
        """Load configuration from YAML file."""
        if path is None:
            # Look for config.yaml in project root
            path = Path(__file__).parent.parent / "config.yaml"

        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)

        return cls(
            models=ModelsConfig(**data["models"]),
            generation=GenerationConfig(**data["generation"]),
            server=ServerConfig(**data["server"]),
            storage=StorageConfig(**data["storage"]),
        )


# Global config instance
_config: Config = None


def get_config() -> Config:
    """Get the global configuration instance."""
    global _config
    if _config is None:
        _config = Config.load()
    return _config
