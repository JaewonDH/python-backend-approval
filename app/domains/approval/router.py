from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_async_db
from app.domains.approval.schemas import (
    ApprovalRequestResponse,
    ApproveRequest,
    RejectRequest,
)
from app.domains.approval.service import approval_service

router = APIRouter(prefix="/admin/approvals", tags=["관리자 - 승인 심사"])


@router.get(
    "",
    response_model=list[ApprovalRequestResponse],
    summary="관리자 심사 대기 목록 조회",
)
async def get_admin_queue(
    request_type: str | None = None,
    request_status: str = "WAIT",
    db: AsyncSession = Depends(get_async_db),
):
    """
    관리자 심사 대기 목록을 반환합니다.
    - request_type: CREATE, RESOURCE, DELETE (미입력 시 전체)
    - request_status: WAIT(기본값), APPROVED, REJECTED, CANCELLED
    """
    return await approval_service.get_admin_queue(db, request_type, request_status)


@router.post(
    "/{request_id}/approve",
    response_model=ApprovalRequestResponse,
    summary="승인 처리",
)
async def approve_request(
    request_id: str,
    data: ApproveRequest,
    db: AsyncSession = Depends(get_async_db),
):
    """
    승인 요청을 승인 처리합니다.
    - CREATE 승인 → 에이전트 DEV(운영) 전환
    - RESOURCE 승인 → 자원 업데이트 후 심사 배너 제거
    - DELETE 승인 → 에이전트 포탈 완전 비노출
    """
    return await approval_service.approve_request(db, request_id, data)


@router.post(
    "/{request_id}/reject",
    response_model=ApprovalRequestResponse,
    summary="반려 처리",
)
async def reject_request(
    request_id: str,
    data: RejectRequest,
    db: AsyncSession = Depends(get_async_db),
):
    """
    승인 요청을 반려 처리합니다.
    - CREATE 반려 → 에이전트 REJECTED 전환 (마이페이지에서 재신청 가능)
    - RESOURCE 반려 → 에이전트 DEV 유지, 자원 심사 배너 제거
    - DELETE 반려 → 에이전트 DEV 복귀
    """
    return await approval_service.reject_request(db, request_id, data)
