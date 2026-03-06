from datetime import datetime

from pydantic import BaseModel, Field


class ApprovalRequestResponse(BaseModel):
    """승인 요청 내역 응답 스키마"""

    request_id: str
    agent_id: str
    request_type: str
    request_status: str
    request_payload: dict | None
    request_reason: str | None
    req_resource: dict | None
    reject_reason: str | None
    requested_by: str
    requested_at: datetime
    processed_by: str | None
    processed_at: datetime | None

    model_config = {"from_attributes": True}


class ApproveRequest(BaseModel):
    """관리자 승인 처리 스키마"""

    processed_by: str = Field(..., description="처리 관리자 ID")


class RejectRequest(BaseModel):
    """관리자 반려 처리 스키마"""

    processed_by: str = Field(..., description="처리 관리자 ID")
    reject_reason: str = Field(..., description="반려 사유 (필수)")


class AdminRequestListFilter(BaseModel):
    """관리자 심사 대기 목록 필터"""

    request_type: str | None = Field(
        None,
        description="요청 유형 필터 (CREATE, RESOURCE, DELETE)",
    )
    request_status: str | None = Field(
        None,
        description="처리 상태 필터 (WAIT, APPROVED, REJECTED, CANCELLED)",
    )
