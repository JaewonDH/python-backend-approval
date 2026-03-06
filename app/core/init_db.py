"""
DB 테이블 생성 및 초기 코드 데이터 삽입 스크립트
실행: python -m app.core.init_db
"""

import uuid
from datetime import datetime

from sqlalchemy import text

from app.common.base import Base
from app.core.database import _get_sync_engine

# 모든 모델 임포트 (테이블 생성을 위해 필요)
from app.domains.agent.models import Agent, AgentMember  # noqa: F401
from app.domains.approval.models import ApprovalRequest  # noqa: F401
from app.domains.code.models import Code, CodeGroup


def create_tables():
    """모든 테이블 생성 및 누락 컬럼 추가"""
    print("테이블 생성 중...")
    engine, _ = _get_sync_engine()
    Base.metadata.create_all(bind=engine)

    # 기존 테이블에 누락된 컬럼 추가 (ORA-01430: 이미 존재하면 무시)
    with engine.connect() as conn:
        try:
            conn.execute(text(
                "ALTER TABLE APPROVAL_REQUESTS ADD (request_payload CLOB NULL)"
            ))
            conn.commit()
            print("APPROVAL_REQUESTS.request_payload 컬럼 추가 완료")
        except Exception as e:
            if "ORA-01430" in str(e) or "ORA-00955" in str(e):
                print("APPROVAL_REQUESTS.request_payload 컬럼이 이미 존재합니다.")
            else:
                raise

    print("테이블 생성 완료")


def insert_initial_codes():
    """초기 코드 데이터 삽입"""
    print("초기 코드 데이터 삽입 중...")
    _, session_factory = _get_sync_engine()

    with session_factory() as db:
        # 이미 데이터가 있으면 스킵
        existing = db.query(CodeGroup).first()
        if existing:
            print("코드 데이터가 이미 존재합니다. 삽입을 건너뜁니다.")
            return

        # ─────────────────────────────────────────────
        # 코드 그룹 및 항목 정의
        # ─────────────────────────────────────────────
        code_data = [
            {
                "group_code": "AGENT_STATUS",
                "group_name": "에이전트 메인 상태",
                "description": "에이전트의 생애주기 메인 상태 코드",
                "codes": [
                    ("PENDING", "승인대기중", "신규 신청 후 심사 대기 상태", 1),
                    ("DEV", "운영중", "관리자 승인 후 포탈에 정식 노출된 상태", 2),
                    ("REJECTED", "반려됨", "관리자가 반려한 상태 (재신청 가능)", 3),
                    ("CANCELLED", "신청취소", "사용자가 자의로 취소한 상태 (재신청 가능)", 4),
                    ("DELETE_PENDING", "삭제대기중", "삭제 요청 후 관리자 심사 대기 상태", 5),
                    ("DELETED", "삭제완료", "관리자 승인으로 완전 비노출 처리된 상태", 6),
                ],
            },
            {
                "group_code": "AGENT_SUB_STATUS",
                "group_name": "에이전트 서브 상태",
                "description": "운영 중 무중단 심사를 위한 서브 상태 코드",
                "codes": [
                    ("RESOURCE_PENDING", "자원심사중", "자원 추가 신청 후 심사 대기 중 (메인 상태 DEV 유지)", 1),
                ],
            },
            {
                "group_code": "REQUEST_TYPE",
                "group_name": "승인 요청 유형",
                "description": "승인 요청의 유형 코드",
                "codes": [
                    ("CREATE", "신규신청", "에이전트 신규 등록 요청", 1),
                    ("RESOURCE", "자원추가", "에이전트 자원 추가 요청", 2),
                    ("DELETE", "삭제요청", "에이전트 삭제 요청", 3),
                ],
            },
            {
                "group_code": "REQUEST_STATUS",
                "group_name": "승인 요청 처리 상태",
                "description": "승인 요청의 처리 상태 코드",
                "codes": [
                    ("WAIT", "심사대기중", "관리자 심사 대기 중", 1),
                    ("APPROVED", "승인됨", "관리자가 승인 처리", 2),
                    ("REJECTED", "반려됨", "관리자가 반려 처리", 3),
                    ("CANCELLED", "사용자취소", "사용자가 직접 취소", 4),
                ],
            },
            {
                "group_code": "MEMBER_ROLE",
                "group_name": "에이전트 멤버 권한",
                "description": "에이전트 참여 개발자의 권한 코드",
                "codes": [
                    ("OWNER", "대표", "에이전트 대표 개발자 (1명 필수)", 1),
                    ("MEMBER", "일반참여자", "일반 참여 개발자", 2),
                ],
            },
        ]

        now = datetime.now()
        for group_data in code_data:
            group_id = str(uuid.uuid4())
            group = CodeGroup(
                group_id=group_id,
                group_code=group_data["group_code"],
                group_name=group_data["group_name"],
                description=group_data["description"],
                is_active=True,
                created_at=now,
                updated_at=now,
            )
            db.add(group)
            db.flush()

            for idx, (code_value, code_name, description, sort_order) in enumerate(
                group_data["codes"]
            ):
                code = Code(
                    code_id=str(uuid.uuid4()),
                    group_id=group_id,
                    code_value=code_value,
                    code_name=code_name,
                    description=description,
                    sort_order=sort_order,
                    is_active=True,
                    created_at=now,
                    updated_at=now,
                )
                db.add(code)

        db.commit()
        print("초기 코드 데이터 삽입 완료")


def main():
    create_tables()
    insert_initial_codes()
    print("\nDB 초기화 완료!")


if __name__ == "__main__":
    main()
