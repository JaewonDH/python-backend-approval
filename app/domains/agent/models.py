from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.base import Base, JSONType, TimestampMixin, generate_uuid


class Agent(Base, TimestampMixin):
    """에이전트 마스터 테이블 - 에이전트 기본 정보 및 현재 상태 관리"""

    __tablename__ = "AGENTS"
    __table_args__ = {"comment": "에이전트 기본 정보 마스터 테이블"}

    agent_id: Mapped[str] = mapped_column(
        String(50),
        primary_key=True,
        default=generate_uuid,
        comment="에이전트 고유 ID (UUID)",
    )
    agent_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="에이전트 이름",
    )
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="에이전트 상세 설명",
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PENDING",
        comment=(
            "메인 상태 (PENDING:승인대기중, DEV:운영중, REJECTED:반려됨, "
            "CANCELLED:신청취소, DELETE_PENDING:삭제대기중, DELETED:삭제완료)"
        ),
    )
    sub_status: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
        comment="서브 상태 (RESOURCE_PENDING:자원심사중) - DEV 상태에서 무중단 자원 심사 시 사용",
    )
    current_resource: Mapped[dict | None] = mapped_column(
        JSONType,
        nullable=True,
        comment="현재 승인되어 사용 중인 자원 스펙 (JSON)",
    )
    created_by: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="최초 신청자 사번/ID",
    )

    # 관계 정의 (문자열 참조로 순환 임포트 방지)
    members: Mapped[list["AgentMember"]] = relationship(
        "AgentMember",
        back_populates="agent",
        cascade="all, delete-orphan",
    )
    approval_requests: Mapped[list["ApprovalRequest"]] = relationship(
        "ApprovalRequest",
        back_populates="agent",
        order_by="ApprovalRequest.requested_at.desc()",
    )


class AgentMember(Base):
    """에이전트 참여 개발자 테이블 - 에이전트 멤버 권한 관리"""

    __tablename__ = "AGENT_MEMBERS"
    __table_args__ = {"comment": "에이전트 참여 개발자 다대다 매핑 테이블"}
    # 복합 PK (agent_id, user_id)가 이미 유일성을 보장하므로 별도 UniqueConstraint 불필요

    agent_id: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("AGENTS.agent_id", ondelete="CASCADE"),
        primary_key=True,
        comment="에이전트 고유 ID",
    )
    user_id: Mapped[str] = mapped_column(
        String(50),
        primary_key=True,
        comment="참여 개발자 사번/ID",
    )
    role: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="MEMBER",
        comment="권한 (OWNER: 대표, MEMBER: 일반 참여자)",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.current_timestamp(),
        nullable=False,
        comment="참여 일시",
    )

    # 관계 정의
    agent: Mapped["Agent"] = relationship(
        "Agent",
        back_populates="members",
    )
