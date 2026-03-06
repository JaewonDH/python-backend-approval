from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.code.repository import code_group_repo, code_repo
from app.domains.code.schemas import (
    CodeCreate,
    CodeGroupCreate,
    CodeGroupUpdate,
    CodeUpdate,
)


class CodeService:
    """코드 관리 서비스"""

    async def get_all_groups(self, db: AsyncSession):
        """모든 코드 그룹 조회"""
        return await code_group_repo.get_all_async(db)

    async def get_group_with_codes(self, db: AsyncSession, group_code: str):
        """코드 항목 포함 그룹 조회"""
        group = await code_group_repo.get_with_codes_async(db, group_code)
        if not group:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"코드 그룹을 찾을 수 없습니다: {group_code}",
            )
        return group

    async def create_group(self, db: AsyncSession, data: CodeGroupCreate):
        """코드 그룹 생성"""
        # 중복 코드 확인
        existing = await code_group_repo.get_by_code_async(db, data.group_code)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"이미 존재하는 코드 그룹입니다: {data.group_code}",
            )
        return await code_group_repo.create_async(db, **data.model_dump())

    async def update_group(self, db: AsyncSession, group_id: str, data: CodeGroupUpdate):
        """코드 그룹 수정"""
        group = await code_group_repo.get_by_id_async(db, group_id)
        if not group:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="코드 그룹을 찾을 수 없습니다.",
            )
        return await code_group_repo.update_async(
            db, group, **data.model_dump(exclude_none=True)
        )

    async def create_code(self, db: AsyncSession, data: CodeCreate):
        """코드 항목 생성"""
        # 그룹 존재 확인
        group = await code_group_repo.get_by_id_async(db, data.group_id)
        if not group:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="코드 그룹을 찾을 수 없습니다.",
            )
        return await code_repo.create_async(db, **data.model_dump())

    async def update_code(self, db: AsyncSession, code_id: str, data: CodeUpdate):
        """코드 항목 수정"""
        code = await code_repo.get_by_id_async(db, code_id)
        if not code:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="코드 항목을 찾을 수 없습니다.",
            )
        return await code_repo.update_async(db, code, **data.model_dump(exclude_none=True))

    async def get_codes_by_group(self, db: AsyncSession, group_id: str):
        """그룹별 코드 목록 조회"""
        return await code_repo.get_by_group_async(db, group_id)


# 서비스 인스턴스
code_service = CodeService()
