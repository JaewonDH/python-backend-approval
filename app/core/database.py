from collections.abc import AsyncGenerator, Generator

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

# ─────────────────────────────────────────────
# Lazy 초기화 - 모듈 임포트 시 즉시 연결하지 않고 첫 사용 시 생성
# 테스트 환경에서 Oracle 없이도 모듈 임포트 가능
# ─────────────────────────────────────────────
_sync_engine = None
_async_engine = None
_SyncSessionLocal = None
_AsyncSessionLocal = None


def _get_sync_engine():
    global _sync_engine, _SyncSessionLocal
    if _sync_engine is None:
        _sync_engine = create_engine(
            settings.SYNC_DATABASE_URL,
            pool_size=settings.DB_POOL_SIZE,
            max_overflow=settings.DB_MAX_OVERFLOW,
            pool_timeout=settings.DB_POOL_TIMEOUT,
            pool_recycle=settings.DB_POOL_RECYCLE,
            echo=settings.DEBUG,
        )
        _SyncSessionLocal = sessionmaker(
            bind=_sync_engine,
            autocommit=False,
            autoflush=False,
        )
    return _sync_engine, _SyncSessionLocal


def _get_async_engine():
    global _async_engine, _AsyncSessionLocal
    if _async_engine is None:
        _async_engine = create_async_engine(
            settings.ASYNC_DATABASE_URL,
            pool_size=settings.DB_POOL_SIZE,
            max_overflow=settings.DB_MAX_OVERFLOW,
            pool_timeout=settings.DB_POOL_TIMEOUT,
            pool_recycle=settings.DB_POOL_RECYCLE,
            echo=settings.DEBUG,
        )
        _AsyncSessionLocal = async_sessionmaker(
            bind=_async_engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )
    return _async_engine, _AsyncSessionLocal


# ─────────────────────────────────────────────
# 외부 접근용 프로퍼티 (init_db.py 등에서 직접 엔진 접근 시 사용)
# ─────────────────────────────────────────────
@property
def sync_engine():
    engine, _ = _get_sync_engine()
    return engine


@property
def async_engine():
    engine, _ = _get_async_engine()
    return engine


# ─────────────────────────────────────────────
# FastAPI 의존성 주입용 세션 제공 함수
# ─────────────────────────────────────────────
def get_sync_db() -> Generator[Session, None, None]:
    """동기 DB 세션 제공 (FastAPI Depends 사용)"""
    _, session_factory = _get_sync_engine()
    with session_factory() as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise


async def get_async_db() -> AsyncGenerator[AsyncSession, None]:
    """비동기 DB 세션 제공 (FastAPI Depends 사용)"""
    _, session_factory = _get_async_engine()
    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
