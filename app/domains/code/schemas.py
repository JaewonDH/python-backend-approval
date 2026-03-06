from datetime import datetime

from pydantic import BaseModel, Field


# ─────────────────────────────────────────────
# 코드 그룹 스키마
# ─────────────────────────────────────────────
class CodeGroupBase(BaseModel):
    group_code: str = Field(..., max_length=50, description="코드 그룹 식별자")
    group_name: str = Field(..., max_length=100, description="코드 그룹 이름")
    description: str | None = Field(None, max_length=500, description="코드 그룹 설명")
    is_active: bool = Field(True, description="활성 여부")


class CodeGroupCreate(CodeGroupBase):
    pass


class CodeGroupUpdate(BaseModel):
    group_name: str | None = Field(None, max_length=100)
    description: str | None = Field(None, max_length=500)
    is_active: bool | None = None


class CodeGroupResponse(CodeGroupBase):
    group_id: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CodeGroupWithCodesResponse(CodeGroupResponse):
    codes: list["CodeResponse"] = []


# ─────────────────────────────────────────────
# 코드 항목 스키마
# ─────────────────────────────────────────────
class CodeBase(BaseModel):
    code_value: str = Field(..., max_length=50, description="코드 값")
    code_name: str = Field(..., max_length=100, description="코드 표시 이름")
    description: str | None = Field(None, max_length=500, description="코드 설명")
    sort_order: int = Field(0, description="정렬 순서")
    is_active: bool = Field(True, description="활성 여부")


class CodeCreate(CodeBase):
    group_id: str = Field(..., description="소속 코드 그룹 ID")


class CodeUpdate(BaseModel):
    code_name: str | None = Field(None, max_length=100)
    description: str | None = Field(None, max_length=500)
    sort_order: int | None = None
    is_active: bool | None = None


class CodeResponse(CodeBase):
    code_id: str
    group_id: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# 순환 참조 해결을 위한 모델 재빌드
CodeGroupWithCodesResponse.model_rebuild()
