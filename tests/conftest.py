"""
테스트 공통 픽스처 및 설정
- 실제 Oracle DB를 사용하여 테스트 데이터를 테스트 종료 후에도 보존
- 테스트 데이터는 롤백하지 않고 커밋하여 DB에 영구 저장됨
"""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.common.base import Base
from app.core.config import settings
from app.core.database import get_async_db
from app.main import app

# 모든 모델 임포트 (Base.metadata 등록을 위해 필수)
from app.domains.agent.models import Agent, AgentMember  # noqa: F401
from app.domains.approval.models import ApprovalRequest  # noqa: F401
from app.domains.code.models import Code, CodeGroup  # noqa: F401


@pytest.fixture(scope="session")
async def engine():
    """Oracle DB 엔진 생성 - 세션 단위로 공유 (테이블이 없으면 생성)
    NullPool: 커넥션 풀링 없이 매번 새 연결 사용 → 이벤트 루프 수명 문제 방지
    """
    _engine = create_async_engine(
        settings.ASYNC_DATABASE_URL,
        echo=False,
        poolclass=NullPool,
    )
    # 테이블별로 존재 여부를 확인하여 없는 것만 생성
    # Oracle은 CREATE TABLE IF NOT EXISTS를 지원하지 않으며,
    # 이미 존재하는 제약조건/인덱스가 있으면 ORA-02261/ORA-00955 발생 → 무시 처리
    def _create_missing_tables(sync_conn):
        from sqlalchemy import inspect as sa_inspect

        existing = {t.upper() for t in sa_inspect(sync_conn).get_table_names()}
        for table in Base.metadata.sorted_tables:
            if table.name.upper() not in existing:
                try:
                    table.create(sync_conn)
                except Exception as e:
                    err = str(e)
                    # ORA-02261: PK/UK 이미 존재, ORA-00955: 오브젝트 이름 충돌
                    if "ORA-02261" in err or "ORA-00955" in err:
                        pass  # 부분 생성된 카탈로그 항목 무시
                    else:
                        raise

    async with _engine.begin() as conn:
        await conn.run_sync(_create_missing_tables)

    # 기존 테이블에 누락된 컬럼 추가 (ORA-01430: 이미 존재하면 무시)
    async with _engine.begin() as conn:
        try:
            await conn.execute(text(
                "ALTER TABLE APPROVAL_REQUESTS ADD (request_payload CLOB NULL)"
            ))
        except Exception as e:
            if "ORA-01430" not in str(e) and "ORA-00955" not in str(e):
                raise

    yield _engine

    await _engine.dispose()


@pytest.fixture
async def db_session(engine):
    """DB 세션 - 테스트 종료 시 세션만 닫음 (커밋은 각 HTTP 요청마다 처리)"""
    _session_factory = async_sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    session = _session_factory()
    try:
        yield session
    finally:
        # 커밋은 override_get_async_db에서 요청마다 수행 → 여기선 세션만 닫음
        # 이벤트 루프 종료 후 Oracle proactor 접근 오류 방지
        await session.close()


@pytest.fixture
async def client(db_session: AsyncSession):
    """테스트용 HTTP 클라이언트 - 실제 get_async_db처럼 요청마다 커밋"""

    async def override_get_async_db():
        try:
            yield db_session
            # 실제 get_async_db와 동일하게 요청 완료 후 커밋
            # → 테스트 데이터가 테스트 종료 전(이벤트 루프 teardown 전)에 DB에 영구 저장됨
            await db_session.commit()
        except Exception:
            await db_session.rollback()
            raise

    app.dependency_overrides[get_async_db] = override_get_async_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as c:
        yield c

    app.dependency_overrides.clear()


# ─────────────────────────────────────────────
# 테스트 데이터 헬퍼 함수
# ─────────────────────────────────────────────

async def create_test_agent(
    client: AsyncClient,
    agent_name: str = "테스트 에이전트",
    user_id: str = "user001",
) -> dict:
    """테스트용 에이전트 신규 신청 헬퍼"""
    response = await client.post(
        "/api/v1/agents",
        json={
            "agent_name": agent_name,
            "description": "테스트 에이전트 설명입니다.",
            "members": [{"user_id": user_id, "role": "OWNER"}],
            "req_resource": {"cpu": "2", "memory": "4Gi"},
            "request_reason": "신규 신청 테스트",
        },
        headers={"x-user-id": user_id},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def approve_latest_request(client: AsyncClient, agent_id: str) -> dict:
    """에이전트의 최신 WAIT 요청을 승인하는 헬퍼"""
    queue_resp = await client.get("/api/v1/admin/approvals")
    requests = queue_resp.json()
    target = next(
        (r for r in requests if r["agent_id"] == agent_id and r["request_status"] == "WAIT"),
        None,
    )
    assert target is not None, f"agent_id={agent_id}의 대기 중인 요청이 없습니다."

    resp = await client.post(
        f"/api/v1/admin/approvals/{target['request_id']}/approve",
        json={"processed_by": "admin001"},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()
