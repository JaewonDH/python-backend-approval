from datetime import datetime

from pydantic import BaseModel, Field


# ─────────────────────────────────────────────
# 에이전트 멤버 스키마
# ─────────────────────────────────────────────
class AgentMemberBase(BaseModel):
    user_id: str = Field(..., max_length=50, description="참여 개발자 사번/ID")
    role: str = Field("MEMBER", description="권한 (OWNER: 대표, MEMBER: 일반 참여자)")


class AgentMemberResponse(AgentMemberBase):
    agent_id: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ─────────────────────────────────────────────
# 에이전트 스키마
# ─────────────────────────────────────────────
class AgentCreate(BaseModel):
    """신규 에이전트 신청 요청 스키마"""

    agent_name: str = Field(..., max_length=100, description="에이전트 이름")
    description: str = Field(..., description="에이전트 상세 설명")
    members: list[AgentMemberBase] = Field(
        default_factory=list,
        description="참여 개발자 목록 (OWNER 1명 필수)",
    )
    req_resource: dict | None = Field(None, description="신청할 자원 스펙 (JSON)")
    request_reason: str | None = Field(None, description="신청 사유")


class AgentUpdate(BaseModel):
    """에이전트 정보 수정 스키마"""

    agent_name: str | None = Field(None, max_length=100)
    description: str | None = None
    members: list[AgentMemberBase] | None = None


class AgentReapplyRequest(BaseModel):
    """재신청 요청 스키마 (반려/취소 후 보완하여 재신청)"""

    agent_name: str = Field(..., max_length=100, description="에이전트 이름")
    description: str = Field(..., description="에이전트 상세 설명")
    members: list[AgentMemberBase] = Field(
        default_factory=list,
        description="참여 개발자 목록",
    )
    req_resource: dict | None = Field(None, description="신청할 자원 스펙")
    request_reason: str | None = Field(None, description="재신청 사유 및 보완 내용")


class ResourceAddRequest(BaseModel):
    """자원 추가 신청 스키마"""

    req_resource: dict = Field(..., description="추가 신청할 자원 스펙 (JSON)")
    request_reason: str = Field(..., description="자원 추가 사유")


class DeleteRequest(BaseModel):
    """에이전트 삭제 요청 스키마"""

    request_reason: str = Field(..., description="삭제 사유 (필수)")


class AgentResponse(BaseModel):
    """에이전트 응답 스키마"""

    agent_id: str
    agent_name: str
    description: str
    status: str
    sub_status: str | None
    current_resource: dict | None
    created_by: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AgentDetailResponse(AgentResponse):
    """에이전트 상세 응답 스키마 (멤버 포함)"""

    members: list[AgentMemberResponse] = []
