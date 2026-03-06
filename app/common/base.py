import json
import uuid
from datetime import datetime

from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.orm import DeclarativeBase, MappedColumn, mapped_column
from sqlalchemy.types import TypeDecorator


class Base(DeclarativeBase):
    """SQLAlchemy 공통 베이스 클래스"""
    pass


class JSONType(TypeDecorator):
    """오라클 CLOB을 이용한 JSON 저장 커스텀 타입"""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        """파이썬 객체 → DB 저장 시 JSON 직렬화"""
        if value is not None:
            return json.dumps(value, ensure_ascii=False)
        return value

    def process_result_value(self, value, dialect):
        """DB 조회 시 → 파이썬 객체로 역직렬화"""
        if value is not None:
            return json.loads(value)
        return value


def generate_uuid() -> str:
    """UUID 생성 함수"""
    return str(uuid.uuid4())


class TimestampMixin:
    """생성일시/수정일시 공통 컬럼 믹스인"""

    created_at: MappedColumn[datetime] = mapped_column(
        DateTime,
        server_default=func.current_timestamp(),
        nullable=False,
        comment="생성 일시",
    )
    updated_at: MappedColumn[datetime] = mapped_column(
        DateTime,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
        nullable=False,
        comment="최종 수정 일시",
    )
