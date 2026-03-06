from datetime import datetime

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.common.base import generate_uuid
from app.domains.approval.models import ApprovalRequest


class ApprovalRequestRepository:
    """승인 요청 저장소 - 동기/비동기 모두 지원"""

    # ─── 동기 메서드 ───────────────────────────────────────
    def get_by_id_sync(self, db: Session, request_id: str) -> ApprovalRequest | None:
        """ID로 승인 요청 조회 (동기)"""
        return db.get(ApprovalRequest, request_id)

    def get_pending_by_agent_and_type_sync(
        self, db: Session, agent_id: str, request_type: str
    ) -> ApprovalRequest | None:
        """특정 에이전트의 대기 중인 요청 조회 (동기)"""
        stmt = select(ApprovalRequest).where(
            and_(
                ApprovalRequest.agent_id == agent_id,
                ApprovalRequest.request_type == request_type,
                ApprovalRequest.request_status == "WAIT",
            )
        )
        return db.scalars(stmt).first()

    def create_sync(self, db: Session, **kwargs) -> ApprovalRequest:
        """승인 요청 생성 (동기)"""
        request = ApprovalRequest(
            request_id=generate_uuid(),
            requested_at=datetime.now(),
            **kwargs,
        )
        db.add(request)
        db.flush()
        return request

    # ─── 비동기 메서드 ─────────────────────────────────────
    async def get_by_id_async(
        self, db: AsyncSession, request_id: str
    ) -> ApprovalRequest | None:
        """ID로 승인 요청 조회 (비동기)"""
        return await db.get(ApprovalRequest, request_id)

    async def get_pending_by_agent_and_type_async(
        self, db: AsyncSession, agent_id: str, request_type: str
    ) -> ApprovalRequest | None:
        """특정 에이전트의 대기 중인 요청 조회 (비동기)"""
        stmt = select(ApprovalRequest).where(
            and_(
                ApprovalRequest.agent_id == agent_id,
                ApprovalRequest.request_type == request_type,
                ApprovalRequest.request_status == "WAIT",
            )
        )
        result = await db.scalars(stmt)
        return result.first()

    async def get_history_by_agent_async(
        self, db: AsyncSession, agent_id: str
    ) -> list[ApprovalRequest]:
        """에이전트별 요청 이력 전체 조회 (비동기)"""
        stmt = (
            select(ApprovalRequest)
            .where(ApprovalRequest.agent_id == agent_id)
            .order_by(ApprovalRequest.requested_at.desc())
        )
        result = await db.scalars(stmt)
        return list(result.all())

    async def get_admin_queue_async(
        self,
        db: AsyncSession,
        request_type: str | None = None,
        request_status: str = "WAIT",
    ) -> list[ApprovalRequest]:
        """관리자 심사 대기 목록 조회 (비동기)"""
        conditions = [ApprovalRequest.request_status == request_status]
        if request_type:
            conditions.append(ApprovalRequest.request_type == request_type)

        stmt = (
            select(ApprovalRequest)
            .where(and_(*conditions))
            .order_by(ApprovalRequest.requested_at.asc())
        )
        result = await db.scalars(stmt)
        return list(result.all())

    async def create_async(self, db: AsyncSession, **kwargs) -> ApprovalRequest:
        """승인 요청 생성 (비동기)"""
        request = ApprovalRequest(
            request_id=generate_uuid(),
            requested_at=datetime.now(),
            **kwargs,
        )
        db.add(request)
        await db.flush()
        return request

    async def update_async(
        self, db: AsyncSession, request: ApprovalRequest, **kwargs
    ) -> ApprovalRequest:
        """승인 요청 상태 업데이트 (비동기)"""
        for key, value in kwargs.items():
            setattr(request, key, value)
        await db.flush()
        return request


# 저장소 인스턴스
approval_repo = ApprovalRequestRepository()
