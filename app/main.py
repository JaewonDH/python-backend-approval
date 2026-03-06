from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import settings
from app.core.database import _get_async_engine, _get_sync_engine
from app.domains.agent.router import router as agent_router
from app.domains.approval.router import router as approval_router
from app.domains.code.router import router as code_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """애플리케이션 생애주기 관리 - 시작/종료 시 리소스 처리"""
    yield
    # 종료 시 생성된 엔진이 있으면 정리
    async_engine, _ = _get_async_engine()
    sync_engine, _ = _get_sync_engine()
    await async_engine.dispose()
    sync_engine.dispose()


def create_app() -> FastAPI:
    """FastAPI 애플리케이션 팩토리"""
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="에이전트 포탈 생애주기 관리 시스템 API",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    # 라우터 등록
    app.include_router(agent_router, prefix="/api/v1")
    app.include_router(approval_router, prefix="/api/v1")
    app.include_router(code_router, prefix="/api/v1")

    return app


app = create_app()
