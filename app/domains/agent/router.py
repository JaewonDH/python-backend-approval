from fastapi import APIRouter, Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_async_db
from app.domains.agent.schemas import (
    AgentCreate,
    AgentDetailResponse,
    AgentReapplyRequest,
    AgentResponse,
    AgentUpdate,
    DeleteRequest,
    ResourceAddRequest,
)
from app.domains.agent.service import agent_service
from app.domains.approval.repository import approval_repo
from app.domains.approval.schemas import ApprovalRequestResponse

router = APIRouter(prefix="/agents", tags=["에이전트 관리"])


@router.get("", response_model=list[AgentResponse], summary="공용 포탈 에이전트 목록")
async def get_portal_agents(db: AsyncSession = Depends(get_async_db)):
    """공용 포탈에 노출되는 에이전트 목록을 반환합니다. (DEV, DELETE_PENDING 상태)"""
    return await agent_service.get_portal_agents(db)


@router.get("/my", response_model=list[AgentResponse], summary="마이페이지 에이전트 목록")
async def get_my_agents(
    x_user_id: str = Header(..., description="요청자 사번/ID"),
    db: AsyncSession = Depends(get_async_db),
):
    """마이페이지에서 내가 참여한 모든 에이전트를 반환합니다. (모든 상태 포함)"""
    return await agent_service.get_my_agents(db, x_user_id)


@router.get("/{agent_id}", response_model=AgentDetailResponse, summary="에이전트 상세 조회")
async def get_agent_detail(
    agent_id: str,
    db: AsyncSession = Depends(get_async_db),
):
    """에이전트 상세 정보와 참여 개발자 목록을 반환합니다."""
    return await agent_service.get_agent_detail(db, agent_id)


@router.get(
    "/{agent_id}/history",
    response_model=list[ApprovalRequestResponse],
    summary="에이전트 승인 요청 이력",
)
async def get_agent_history(
    agent_id: str,
    db: AsyncSession = Depends(get_async_db),
):
    """에이전트의 모든 승인 요청 이력을 반환합니다."""
    return await approval_repo.get_history_by_agent_async(db, agent_id)


@router.post("", response_model=AgentDetailResponse, status_code=201, summary="신규 에이전트 신청")
async def create_agent(
    data: AgentCreate,
    x_user_id: str = Header(..., description="요청자 사번/ID"),
    db: AsyncSession = Depends(get_async_db),
):
    """신규 에이전트를 신청합니다. (승인 대기 상태로 생성)"""
    return await agent_service.create_agent(db, data, x_user_id)


@router.patch("/{agent_id}", response_model=AgentDetailResponse, summary="에이전트 정보 수정")
async def update_agent(
    agent_id: str,
    data: AgentUpdate,
    x_user_id: str = Header(..., description="요청자 사번/ID"),
    db: AsyncSession = Depends(get_async_db),
):
    """에이전트 정보를 수정합니다. (DEV 상태이며 심사 중이 아닌 경우만 가능)"""
    return await agent_service.update_agent_info(db, agent_id, data, x_user_id)


@router.post("/{agent_id}/cancel", response_model=AgentResponse, summary="에이전트 신청 취소")
async def cancel_agent(
    agent_id: str,
    x_user_id: str = Header(..., description="요청자 사번/ID"),
    db: AsyncSession = Depends(get_async_db),
):
    """승인 대기 중인 에이전트 신청을 취소합니다."""
    return await agent_service.cancel_agent(db, agent_id, x_user_id)


@router.post("/{agent_id}/reapply", response_model=AgentDetailResponse, summary="에이전트 재신청")
async def reapply_agent(
    agent_id: str,
    data: AgentReapplyRequest,
    x_user_id: str = Header(..., description="요청자 사번/ID"),
    db: AsyncSession = Depends(get_async_db),
):
    """반려되거나 취소된 에이전트를 보완하여 재신청합니다."""
    return await agent_service.reapply_agent(db, agent_id, data, x_user_id)


@router.post(
    "/{agent_id}/resources",
    response_model=AgentDetailResponse,
    summary="자원 추가 신청",
)
async def request_resource(
    agent_id: str,
    data: ResourceAddRequest,
    x_user_id: str = Header(..., description="요청자 사번/ID"),
    db: AsyncSession = Depends(get_async_db),
):
    """운영 중인 에이전트의 자원 추가를 신청합니다. (서비스 중단 없이 심사 진행)"""
    return await agent_service.request_resource(db, agent_id, data, x_user_id)


@router.post("/{agent_id}/delete-request", response_model=AgentDetailResponse, summary="에이전트 삭제 요청")
async def request_delete(
    agent_id: str,
    data: DeleteRequest,
    x_user_id: str = Header(..., description="요청자 사번/ID"),
    db: AsyncSession = Depends(get_async_db),
):
    """에이전트 삭제를 요청합니다. (관리자 승인 전까지 포탈 노출 유지)"""
    return await agent_service.request_delete(db, agent_id, data, x_user_id)


@router.post(
    "/{agent_id}/cancel-delete",
    response_model=AgentDetailResponse,
    summary="에이전트 삭제 요청 취소",
)
async def cancel_delete_request(
    agent_id: str,
    x_user_id: str = Header(..., description="요청자 사번/ID"),
    db: AsyncSession = Depends(get_async_db),
):
    """진행 중인 삭제 요청을 취소합니다."""
    return await agent_service.cancel_delete_request(db, agent_id, x_user_id)
