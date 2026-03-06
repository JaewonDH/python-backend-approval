from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """애플리케이션 설정"""

    # 앱 기본 설정
    APP_NAME: str = "Agent Portal API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # 오라클 DB 접속 정보
    DB_HOST: str = "localhost"
    DB_PORT: int = 1521
    DB_SERVICE: str = "FREEPDB1"
    DB_USERNAME: str = "myuser"
    DB_PASSWORD: str = "mypassword"

    # DB 풀 설정
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_TIMEOUT: int = 30
    DB_POOL_RECYCLE: int = 3600

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )

    @property
    def SYNC_DATABASE_URL(self) -> str:
        """동기 DB 연결 URL"""
        return (
            f"oracle+oracledb://{self.DB_USERNAME}:{self.DB_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/?service_name={self.DB_SERVICE}"
        )

    @property
    def ASYNC_DATABASE_URL(self) -> str:
        """비동기 DB 연결 URL (oracledb 드라이버는 sync/async 모두 동일한 URL 포맷 사용)"""
        return (
            f"oracle+oracledb://{self.DB_USERNAME}:{self.DB_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/?service_name={self.DB_SERVICE}"
        )


# 전역 설정 인스턴스
settings = Settings()
