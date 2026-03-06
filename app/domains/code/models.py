from sqlalchemy import Boolean, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.base import Base, TimestampMixin, generate_uuid


class CodeGroup(Base, TimestampMixin):
    """코드 그룹 테이블 - 상태, 유형 등 코드 분류 관리"""

    __tablename__ = "CODE_GROUPS"
    __table_args__ = {"comment": "코드 그룹 테이블"}

    group_id: Mapped[str] = mapped_column(
        String(50),
        primary_key=True,
        default=generate_uuid,
        comment="코드 그룹 고유 ID",
    )
    group_code: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        comment="코드 그룹 식별자 (예: AGENT_STATUS, REQUEST_TYPE)",
    )
    group_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="코드 그룹 이름",
    )
    description: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
        comment="코드 그룹 설명",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="활성 여부",
    )

    # 관계 정의
    codes: Mapped[list["Code"]] = relationship(
        "Code",
        back_populates="group",
        order_by="Code.sort_order",
    )


class Code(Base, TimestampMixin):
    """코드 항목 테이블 - 개별 코드 값 관리"""

    __tablename__ = "CODES"
    __table_args__ = {"comment": "코드 항목 테이블"}

    code_id: Mapped[str] = mapped_column(
        String(50),
        primary_key=True,
        default=generate_uuid,
        comment="코드 항목 고유 ID",
    )
    group_id: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("CODE_GROUPS.group_id"),
        nullable=False,
        comment="소속 코드 그룹 ID",
    )
    code_value: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="코드 값 (예: PENDING, DEV, APPROVED)",
    )
    code_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="코드 표시 이름 (예: 승인대기중, 운영중)",
    )
    description: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
        comment="코드 설명",
    )
    sort_order: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        comment="정렬 순서",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="활성 여부",
    )

    # 관계 정의
    group: Mapped["CodeGroup"] = relationship(
        "CodeGroup",
        back_populates="codes",
    )
