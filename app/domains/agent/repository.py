from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session, selectinload

from app.common.base import generate_uuid
from app.domains.agent.models import Agent, AgentMember


class AgentRepository:
    """에이전트 저장소 - 동기/비동기 모두 지원"""

    # ─── 동기 메서드 ───────────────────────────────────────
    def get_by_id_sync(self, db: Session, agent_id: str) -> Agent | None:
        """ID로 에이전트 조회 (동기)"""
        return db.get(Agent, agent_id)

    def get_all_active_sync(self, db: Session) -> list[Agent]:
        """공용 포탈 노출 대상 에이전트 조회 (동기) - DEV, DELETE_PENDING 상태"""
        stmt = select(Agent).where(Agent.status.in_(["DEV", "DELETE_PENDING"]))
        return list(db.scalars(stmt).all())

    def create_sync(self, db: Session, **kwargs) -> Agent:
        """에이전트 생성 (동기)"""
        agent = Agent(agent_id=generate_uuid(), **kwargs)
        db.add(agent)
        db.flush()
        return agent

    def update_status_sync(self, db: Session, agent: Agent, status: str, sub_status: str | None = None) -> Agent:
        """에이전트 상태 변경 (동기)"""
        agent.status = status
        agent.sub_status = sub_status
        db.flush()
        return agent

    # ─── 비동기 메서드 ─────────────────────────────────────
    async def get_by_id_async(self, db: AsyncSession, agent_id: str) -> Agent | None:
        """ID로 에이전트 조회 (비동기)"""
        return await db.get(Agent, agent_id)

    async def get_with_members_async(self, db: AsyncSession, agent_id: str) -> Agent | None:
        """멤버 포함 에이전트 상세 조회 (비동기)"""
        stmt = (
            select(Agent)
            .where(Agent.agent_id == agent_id)
            .options(selectinload(Agent.members))
        )
        result = await db.scalars(stmt)
        return result.first()

    async def get_all_active_async(self, db: AsyncSession) -> list[Agent]:
        """공용 포탈 노출 대상 에이전트 조회 (비동기) - DEV, DELETE_PENDING 상태"""
        stmt = (
            select(Agent)
            .where(Agent.status.in_(["DEV", "DELETE_PENDING"]))
            .order_by(Agent.created_at.desc())
        )
        result = await db.scalars(stmt)
        return list(result.all())

    async def get_my_agents_async(self, db: AsyncSession, user_id: str) -> list[Agent]:
        """마이페이지 - 내 에이전트 전체 조회 (비동기)"""
        stmt = (
            select(Agent)
            .join(AgentMember, Agent.agent_id == AgentMember.agent_id)
            .where(AgentMember.user_id == user_id)
            .order_by(Agent.updated_at.desc())
        )
        result = await db.scalars(stmt)
        return list(result.all())

    async def create_async(self, db: AsyncSession, **kwargs) -> Agent:
        """에이전트 생성 (비동기)"""
        agent = Agent(agent_id=generate_uuid(), **kwargs)
        db.add(agent)
        await db.flush()
        return agent

    async def update_async(self, db: AsyncSession, agent: Agent, **kwargs) -> Agent:
        """에이전트 정보 수정 (비동기)"""
        for key, value in kwargs.items():
            setattr(agent, key, value)
        await db.flush()
        # server_default/onupdate 컬럼(updated_at 등) 반영을 위해 refresh
        await db.refresh(agent)
        return agent

    async def update_status_async(
        self,
        db: AsyncSession,
        agent: Agent,
        status: str,
        sub_status: str | None = None,
        current_resource: dict | None = ...,  # type: ignore
    ) -> Agent:
        """에이전트 상태 변경 (비동기)"""
        agent.status = status
        agent.sub_status = sub_status
        # current_resource가 명시적으로 전달된 경우에만 업데이트
        if current_resource is not ...:
            agent.current_resource = current_resource
        await db.flush()
        # server_default/onupdate 컬럼(updated_at 등) 반영을 위해 refresh
        await db.refresh(agent)
        return agent


class AgentMemberRepository:
    """에이전트 멤버 저장소"""

    async def replace_members_async(
        self,
        db: AsyncSession,
        agent_id: str,
        members: list[dict],
    ) -> None:
        """에이전트 멤버 전체 교체 (비동기)"""
        # 기존 멤버 삭제
        stmt = select(AgentMember).where(AgentMember.agent_id == agent_id)
        result = await db.scalars(stmt)
        for member in result.all():
            await db.delete(member)
        await db.flush()

        # 새 멤버 추가
        from datetime import datetime

        for m in members:
            db.add(
                AgentMember(
                    agent_id=agent_id,
                    user_id=m["user_id"],
                    role=m.get("role", "MEMBER"),
                    created_at=datetime.now(),
                )
            )
        await db.flush()

    async def add_member_async(
        self,
        db: AsyncSession,
        agent_id: str,
        user_id: str,
        role: str = "MEMBER",
    ) -> AgentMember:
        """멤버 추가 (비동기)"""
        from datetime import datetime

        member = AgentMember(
            agent_id=agent_id,
            user_id=user_id,
            role=role,
            created_at=datetime.now(),
        )
        db.add(member)
        await db.flush()
        return member


# 저장소 인스턴스
agent_repo = AgentRepository()
agent_member_repo = AgentMemberRepository()
