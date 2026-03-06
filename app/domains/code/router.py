from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_async_db
from app.domains.code.schemas import (
    CodeCreate,
    CodeGroupCreate,
    CodeGroupResponse,
    CodeGroupUpdate,
    CodeGroupWithCodesResponse,
    CodeResponse,
    CodeUpdate,
)
from app.domains.code.service import code_service

router = APIRouter(prefix="/codes", tags=["코드 관리"])


@router.get("/groups", response_model=list[CodeGroupResponse], summary="코드 그룹 전체 조회")
async def get_all_groups(db: AsyncSession = Depends(get_async_db)):
    """모든 코드 그룹 목록을 반환합니다."""
    return await code_service.get_all_groups(db)


@router.get(
    "/groups/{group_code}",
    response_model=CodeGroupWithCodesResponse,
    summary="코드 그룹 상세 조회 (코드 항목 포함)",
)
async def get_group_with_codes(
    group_code: str,
    db: AsyncSession = Depends(get_async_db),
):
    """특정 코드 그룹과 해당 그룹의 코드 항목을 반환합니다."""
    return await code_service.get_group_with_codes(db, group_code)


@router.post("/groups", response_model=CodeGroupResponse, status_code=201, summary="코드 그룹 생성")
async def create_group(
    data: CodeGroupCreate,
    db: AsyncSession = Depends(get_async_db),
):
    """새 코드 그룹을 생성합니다."""
    return await code_service.create_group(db, data)


@router.patch("/groups/{group_id}", response_model=CodeGroupResponse, summary="코드 그룹 수정")
async def update_group(
    group_id: str,
    data: CodeGroupUpdate,
    db: AsyncSession = Depends(get_async_db),
):
    """코드 그룹 정보를 수정합니다."""
    return await code_service.update_group(db, group_id, data)


@router.post("/items", response_model=CodeResponse, status_code=201, summary="코드 항목 생성")
async def create_code(
    data: CodeCreate,
    db: AsyncSession = Depends(get_async_db),
):
    """새 코드 항목을 생성합니다."""
    return await code_service.create_code(db, data)


@router.patch("/items/{code_id}", response_model=CodeResponse, summary="코드 항목 수정")
async def update_code(
    code_id: str,
    data: CodeUpdate,
    db: AsyncSession = Depends(get_async_db),
):
    """코드 항목 정보를 수정합니다."""
    return await code_service.update_code(db, code_id, data)
