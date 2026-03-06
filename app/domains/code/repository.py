from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session, selectinload

from app.common.base import generate_uuid
from app.domains.code.models import Code, CodeGroup


class CodeGroupRepository:
    """코드 그룹 저장소 - 동기/비동기 모두 지원"""

    # ─── 동기 메서드 ───────────────────────────────────────
    def get_all_sync(self, db: Session) -> list[CodeGroup]:
        """모든 코드 그룹 조회 (동기)"""
        stmt = select(CodeGroup).order_by(CodeGroup.group_code)
        return list(db.scalars(stmt).all())

    def get_by_id_sync(self, db: Session, group_id: str) -> CodeGroup | None:
        """ID로 코드 그룹 조회 (동기)"""
        return db.get(CodeGroup, group_id)

    def get_by_code_sync(self, db: Session, group_code: str) -> CodeGroup | None:
        """그룹 코드로 조회 (동기)"""
        stmt = select(CodeGroup).where(CodeGroup.group_code == group_code)
        return db.scalars(stmt).first()

    def create_sync(self, db: Session, **kwargs) -> CodeGroup:
        """코드 그룹 생성 (동기)"""
        group = CodeGroup(group_id=generate_uuid(), **kwargs)
        db.add(group)
        db.flush()
        return group

    def update_sync(self, db: Session, group: CodeGroup, **kwargs) -> CodeGroup:
        """코드 그룹 수정 (동기)"""
        for key, value in kwargs.items():
            if value is not None:
                setattr(group, key, value)
        db.flush()
        return group

    # ─── 비동기 메서드 ─────────────────────────────────────
    async def get_all_async(self, db: AsyncSession) -> list[CodeGroup]:
        """모든 코드 그룹 조회 (비동기)"""
        stmt = select(CodeGroup).order_by(CodeGroup.group_code)
        result = await db.scalars(stmt)
        return list(result.all())

    async def get_by_id_async(self, db: AsyncSession, group_id: str) -> CodeGroup | None:
        """ID로 코드 그룹 조회 (비동기)"""
        return await db.get(CodeGroup, group_id)

    async def get_by_code_async(self, db: AsyncSession, group_code: str) -> CodeGroup | None:
        """그룹 코드로 조회 (비동기)"""
        stmt = select(CodeGroup).where(CodeGroup.group_code == group_code)
        result = await db.scalars(stmt)
        return result.first()

    async def get_with_codes_async(self, db: AsyncSession, group_code: str) -> CodeGroup | None:
        """코드 항목을 포함한 그룹 조회 (비동기)"""
        stmt = (
            select(CodeGroup)
            .where(CodeGroup.group_code == group_code)
            .options(selectinload(CodeGroup.codes))
        )
        result = await db.scalars(stmt)
        return result.first()

    async def create_async(self, db: AsyncSession, **kwargs) -> CodeGroup:
        """코드 그룹 생성 (비동기)"""
        group = CodeGroup(group_id=generate_uuid(), **kwargs)
        db.add(group)
        await db.flush()
        return group

    async def update_async(self, db: AsyncSession, group: CodeGroup, **kwargs) -> CodeGroup:
        """코드 그룹 수정 (비동기)"""
        for key, value in kwargs.items():
            if value is not None:
                setattr(group, key, value)
        await db.flush()
        await db.refresh(group)
        return group


class CodeRepository:
    """코드 항목 저장소 - 동기/비동기 모두 지원"""

    # ─── 동기 메서드 ───────────────────────────────────────
    def get_by_group_sync(self, db: Session, group_id: str) -> list[Code]:
        """그룹 ID로 코드 목록 조회 (동기)"""
        stmt = (
            select(Code)
            .where(Code.group_id == group_id, Code.is_active == True)
            .order_by(Code.sort_order)
        )
        return list(db.scalars(stmt).all())

    def get_by_id_sync(self, db: Session, code_id: str) -> Code | None:
        """ID로 코드 조회 (동기)"""
        return db.get(Code, code_id)

    def create_sync(self, db: Session, **kwargs) -> Code:
        """코드 생성 (동기)"""
        code = Code(code_id=generate_uuid(), **kwargs)
        db.add(code)
        db.flush()
        return code

    def update_sync(self, db: Session, code: Code, **kwargs) -> Code:
        """코드 수정 (동기)"""
        for key, value in kwargs.items():
            if value is not None:
                setattr(code, key, value)
        db.flush()
        return code

    # ─── 비동기 메서드 ─────────────────────────────────────
    async def get_by_group_async(self, db: AsyncSession, group_id: str) -> list[Code]:
        """그룹 ID로 코드 목록 조회 (비동기)"""
        stmt = (
            select(Code)
            .where(Code.group_id == group_id, Code.is_active == True)
            .order_by(Code.sort_order)
        )
        result = await db.scalars(stmt)
        return list(result.all())

    async def get_by_id_async(self, db: AsyncSession, code_id: str) -> Code | None:
        """ID로 코드 조회 (비동기)"""
        return await db.get(Code, code_id)

    async def get_by_value_async(
        self, db: AsyncSession, group_id: str, code_value: str
    ) -> Code | None:
        """그룹과 코드 값으로 조회 (비동기)"""
        stmt = select(Code).where(
            Code.group_id == group_id,
            Code.code_value == code_value,
        )
        result = await db.scalars(stmt)
        return result.first()

    async def create_async(self, db: AsyncSession, **kwargs) -> Code:
        """코드 생성 (비동기)"""
        code = Code(code_id=generate_uuid(), **kwargs)
        db.add(code)
        await db.flush()
        return code

    async def update_async(self, db: AsyncSession, code: Code, **kwargs) -> Code:
        """코드 수정 (비동기)"""
        for key, value in kwargs.items():
            if value is not None:
                setattr(code, key, value)
        await db.flush()
        await db.refresh(code)
        return code


# 저장소 인스턴스 (싱글턴 방식으로 사용)
code_group_repo = CodeGroupRepository()
code_repo = CodeRepository()
