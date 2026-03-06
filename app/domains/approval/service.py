from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.agent.repository import agent_repo
from app.domains.approval.repository import approval_repo
from app.domains.approval.schemas import ApproveRequest, RejectRequest


class ApprovalService:
    """승인 관리 서비스 - 관리자 심사 처리"""

    async def get_admin_queue(
        self,
        db: AsyncSession,
        request_type: str | None = None,
        request_status: str = "WAIT",
    ):
        """관리자 심사 대기 목록 조회"""
        return await approval_repo.get_admin_queue_async(db, request_type, request_status)

    async def get_agent_history(self, db: AsyncSession, agent_id: str):
        """에이전트 승인 요청 이력 조회"""
        return await approval_repo.get_history_by_agent_async(db, agent_id)

    async def approve_request(
        self, db: AsyncSession, request_id: str, data: ApproveRequest
    ):
        """
        관리자 승인 처리 - 요청 유형별 에이전트 상태 전이
        - CREATE 승인 → PENDING → DEV
        - RESOURCE 승인 → DEV(RESOURCE_PENDING) → DEV (자원 업데이트)
        - DELETE 승인 → DELETE_PENDING → DELETED
        """
        request = await approval_repo.get_by_id_async(db, request_id)
        if not request:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="승인 요청을 찾을 수 없습니다.",
            )
        if request.request_status != "WAIT":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="대기 중인 요청만 처리할 수 있습니다.",
            )

        # 승인 요청 상태 업데이트
        await approval_repo.update_async(
            db,
            request,
            request_status="APPROVED",
            processed_by=data.processed_by,
            processed_at=datetime.now(),
        )

        # 에이전트 상태 전이
        agent = await agent_repo.get_by_id_async(db, request.agent_id)
        if not agent:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="에이전트를 찾을 수 없습니다.",
            )

        if request.request_type == "CREATE":
            # 신규 신청 승인 → 운영 전환
            await agent_repo.update_status_async(
                db, agent, "DEV", sub_status=None,
                current_resource=request.req_resource,
            )

        elif request.request_type == "RESOURCE":
            # 자원 추가 승인 → 자원 업데이트 후 서브 상태 초기화
            merged_resource = {
                **(agent.current_resource or {}),
                **(request.req_resource or {}),
            }
            await agent_repo.update_status_async(
                db, agent, "DEV", sub_status=None,
                current_resource=merged_resource,
            )

        elif request.request_type == "DELETE":
            # 삭제 승인 → 완전 비노출
            await agent_repo.update_status_async(
                db, agent, "DELETED", sub_status=None,
            )

        return request

    async def reject_request(
        self, db: AsyncSession, request_id: str, data: RejectRequest
    ):
        """
        관리자 반려 처리
        - CREATE 반려 → PENDING → REJECTED
        - RESOURCE 반려 → DEV(RESOURCE_PENDING) → DEV (서브 상태 초기화)
        - DELETE 반려 → DELETE_PENDING → DEV (삭제 요청 취소와 동일 효과)
        """
        request = await approval_repo.get_by_id_async(db, request_id)
        if not request:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="승인 요청을 찾을 수 없습니다.",
            )
        if request.request_status != "WAIT":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="대기 중인 요청만 처리할 수 있습니다.",
            )

        # 반려 처리
        await approval_repo.update_async(
            db,
            request,
            request_status="REJECTED",
            reject_reason=data.reject_reason,
            processed_by=data.processed_by,
            processed_at=datetime.now(),
        )

        # 에이전트 상태 전이
        agent = await agent_repo.get_by_id_async(db, request.agent_id)
        if not agent:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="에이전트를 찾을 수 없습니다.",
            )

        if request.request_type == "CREATE":
            await agent_repo.update_status_async(db, agent, "REJECTED")

        elif request.request_type == "RESOURCE":
            # 서브 상태만 초기화, 메인 상태(DEV) 유지
            await agent_repo.update_status_async(db, agent, "DEV", sub_status=None)

        elif request.request_type == "DELETE":
            # 삭제 반려 → 다시 운영 상태로 복귀
            await agent_repo.update_status_async(db, agent, "DEV", sub_status=None)

        return request


# 서비스 인스턴스
approval_service = ApprovalService()
