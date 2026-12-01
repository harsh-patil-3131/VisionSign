"""Application settings, loaded from environment variables / .env (pydantic-settings)."""
import os
from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]  # backend/


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "VisionSign API"
    environment: str = "development"  # development | production | test
    app_timezone: str = "Asia/Kolkata"  # used for streaks, daily quests and the weekly leaderboard

    # Database: SQLite for development/testing, PostgreSQL for production (report §4.1)
    database_url: str = "sqlite:///./visionsign.db"

    # Authentication (report §4.7: access tokens valid for 24 hours, refresh tokens stored in DB)
    jwt_secret: str = "dev-only-secret-change-me-0123456789abcdef"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 24 * 60
    refresh_token_expire_days: int = 14
    email_token_expire_hours: int = 24
    reset_token_expire_minutes: int = 60

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    frontend_url: str = "http://localhost:5173"

    # Recognition provider: ollama | lstm | mock  (see app/vision/__init__.py)
    vision_provider: str = "ollama"
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_vision_model: str = "llava"
    ollama_text_model: str = "llama3.2"
    ollama_timeout_seconds: float = 120.0

    # Translation pipeline constants (report §4.5.1 / Chapter 5)
    smoother_window: int = 5  # N
    smoother_min_votes: int = 3  # k
    smoother_min_confidence: float = 0.60  # tau
    sequence_cooldown_seconds: float = 3.0  # delta
    auto_translate_length: int = 4  # L
    max_sequence_length: int = 30
    practice_max_frames: int = 15  # frames per practice check before giving up
    max_frame_bytes: int = 1_500_000
    # Live keypoint input (browser MediaPipe, ~30 FPS): predictions run on every Nth keypoint frame and use a
    # longer smoothing window, because predictions arrive ~15x/s instead of 2-5x/s.
    keypoint_predict_every: int = 2
    keypoint_smoother_window: int = 10
    keypoint_smoother_min_votes: int = 7
    keypoint_practice_max_predictions: int = 90  # ~6 s at 15 predictions/s
    vision_max_image_side: int = 512

    # Privacy: camera frames are NOT retained unless explicitly enabled (report §4.7 / §7.8)
    retain_frames: bool = False
    frames_dir: str = "./data/frames"

    # Stage 2 LSTM provider
    lstm_model_path: str = "./models/sign_lstm.onnx"
    lstm_labels_path: str = "./models/labels.json"
    lstm_sequence_length: int = 30
    lstm_feature_size: int = 1662
    mediapipe_holistic_model: str = "./models/holistic_landmarker.task"  # only for mediapipe >= 1.0
    dataset_dir: str = "../ml/data"  # training sequences recorded in the browser (admin > Training data)

    # VisionSign 2.0 media (videos / animations / images), served at /media
    media_dir: str = "./media"
    max_video_mb: int = 50
    max_image_mb: int = 5
    max_animation_kb: int = 512
    max_import_kb: int = 2048

    # Email (verification + password reset). Without SMTP the links are written to the server log.
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str = "VisionSign <no-reply@visionsign.local>"
    smtp_starttls: bool = True

    @model_validator(mode="after")
    def _resolve_paths(self) -> "Settings":
        """Relative file paths (SQLite DB, models, frames) are relative to the backend folder, not the CWD."""
        if self.database_url.startswith("sqlite:///./"):
            self.database_url = "sqlite:///" + (BASE_DIR / self.database_url[len("sqlite:///./") :]).as_posix()
        for name in ("lstm_model_path", "lstm_labels_path", "frames_dir", "mediapipe_holistic_model", "media_dir", "dataset_dir"):
            value = getattr(self, name)
            if not os.path.isabs(value):
                setattr(self, name, str((BASE_DIR / value).resolve()))
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
