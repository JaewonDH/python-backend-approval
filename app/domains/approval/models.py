from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.base import Base, JSONType, generate_uuid


class ApprovalRequest(Base):
    """승인 요청 내역 및 히스토리 테이블 - Append-only 방식의 이력 관리"""

    __tablename__ = "APPROVAL_REQUESTS"
    __table_args__ = (
        Index("idx_approval_agent", "agent_id"),
        Index("idx_approval_status", "request_status", "request_type"),
        {"comment": "승인 심사 요청 내역 및 히스토리 보관 테이블"},
    )

    request_id: Mapped[str] = mapped_column(
        String(50),
        primary_key=True,
        default=generate_uuid,
        comment="요청 내역 고유 ID (UUID)",
    )
    agent_id: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("AGENTS.agent_id", ondelete="CASCADE"),
        nullable=False,
        comment="대상 에이전트 ID",
    )
    request_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="요청 유형 (CREATE:신규신청, RESOURCE:자원추가, DELETE:삭제요청)",
    )
    request_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="WAIT",
        comment="처리 상태 (WAIT:심사대기중, APPROVED:승인됨, REJECTED:반려됨, CANCELLED:사용자취소)",
    )
    request_payload: Mapped[dict | None] = mapped_column(
        JSONType,
        nullable=True,
        comment="신청/수정 당시의 에이전트 전체 데이터 스냅샷 (이력 조회 및 Diff 비교용)",
    )
    request_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="사용자가 입력한 요청 사유 (삭제/자원 신청 시)",
    )
    req_resource: Mapped[dict | None] = mapped_column(
        JSONType,
        nullable=True,
        comment="요청하는 추가 자원 스펙 (JSON)",
    )
    reject_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="관리자 반려 사유",
    )
    requested_by: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="요청자 ID",
    )
    requested_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        comment="요청 일시",
    )
    processed_by: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        comment="처리한 관리자 ID",
    )
    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
        comment="승인/반려 처리 일시 (대기중일 때는 NULL)",
    )

    # 관계 정의 (문자열 참조로 순환 임포트 방지)
    agent: Mapped["Agent"] = relationship(
        "Agent",
        back_populates="approval_requests",
    )
