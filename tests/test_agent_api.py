"""
에이전트 기본 CRUD 및 상태 전이 API 테스트
- GET  /api/v1/agents               (공용 포탈 목록)
- GET  /api/v1/agents/my            (마이페이지)
- GET  /api/v1/agents/{id}          (상세)
- GET  /api/v1/agents/{id}/history  (이력)
- POST /api/v1/agents               (신규 신청)
- PATCH /api/v1/agents/{id}         (정보 수정)
- POST /api/v1/agents/{id}/cancel   (신청 취소)
- POST /api/v1/agents/{id}/reapply  (재신청)
- POST /api/v1/agents/{id}/resources        (자원 추가 신청)
- POST /api/v1/agents/{id}/delete-request   (삭제 요청)
- POST /api/v1/agents/{id}/cancel-delete    (삭제 요청 취소)

※ DB 데이터를 테스트 후 보존하므로, 테스트는 특정 agent_id 기반으로 검증함
"""

import uuid

import pytest
from httpx import AsyncClient

from tests.conftest import approve_latest_request, create_test_agent


def unique_user() -> str:
    """테스트마다 고유한 사용자 ID 생성 (누적 데이터와의 충돌 방지)"""
    return f"u_{uuid.uuid4().hex[:10]}"


# ─────────────────────────────────────────────
# 신규 에이전트 신청 테스트
# ─────────────────────────────────────────────

class TestAgentCreate:
    """신규 에이전트 신청"""

    async def test_신규신청_정상_201(self, client: AsyncClient):
        """POST /api/v1/agents - OWNER 포함 정상 신청 → 201, PENDING"""
        user_id = unique_user()
        response = await client.post(
            "/api/v1/agents",
            json={
                "agent_name": "My Agent",
                "description": "상세 설명",
                "members": [
                    {"user_id": user_id, "role": "OWNER"},
                    {"user_id": unique_user(), "role": "MEMBER"},
                ],
                "req_resource": {"cpu": "2", "memory": "4Gi"},
                "request_reason": "신규 등록 요청",
            },
            headers={"x-user-id": user_id},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["agent_name"] == "My Agent"
        assert data["status"] == "PENDING"
        assert data["sub_status"] is None
        assert len(data["members"]) == 2

    async def test_신규신청_OWNER없음_422(self, client: AsyncClient):
        """POST /api/v1/agents - OWNER 멤버 없이 신청 → 422"""
        user_id = unique_user()
        response = await client.post(
            "/api/v1/agents",
            json={
                "agent_name": "No Owner Agent",
                "description": "설명",
                "members": [{"user_id": user_id, "role": "MEMBER"}],
            },
            headers={"x-user-id": user_id},
        )
        assert response.status_code == 422

    async def test_신규신청_멤버없음_422(self, client: AsyncClient):
        """POST /api/v1/agents - 멤버 목록이 비어있으면 422"""
        user_id = unique_user()
        response = await client.post(
            "/api/v1/agents",
            json={
                "agent_name": "Empty Members",
                "description": "설명",
                "members": [],
            },
            headers={"x-user-id": user_id},
        )
        assert response.status_code == 422

    async def test_신규신청_필수헤더없음_422(self, client: AsyncClient):
        """POST /api/v1/agents - x-user-id 헤더 누락 → 422"""
        response = await client.post(
            "/api/v1/agents",
            json={
                "agent_name": "Agent",
                "description": "설명",
                "members": [{"user_id": "user001", "role": "OWNER"}],
            },
        )
        assert response.status_code == 422

    async def test_신규신청_승인요청이력_생성확인(self, client: AsyncClient):
        """신규 신청 시 APPROVAL_REQUESTS에 CREATE/WAIT 이력이 생성되어야 함"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        agent_id = agent["agent_id"]

        history_resp = await client.get(f"/api/v1/agents/{agent_id}/history")
        assert history_resp.status_code == 200
        history = history_resp.json()
        assert len(history) == 1
        assert history[0]["request_type"] == "CREATE"
        assert history[0]["request_status"] == "WAIT"


# ─────────────────────────────────────────────
# 에이전트 조회 테스트
# ─────────────────────────────────────────────

class TestAgentRead:
    """에이전트 조회"""

    async def test_포탈목록_PENDING_비노출(self, client: AsyncClient):
        """GET /api/v1/agents - PENDING 에이전트는 공용 포탈에 노출되지 않음"""
        user_id = unique_user()
        agent = await create_test_agent(client, "비노출 에이전트", user_id)

        response = await client.get("/api/v1/agents")
        assert response.status_code == 200
        # 해당 에이전트가 포탈에 없어야 함 (PENDING 상태는 비노출)
        portal_ids = [a["agent_id"] for a in response.json()]
        assert agent["agent_id"] not in portal_ids

    async def test_포탈목록_DEV_노출(self, client: AsyncClient):
        """GET /api/v1/agents - DEV 상태 에이전트는 포탈에 노출"""
        user_id = unique_user()
        agent = await create_test_agent(client, "운영 에이전트", user_id)
        await approve_latest_request(client, agent["agent_id"])

        response = await client.get("/api/v1/agents")
        assert response.status_code == 200
        portal_ids = [a["agent_id"] for a in response.json()]
        # 승인된 에이전트가 포탈에 노출되어야 함
        assert agent["agent_id"] in portal_ids
        # 포탈의 모든 에이전트는 DEV 또는 DELETE_PENDING 상태
        for a in response.json():
            assert a["status"] in ("DEV", "DELETE_PENDING")

    async def test_마이페이지_모든상태_조회(self, client: AsyncClient):
        """GET /api/v1/agents/my - 마이페이지는 모든 상태의 에이전트 반환"""
        user_id = unique_user()
        # PENDING 에이전트 생성
        agent1 = await create_test_agent(client, "대기 에이전트", user_id)
        # DEV 에이전트 생성
        agent2 = await create_test_agent(client, "운영 에이전트", user_id)
        await approve_latest_request(client, agent2["agent_id"])

        response = await client.get(
            "/api/v1/agents/my",
            headers={"x-user-id": user_id},
        )
        assert response.status_code == 200
        my_ids = [a["agent_id"] for a in response.json()]
        # 두 에이전트 모두 마이페이지에 노출
        assert agent1["agent_id"] in my_ids
        assert agent2["agent_id"] in my_ids

    async def test_마이페이지_다른사용자_에이전트_제외(self, client: AsyncClient):
        """GET /api/v1/agents/my - 다른 사용자의 에이전트는 조회되지 않음"""
        user_a = unique_user()
        user_b = unique_user()
        agent_a = await create_test_agent(client, "A 에이전트", user_a)
        agent_b = await create_test_agent(client, "B 에이전트", user_b)

        response = await client.get(
            "/api/v1/agents/my",
            headers={"x-user-id": user_a},
        )
        assert response.status_code == 200
        my_ids = [a["agent_id"] for a in response.json()]
        assert agent_a["agent_id"] in my_ids
        assert agent_b["agent_id"] not in my_ids

    async def test_상세조회_멤버포함(self, client: AsyncClient):
        """GET /api/v1/agents/{id} - 멤버 정보 포함 상세 조회"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)

        response = await client.get(f"/api/v1/agents/{agent['agent_id']}")
        assert response.status_code == 200
        data = response.json()
        assert data["agent_id"] == agent["agent_id"]
        assert len(data["members"]) == 1
        assert data["members"][0]["user_id"] == user_id
        assert data["members"][0]["role"] == "OWNER"

    async def test_상세조회_없는ID_404(self, client: AsyncClient):
        """GET /api/v1/agents/{id} - 존재하지 않는 ID → 404"""
        response = await client.get("/api/v1/agents/non-existent-id")
        assert response.status_code == 404

    async def test_이력조회_빈목록(self, client: AsyncClient):
        """GET /api/v1/agents/{id}/history - 신청 직후 CREATE/WAIT 이력 1건"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        response = await client.get(f"/api/v1/agents/{agent['agent_id']}/history")
        assert response.status_code == 200
        history = response.json()
        assert len(history) == 1
        assert history[0]["request_type"] == "CREATE"


# ─────────────────────────────────────────────
# 신청 취소 테스트
# ─────────────────────────────────────────────

class TestAgentCancel:
    """에이전트 신청 취소"""

    async def test_취소_PENDING_성공(self, client: AsyncClient):
        """POST /api/v1/agents/{id}/cancel - PENDING 상태에서 취소 → CANCELLED"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)

        response = await client.post(
            f"/api/v1/agents/{agent['agent_id']}/cancel",
            headers={"x-user-id": user_id},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "CANCELLED"

    async def test_취소_승인요청_CANCELLED처리(self, client: AsyncClient):
        """취소 시 대기 중인 CREATE 요청도 CANCELLED로 처리되어야 함"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        await client.post(
            f"/api/v1/agents/{agent['agent_id']}/cancel",
            headers={"x-user-id": user_id},
        )

        history_resp = await client.get(f"/api/v1/agents/{agent['agent_id']}/history")
        history = history_resp.json()
        assert history[0]["request_status"] == "CANCELLED"

    async def test_취소_DEV상태_409(self, client: AsyncClient):
        """POST /api/v1/agents/{id}/cancel - DEV 상태에서 취소 → 409"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        await approve_latest_request(client, agent["agent_id"])

        response = await client.post(
            f"/api/v1/agents/{agent['agent_id']}/cancel",
            headers={"x-user-id": user_id},
        )
        assert response.status_code == 409

    async def test_취소_권한없음_403(self, client: AsyncClient):
        """POST /api/v1/agents/{id}/cancel - 멤버가 아닌 사용자 → 403"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)

        response = await client.post(
            f"/api/v1/agents/{agent['agent_id']}/cancel",
            headers={"x-user-id": unique_user()},
        )
        assert response.status_code == 403


# ─────────────────────────────────────────────
# 재신청 테스트
# ─────────────────────────────────────────────

class TestAgentReapply:
    """에이전트 재신청"""

    async def test_재신청_취소후_성공(self, client: AsyncClient):
        """POST /api/v1/agents/{id}/reapply - CANCELLED 후 재신청 → PENDING"""
        user_id = unique_user()
        agent = await create_test_agent(client, "원본 이름", user_id)
        await client.post(
            f"/api/v1/agents/{agent['agent_id']}/cancel",
            headers={"x-user-id": user_id},
        )

        response = await client.post(
            f"/api/v1/agents/{agent['agent_id']}/reapply",
            json={
                "agent_name": "수정된 이름",
                "description": "보완된 설명",
                "members": [{"user_id": user_id, "role": "OWNER"}],
                "request_reason": "내용 보완 후 재신청",
            },
            headers={"x-user-id": user_id},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "PENDING"
        assert data["agent_name"] == "수정된 이름"

    async def test_재신청_이력_append_확인(self, client: AsyncClient):
        """재신청 시 기존 이력은 유지하고 새 이력이 추가 (Append-only)"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        await client.post(
            f"/api/v1/agents/{agent['agent_id']}/cancel",
            headers={"x-user-id": user_id},
        )
        await client.post(
            f"/api/v1/agents/{agent['agent_id']}/reapply",
            json={
                "agent_name": "재신청",
                "description": "재신청 설명",
                "members": [{"user_id": user_id, "role": "OWNER"}],
            },
            headers={"x-user-id": user_id},
        )

        history_resp = await client.get(f"/api/v1/agents/{agent['agent_id']}/history")
        # 최초 신청 + 재신청 = 2건 이력
        assert len(history_resp.json()) == 2

    async def test_재신청_DEV상태_409(self, client: AsyncClient):
        """POST /api/v1/agents/{id}/reapply - DEV 상태에서 재신청 → 409"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        await approve_latest_request(client, agent["agent_id"])

        response = await client.post(
            f"/api/v1/agents/{agent['agent_id']}/reapply",
            json={
                "agent_name": "재신청 시도",
                "description": "설명",
                "members": [{"user_id": user_id, "role": "OWNER"}],
            },
            headers={"x-user-id": user_id},
        )
        assert response.status_code == 409


# ─────────────────────────────────────────────
# 에이전트 정보 수정 테스트
# ─────────────────────────────────────────────

class TestAgentUpdate:
    """에이전트 정보 수정"""

    async def test_수정_DEV상태_성공(self, client: AsyncClient):
        """PATCH /api/v1/agents/{id} - DEV 상태에서 정보 수정 가능"""
        user_id = unique_user()
        agent = await create_test_agent(client, "원본 이름", user_id)
        await approve_latest_request(client, agent["agent_id"])

        response = await client.patch(
            f"/api/v1/agents/{agent['agent_id']}",
            json={"agent_name": "변경된 이름", "description": "변경된 설명"},
            headers={"x-user-id": user_id},
        )
        assert response.status_code == 200
        assert response.json()["agent_name"] == "변경된 이름"

    async def test_수정_PENDING상태_409(self, client: AsyncClient):
        """PATCH /api/v1/agents/{id} - PENDING 상태에서 수정 불가 → 409"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)

        response = await client.patch(
            f"/api/v1/agents/{agent['agent_id']}",
            json={"agent_name": "수정 시도"},
            headers={"x-user-id": user_id},
        )
        assert response.status_code == 409

    async def test_수정_권한없음_403(self, client: AsyncClient):
        """PATCH /api/v1/agents/{id} - 비멤버 수정 시도 → 403"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        await approve_latest_request(client, agent["agent_id"])

        response = await client.patch(
            f"/api/v1/agents/{agent['agent_id']}",
            json={"agent_name": "무단 수정"},
            headers={"x-user-id": unique_user()},
        )
        assert response.status_code == 403


# ─────────────────────────────────────────────
# 자원 추가 신청 테스트
# ─────────────────────────────────────────────

class TestResourceRequest:
    """자원 추가 신청"""

    async def test_자원신청_DEV상태_성공(self, client: AsyncClient):
        """POST /api/v1/agents/{id}/resources - DEV 상태에서 자원 추가 신청"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        await approve_latest_request(client, agent["agent_id"])

        response = await client.post(
            f"/api/v1/agents/{agent['agent_id']}/resources",
            json={
                "req_resource": {"cpu": "4", "memory": "8Gi"},
                "request_reason": "트래픽 증가로 인한 자원 확장",
            },
            headers={"x-user-id": user_id},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "DEV"
        assert data["sub_status"] == "RESOURCE_PENDING"

    async def test_자원신청_중복_409(self, client: AsyncClient):
        """POST /api/v1/agents/{id}/resources - 이미 자원 심사 중일 때 → 409"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        await approve_latest_request(client, agent["agent_id"])

        await client.post(
            f"/api/v1/agents/{agent['agent_id']}/resources",
            json={"req_resource": {"cpu": "4"}, "request_reason": "첫 번째 신청"},
            headers={"x-user-id": user_id},
        )

        response = await client.post(
            f"/api/v1/agents/{agent['agent_id']}/resources",
            json={"req_resource": {"cpu": "8"}, "request_reason": "두 번째 신청"},
            headers={"x-user-id": user_id},
        )
        assert response.status_code == 409

    async def test_자원신청_PENDING상태_409(self, client: AsyncClient):
        """POST /api/v1/agents/{id}/resources - DEV가 아닌 상태에서 신청 → 409"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)

        response = await client.post(
            f"/api/v1/agents/{agent['agent_id']}/resources",
            json={"req_resource": {"cpu": "4"}, "request_reason": "신청"},
            headers={"x-user-id": user_id},
        )
        assert response.status_code == 409


# ─────────────────────────────────────────────
# 삭제 요청 테스트
# ─────────────────────────────────────────────

class TestDeleteRequest:
    """에이전트 삭제 요청"""

    async def test_삭제요청_DEV상태_성공(self, client: AsyncClient):
        """POST /api/v1/agents/{id}/delete-request - DEV 상태에서 삭제 요청"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        await approve_latest_request(client, agent["agent_id"])

        response = await client.post(
            f"/api/v1/agents/{agent['agent_id']}/delete-request",
            json={"request_reason": "서비스 종료로 인한 삭제 요청"},
            headers={"x-user-id": user_id},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "DELETE_PENDING"

    async def test_삭제요청_PENDING상태_409(self, client: AsyncClient):
        """POST /api/v1/agents/{id}/delete-request - DEV 아닌 상태 → 409"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)

        response = await client.post(
            f"/api/v1/agents/{agent['agent_id']}/delete-request",
            json={"request_reason": "삭제 요청"},
            headers={"x-user-id": user_id},
        )
        assert response.status_code == 409

    async def test_삭제요청취소_성공(self, client: AsyncClient):
        """POST /api/v1/agents/{id}/cancel-delete - DELETE_PENDING → DEV 복귀"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        await approve_latest_request(client, agent["agent_id"])

        await client.post(
            f"/api/v1/agents/{agent['agent_id']}/delete-request",
            json={"request_reason": "삭제 요청"},
            headers={"x-user-id": user_id},
        )

        response = await client.post(
            f"/api/v1/agents/{agent['agent_id']}/cancel-delete",
            headers={"x-user-id": user_id},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "DEV"

    async def test_삭제요청취소_DEV상태_409(self, client: AsyncClient):
        """POST /api/v1/agents/{id}/cancel-delete - DELETE_PENDING 아닐 때 → 409"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        await approve_latest_request(client, agent["agent_id"])

        response = await client.post(
            f"/api/v1/agents/{agent['agent_id']}/cancel-delete",
            headers={"x-user-id": user_id},
        )
        assert response.status_code == 409
