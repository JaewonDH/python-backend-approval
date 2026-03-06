"""
코드 관리 API 테스트
- GET  /api/v1/codes/groups
- GET  /api/v1/codes/groups/{group_code}
- POST /api/v1/codes/groups
- PATCH /api/v1/codes/groups/{group_id}
- POST /api/v1/codes/items
- PATCH /api/v1/codes/items/{code_id}

※ DB 데이터를 테스트 후 보존하므로, 테스트는 고유 코드를 사용하고 전역 카운트 검증은 하지 않음
"""

import uuid

import pytest
from httpx import AsyncClient


def unique_code(prefix: str = "GRP") -> str:
    """테스트마다 고유한 그룹/코드 식별자 생성 (누적 데이터와의 충돌 방지)"""
    return f"{prefix}_{uuid.uuid4().hex[:8].upper()}"


# ─────────────────────────────────────────────
# 코드 그룹 테스트
# ─────────────────────────────────────────────

class TestCodeGroupCreate:
    """코드 그룹 생성 테스트"""

    async def test_코드그룹_정상_생성(self, client: AsyncClient):
        """POST /api/v1/codes/groups - 정상 생성 시 201 반환"""
        code = unique_code("TEST")
        response = await client.post(
            "/api/v1/codes/groups",
            json={
                "group_code": code,
                "group_name": "테스트 그룹",
                "description": "테스트용 코드 그룹",
                "is_active": True,
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["group_code"] == code
        assert data["group_name"] == "테스트 그룹"
        assert data["is_active"] is True
        assert "group_id" in data
        assert "created_at" in data

    async def test_코드그룹_설명없이_생성(self, client: AsyncClient):
        """POST /api/v1/codes/groups - description 없어도 생성 가능"""
        response = await client.post(
            "/api/v1/codes/groups",
            json={"group_code": unique_code("NODESC"), "group_name": "설명없는 그룹"},
        )
        assert response.status_code == 201
        assert response.json()["description"] is None

    async def test_코드그룹_중복_생성_409(self, client: AsyncClient):
        """POST /api/v1/codes/groups - 동일 group_code 재생성 시 409"""
        code = unique_code("DUP")
        payload = {"group_code": code, "group_name": "중복 그룹"}
        first = await client.post("/api/v1/codes/groups", json=payload)
        assert first.status_code == 201

        response = await client.post("/api/v1/codes/groups", json=payload)
        assert response.status_code == 409

    async def test_코드그룹_필수필드_누락_422(self, client: AsyncClient):
        """POST /api/v1/codes/groups - group_name 누락 시 422"""
        response = await client.post(
            "/api/v1/codes/groups",
            json={"group_code": unique_code("MISS")},
        )
        assert response.status_code == 422


class TestCodeGroupRead:
    """코드 그룹 조회 테스트"""

    async def test_코드그룹_전체조회_정상응답(self, client: AsyncClient):
        """GET /api/v1/codes/groups - 200 OK와 리스트 형태 반환"""
        response = await client.get("/api/v1/codes/groups")
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    async def test_코드그룹_전체조회_생성후_포함확인(self, client: AsyncClient):
        """GET /api/v1/codes/groups - 생성한 그룹이 목록에 포함됨"""
        code_a = unique_code("GRPA")
        code_b = unique_code("GRPB")
        await client.post(
            "/api/v1/codes/groups",
            json={"group_code": code_a, "group_name": "그룹 A"},
        )
        await client.post(
            "/api/v1/codes/groups",
            json={"group_code": code_b, "group_name": "그룹 B"},
        )

        response = await client.get("/api/v1/codes/groups")
        assert response.status_code == 200
        codes_in_list = [g["group_code"] for g in response.json()]
        assert code_a in codes_in_list
        assert code_b in codes_in_list

    async def test_코드그룹_상세조회_코드포함(self, client: AsyncClient):
        """GET /api/v1/codes/groups/{group_code} - 그룹과 코드 항목 함께 반환"""
        code = unique_code("STAT")
        grp_resp = await client.post(
            "/api/v1/codes/groups",
            json={"group_code": code, "group_name": "상태 그룹"},
        )
        group_id = grp_resp.json()["group_id"]

        await client.post(
            "/api/v1/codes/items",
            json={
                "group_id": group_id,
                "code_value": "ACTIVE",
                "code_name": "활성",
                "sort_order": 1,
            },
        )

        response = await client.get(f"/api/v1/codes/groups/{code}")
        assert response.status_code == 200
        data = response.json()
        assert data["group_code"] == code
        assert len(data["codes"]) == 1
        assert data["codes"][0]["code_value"] == "ACTIVE"

    async def test_코드그룹_없는코드_404(self, client: AsyncClient):
        """GET /api/v1/codes/groups/{group_code} - 존재하지 않는 그룹 404"""
        response = await client.get("/api/v1/codes/groups/NOT_EXIST_ZZZZZZZ")
        assert response.status_code == 404


class TestCodeGroupUpdate:
    """코드 그룹 수정 테스트"""

    async def test_코드그룹_이름_수정(self, client: AsyncClient):
        """PATCH /api/v1/codes/groups/{group_id} - 이름 수정"""
        grp = await client.post(
            "/api/v1/codes/groups",
            json={"group_code": unique_code("UPD"), "group_name": "수정 전"},
        )
        group_id = grp.json()["group_id"]

        response = await client.patch(
            f"/api/v1/codes/groups/{group_id}",
            json={"group_name": "수정 후"},
        )
        assert response.status_code == 200
        assert response.json()["group_name"] == "수정 후"

    async def test_코드그룹_비활성화(self, client: AsyncClient):
        """PATCH /api/v1/codes/groups/{group_id} - is_active False 설정"""
        grp = await client.post(
            "/api/v1/codes/groups",
            json={"group_code": unique_code("DEACT"), "group_name": "비활성화 테스트"},
        )
        group_id = grp.json()["group_id"]

        response = await client.patch(
            f"/api/v1/codes/groups/{group_id}",
            json={"is_active": False},
        )
        assert response.status_code == 200
        assert response.json()["is_active"] is False

    async def test_코드그룹_없는ID_수정_404(self, client: AsyncClient):
        """PATCH /api/v1/codes/groups/{group_id} - 없는 ID → 404"""
        response = await client.patch(
            "/api/v1/codes/groups/non-existent-id",
            json={"group_name": "변경"},
        )
        assert response.status_code == 404


# ─────────────────────────────────────────────
# 코드 항목 테스트
# ─────────────────────────────────────────────

class TestCodeItemCreate:
    """코드 항목 생성 테스트"""

    async def test_코드항목_정상_생성(self, client: AsyncClient):
        """POST /api/v1/codes/items - 정상 생성 시 201"""
        grp = await client.post(
            "/api/v1/codes/groups",
            json={"group_code": unique_code("ITEM"), "group_name": "항목 그룹"},
        )
        group_id = grp.json()["group_id"]

        response = await client.post(
            "/api/v1/codes/items",
            json={
                "group_id": group_id,
                "code_value": "VAL001",
                "code_name": "값 001",
                "description": "첫 번째 코드",
                "sort_order": 1,
                "is_active": True,
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["code_value"] == "VAL001"
        assert data["code_name"] == "값 001"
        assert data["group_id"] == group_id

    async def test_코드항목_없는그룹_404(self, client: AsyncClient):
        """POST /api/v1/codes/items - 존재하지 않는 group_id → 404"""
        response = await client.post(
            "/api/v1/codes/items",
            json={
                "group_id": "non-existent-group",
                "code_value": "VAL",
                "code_name": "값",
            },
        )
        assert response.status_code == 404


class TestCodeItemUpdate:
    """코드 항목 수정 테스트"""

    async def test_코드항목_이름_수정(self, client: AsyncClient):
        """PATCH /api/v1/codes/items/{code_id} - 이름 수정"""
        grp = await client.post(
            "/api/v1/codes/groups",
            json={"group_code": unique_code("UPITM"), "group_name": "항목수정 그룹"},
        )
        group_id = grp.json()["group_id"]

        item = await client.post(
            "/api/v1/codes/items",
            json={"group_id": group_id, "code_value": "OLD", "code_name": "수정 전"},
        )
        code_id = item.json()["code_id"]

        response = await client.patch(
            f"/api/v1/codes/items/{code_id}",
            json={"code_name": "수정 후", "sort_order": 99},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["code_name"] == "수정 후"
        assert data["sort_order"] == 99

    async def test_코드항목_없는ID_수정_404(self, client: AsyncClient):
        """PATCH /api/v1/codes/items/{code_id} - 없는 ID → 404"""
        response = await client.patch(
            "/api/v1/codes/items/non-existent-id",
            json={"code_name": "변경"},
        )
        assert response.status_code == 404
