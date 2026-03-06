"""
관리자 승인 심사 API + 전체 시나리오 통합 테스트

시나리오 A: 신규 신청 → 반려 → 재신청 → 승인
시나리오 B: 신규 신청 → 사용자 취소 → 재신청
시나리오 C: DEV → 자원 추가 신청 → 승인/반려
시나리오 D: DEV → 삭제 요청 → 승인/반려/취소

API:
- GET  /api/v1/admin/approvals
- POST /api/v1/admin/approvals/{request_id}/approve
- POST /api/v1/admin/approvals/{request_id}/reject

※ DB 데이터를 테스트 후 보존하므로, 전역 카운트 대신 agent_id 기반으로 검증함
"""

import uuid

import pytest
from httpx import AsyncClient

from tests.conftest import approve_latest_request, create_test_agent


def unique_user() -> str:
    """테스트마다 고유한 사용자 ID 생성"""
    return f"u_{uuid.uuid4().hex[:10]}"


async def get_wait_request_for_agent(client: AsyncClient, agent_id: str, request_type: str | None = None) -> dict | None:
    """특정 에이전트의 WAIT 상태 요청 조회 헬퍼"""
    resp = await client.get("/api/v1/admin/approvals")
    for r in resp.json():
        if r["agent_id"] == agent_id and r["request_status"] == "WAIT":
            if request_type is None or r["request_type"] == request_type:
                return r
    return None


# ─────────────────────────────────────────────
# 관리자 큐 조회 테스트
# ─────────────────────────────────────────────

class TestAdminQueue:
    """관리자 심사 대기 목록"""

    async def test_큐조회_정상응답(self, client: AsyncClient):
        """GET /api/v1/admin/approvals - 200 OK와 리스트 형태 반환 확인"""
        response = await client.get("/api/v1/admin/approvals")
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    async def test_큐조회_신청후_WAIT포함(self, client: AsyncClient):
        """에이전트 신청 후 해당 요청이 관리자 큐에 포함됨"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)

        target = await get_wait_request_for_agent(client, agent["agent_id"])
        assert target is not None
        assert target["request_type"] == "CREATE"
        assert target["request_status"] == "WAIT"

    async def test_큐조회_승인후_해당요청_WAIT에서_제외(self, client: AsyncClient):
        """승인 처리 후 해당 요청은 WAIT 큐에서 사라짐"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        await approve_latest_request(client, agent["agent_id"])

        target = await get_wait_request_for_agent(client, agent["agent_id"])
        assert target is None

    async def test_큐조회_request_type_필터(self, client: AsyncClient):
        """GET /api/v1/admin/approvals?request_type=RESOURCE - 유형 필터링"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        await approve_latest_request(client, agent["agent_id"])

        # RESOURCE 요청 생성
        await client.post(
            f"/api/v1/agents/{agent['agent_id']}/resources",
            json={"req_resource": {"cpu": "4"}, "request_reason": "자원 추가"},
            headers={"x-user-id": user_id},
        )

        # RESOURCE 타입 필터로 조회
        resource_q = await client.get("/api/v1/admin/approvals?request_type=RESOURCE")
        resource_ids = [r["agent_id"] for r in resource_q.json()]
        assert agent["agent_id"] in resource_ids

        # CREATE 타입 필터로는 안보임 (이미 승인됨)
        create_q = await client.get("/api/v1/admin/approvals?request_type=CREATE")
        create_agent_ids = [r["agent_id"] for r in create_q.json()]
        assert agent["agent_id"] not in create_agent_ids

    async def test_큐조회_처리완료_상태_필터(self, client: AsyncClient):
        """GET /api/v1/admin/approvals?request_status=APPROVED - 승인 완료 조회"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        await approve_latest_request(client, agent["agent_id"])

        response = await client.get(
            "/api/v1/admin/approvals?request_status=APPROVED"
        )
        assert response.status_code == 200
        # 해당 에이전트의 승인된 요청이 포함되어야 함
        approved_agent_ids = [r["agent_id"] for r in response.json()]
        assert agent["agent_id"] in approved_agent_ids

    async def test_큐조회_여러신청_모두포함(self, client: AsyncClient):
        """여러 에이전트 신청 시 모두 큐에 포함됨"""
        user_a, user_b, user_c = unique_user(), unique_user(), unique_user()
        agent1 = await create_test_agent(client, "에이전트 1", user_a)
        agent2 = await create_test_agent(client, "에이전트 2", user_b)
        agent3 = await create_test_agent(client, "에이전트 3", user_c)

        queue_resp = await client.get("/api/v1/admin/approvals")
        queue_ids = [r["agent_id"] for r in queue_resp.json()]
        assert agent1["agent_id"] in queue_ids
        assert agent2["agent_id"] in queue_ids
        assert agent3["agent_id"] in queue_ids


# ─────────────────────────────────────────────
# 시나리오 A: 신규 신청 → 승인
# ─────────────────────────────────────────────

class TestScenarioA_NewApprove:
    """시나리오 A: 신규 신청 → 승인 → DEV 전환"""

    async def test_신규신청_승인_DEV전환(self, client: AsyncClient):
        """CREATE 요청 승인 시 에이전트 상태가 PENDING → DEV로 전환"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        agent_id = agent["agent_id"]
        assert agent["status"] == "PENDING"

        approval_resp = await approve_latest_request(client, agent_id)
        assert approval_resp["request_status"] == "APPROVED"
        assert approval_resp["request_type"] == "CREATE"

        detail = await client.get(f"/api/v1/agents/{agent_id}")
        assert detail.json()["status"] == "DEV"
        assert detail.json()["sub_status"] is None

    async def test_신규신청_승인_자원스펙_반영(self, client: AsyncClient):
        """CREATE 요청 승인 시 req_resource가 current_resource에 반영"""
        user_id = unique_user()
        response = await client.post(
            "/api/v1/agents",
            json={
                "agent_name": "자원있는 에이전트",
                "description": "설명",
                "members": [{"user_id": user_id, "role": "OWNER"}],
                "req_resource": {"cpu": "2", "memory": "4Gi"},
            },
            headers={"x-user-id": user_id},
        )
        agent_id = response.json()["agent_id"]
        await approve_latest_request(client, agent_id)

        detail = await client.get(f"/api/v1/agents/{agent_id}")
        assert detail.json()["current_resource"] == {"cpu": "2", "memory": "4Gi"}

    async def test_이미처리된_요청_승인_409(self, client: AsyncClient):
        """이미 APPROVED된 요청을 다시 승인 → 409"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        agent_id = agent["agent_id"]

        target = await get_wait_request_for_agent(client, agent_id)
        request_id = target["request_id"]

        await client.post(
            f"/api/v1/admin/approvals/{request_id}/approve",
            json={"processed_by": "admin001"},
        )

        response = await client.post(
            f"/api/v1/admin/approvals/{request_id}/approve",
            json={"processed_by": "admin001"},
        )
        assert response.status_code == 409

    async def test_없는_요청ID_승인_404(self, client: AsyncClient):
        """없는 request_id로 승인 → 404"""
        response = await client.post(
            "/api/v1/admin/approvals/non-existent-id/approve",
            json={"processed_by": "admin001"},
        )
        assert response.status_code == 404


# ─────────────────────────────────────────────
# 시나리오 A: 신규 신청 → 반려 → 재신청 → 승인
# ─────────────────────────────────────────────

class TestScenarioA_RejectReapply:
    """시나리오 A: 신규 신청 → 반려 → 재신청 → 승인"""

    async def test_반려_REJECTED_전환(self, client: AsyncClient):
        """CREATE 요청 반려 시 에이전트 PENDING → REJECTED"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        agent_id = agent["agent_id"]

        target = await get_wait_request_for_agent(client, agent_id)
        reject_resp = await client.post(
            f"/api/v1/admin/approvals/{target['request_id']}/reject",
            json={"processed_by": "admin001", "reject_reason": "설명이 부족합니다."},
        )
        assert reject_resp.status_code == 200
        assert reject_resp.json()["request_status"] == "REJECTED"
        assert reject_resp.json()["reject_reason"] == "설명이 부족합니다."

        detail = await client.get(f"/api/v1/agents/{agent_id}")
        assert detail.json()["status"] == "REJECTED"

    async def test_반려후_포탈비노출(self, client: AsyncClient):
        """반려된 에이전트는 공용 포탈에 노출되지 않음"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        target = await get_wait_request_for_agent(client, agent["agent_id"])

        await client.post(
            f"/api/v1/admin/approvals/{target['request_id']}/reject",
            json={"processed_by": "admin001", "reject_reason": "반려 사유"},
        )

        portal_resp = await client.get("/api/v1/agents")
        portal_ids = [a["agent_id"] for a in portal_resp.json()]
        assert agent["agent_id"] not in portal_ids

    async def test_반려후_재신청_승인_전체흐름(self, client: AsyncClient):
        """신규 신청 → 반려 → 재신청 → 승인 전체 흐름"""
        user_id = unique_user()
        # 1. 신규 신청
        agent = await create_test_agent(client, "초기 이름", user_id)
        agent_id = agent["agent_id"]

        # 2. 반려
        target = await get_wait_request_for_agent(client, agent_id)
        await client.post(
            f"/api/v1/admin/approvals/{target['request_id']}/reject",
            json={"processed_by": "admin001", "reject_reason": "보완 필요"},
        )

        # 3. 재신청
        reapply_resp = await client.post(
            f"/api/v1/agents/{agent_id}/reapply",
            json={
                "agent_name": "보완된 이름",
                "description": "충분한 설명 추가",
                "members": [{"user_id": user_id, "role": "OWNER"}],
                "request_reason": "보완 완료",
            },
            headers={"x-user-id": user_id},
        )
        assert reapply_resp.json()["status"] == "PENDING"

        # 4. 재승인
        await approve_latest_request(client, agent_id)

        # 5. DEV 확인
        detail = await client.get(f"/api/v1/agents/{agent_id}")
        assert detail.json()["status"] == "DEV"
        assert detail.json()["agent_name"] == "보완된 이름"

        # 6. 이력 2건 확인 (반려된 신규 신청 1건 + 재신청 승인 1건)
        history = await client.get(f"/api/v1/agents/{agent_id}/history")
        assert len(history.json()) == 2

    async def test_반려_반려사유없음_422(self, client: AsyncClient):
        """POST /api/v1/admin/approvals/{id}/reject - reject_reason 누락 → 422"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        target = await get_wait_request_for_agent(client, agent["agent_id"])

        response = await client.post(
            f"/api/v1/admin/approvals/{target['request_id']}/reject",
            json={"processed_by": "admin001"},
        )
        assert response.status_code == 422


# ─────────────────────────────────────────────
# 시나리오 B: 사용자 취소 → 재신청
# ─────────────────────────────────────────────

class TestScenarioB_CancelReapply:
    """시나리오 B: 사용자 취소 → 재신청"""

    async def test_취소_재신청_전체흐름(self, client: AsyncClient):
        """신규 신청 → 취소 → 재신청 전체 흐름"""
        user_id = unique_user()
        # 1. 신규 신청
        agent = await create_test_agent(client, "취소 테스트", user_id)
        agent_id = agent["agent_id"]

        # 2. 취소
        cancel_resp = await client.post(
            f"/api/v1/agents/{agent_id}/cancel",
            headers={"x-user-id": user_id},
        )
        assert cancel_resp.json()["status"] == "CANCELLED"

        # 3. 관리자 큐에서 해당 에이전트의 요청이 WAIT 상태가 아님
        target = await get_wait_request_for_agent(client, agent_id)
        assert target is None

        # 4. 재신청
        reapply_resp = await client.post(
            f"/api/v1/agents/{agent_id}/reapply",
            json={
                "agent_name": "재신청 에이전트",
                "description": "재신청 설명",
                "members": [{"user_id": user_id, "role": "OWNER"}],
            },
            headers={"x-user-id": user_id},
        )
        assert reapply_resp.json()["status"] == "PENDING"

        # 5. 다시 관리자 큐에 나타남
        target2 = await get_wait_request_for_agent(client, agent_id)
        assert target2 is not None
        assert target2["request_type"] == "CREATE"


# ─────────────────────────────────────────────
# 시나리오 C: 자원 추가 신청
# ─────────────────────────────────────────────

class TestScenarioC_Resource:
    """시나리오 C: 운영 중 자원 추가 신청"""

    async def test_자원승인_자원병합(self, client: AsyncClient):
        """RESOURCE 승인 시 req_resource가 current_resource에 병합"""
        user_id = unique_user()
        agent_resp = await client.post(
            "/api/v1/agents",
            json={
                "agent_name": "자원 에이전트",
                "description": "설명",
                "members": [{"user_id": user_id, "role": "OWNER"}],
                "req_resource": {"cpu": "2", "memory": "4Gi"},
            },
            headers={"x-user-id": user_id},
        )
        agent_id = agent_resp.json()["agent_id"]
        await approve_latest_request(client, agent_id)

        # 자원 추가 신청
        await client.post(
            f"/api/v1/agents/{agent_id}/resources",
            json={
                "req_resource": {"cpu": "4", "gpu": "1"},
                "request_reason": "GPU 추가 필요",
            },
            headers={"x-user-id": user_id},
        )

        # 자원 승인
        target = await get_wait_request_for_agent(client, agent_id, "RESOURCE")
        await client.post(
            f"/api/v1/admin/approvals/{target['request_id']}/approve",
            json={"processed_by": "admin001"},
        )

        # 자원 병합 확인
        detail = await client.get(f"/api/v1/agents/{agent_id}")
        data = detail.json()
        assert data["status"] == "DEV"
        assert data["sub_status"] is None
        assert data["current_resource"]["cpu"] == "4"
        assert data["current_resource"]["memory"] == "4Gi"
        assert data["current_resource"]["gpu"] == "1"

    async def test_자원반려_DEV유지_서브상태초기화(self, client: AsyncClient):
        """RESOURCE 반려 시 에이전트 DEV 유지, sub_status 초기화"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        await approve_latest_request(client, agent["agent_id"])

        await client.post(
            f"/api/v1/agents/{agent['agent_id']}/resources",
            json={"req_resource": {"cpu": "4"}, "request_reason": "확장"},
            headers={"x-user-id": user_id},
        )

        target = await get_wait_request_for_agent(client, agent["agent_id"], "RESOURCE")
        await client.post(
            f"/api/v1/admin/approvals/{target['request_id']}/reject",
            json={"processed_by": "admin001", "reject_reason": "현재 자원으로 충분"},
        )

        detail = await client.get(f"/api/v1/agents/{agent['agent_id']}")
        assert detail.json()["status"] == "DEV"
        assert detail.json()["sub_status"] is None

    async def test_자원심사중_서비스_지속노출(self, client: AsyncClient):
        """자원 심사 중에도 에이전트는 포탈에 계속 노출"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        await approve_latest_request(client, agent["agent_id"])

        await client.post(
            f"/api/v1/agents/{agent['agent_id']}/resources",
            json={"req_resource": {"cpu": "4"}, "request_reason": "확장"},
            headers={"x-user-id": user_id},
        )

        portal_resp = await client.get("/api/v1/agents")
        portal_ids = [a["agent_id"] for a in portal_resp.json()]
        assert agent["agent_id"] in portal_ids

        # 해당 에이전트의 서브 상태 확인
        detail = await client.get(f"/api/v1/agents/{agent['agent_id']}")
        assert detail.json()["sub_status"] == "RESOURCE_PENDING"

    async def test_자원심사중_추가신청_불가(self, client: AsyncClient):
        """자원 심사 중 또 다른 자원 신청 불가"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        await approve_latest_request(client, agent["agent_id"])

        await client.post(
            f"/api/v1/agents/{agent['agent_id']}/resources",
            json={"req_resource": {"cpu": "4"}, "request_reason": "첫 번째"},
            headers={"x-user-id": user_id},
        )
        response = await client.post(
            f"/api/v1/agents/{agent['agent_id']}/resources",
            json={"req_resource": {"cpu": "8"}, "request_reason": "두 번째"},
            headers={"x-user-id": user_id},
        )
        assert response.status_code == 409


# ─────────────────────────────────────────────
# 시나리오 D: 에이전트 삭제 요청
# ─────────────────────────────────────────────

class TestScenarioD_Delete:
    """시나리오 D: 에이전트 삭제 요청"""

    async def test_삭제승인_DELETED_전환_포탈비노출(self, client: AsyncClient):
        """DELETE 승인 시 DELETED 전환, 포탈 비노출"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        await approve_latest_request(client, agent["agent_id"])
        agent_id = agent["agent_id"]

        # 삭제 요청
        await client.post(
            f"/api/v1/agents/{agent_id}/delete-request",
            json={"request_reason": "서비스 종료"},
            headers={"x-user-id": user_id},
        )

        # 삭제 요청 대기 중에는 포탈에 노출 유지
        portal_resp = await client.get("/api/v1/agents")
        portal_ids = [a["agent_id"] for a in portal_resp.json()]
        assert agent_id in portal_ids

        # 삭제 승인
        target = await get_wait_request_for_agent(client, agent_id, "DELETE")
        del_resp = await client.post(
            f"/api/v1/admin/approvals/{target['request_id']}/approve",
            json={"processed_by": "admin001"},
        )
        assert del_resp.json()["request_status"] == "APPROVED"

        # 에이전트 DELETED 전환
        detail = await client.get(f"/api/v1/agents/{agent_id}")
        assert detail.json()["status"] == "DELETED"

        # 포탈에서 비노출
        portal_after = await client.get("/api/v1/agents")
        portal_ids_after = [a["agent_id"] for a in portal_after.json()]
        assert agent_id not in portal_ids_after

    async def test_삭제반려_DEV복귀(self, client: AsyncClient):
        """DELETE 반려 시 에이전트 DEV 복귀"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        await approve_latest_request(client, agent["agent_id"])
        agent_id = agent["agent_id"]

        await client.post(
            f"/api/v1/agents/{agent_id}/delete-request",
            json={"request_reason": "삭제 요청"},
            headers={"x-user-id": user_id},
        )

        target = await get_wait_request_for_agent(client, agent_id, "DELETE")
        await client.post(
            f"/api/v1/admin/approvals/{target['request_id']}/reject",
            json={"processed_by": "admin001", "reject_reason": "계속 운영 필요"},
        )

        detail = await client.get(f"/api/v1/agents/{agent_id}")
        assert detail.json()["status"] == "DEV"

    async def test_삭제요청취소_승인요청_CANCELLED(self, client: AsyncClient):
        """사용자 삭제 요청 취소 시 대기 중인 DELETE 요청도 CANCELLED"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        await approve_latest_request(client, agent["agent_id"])
        agent_id = agent["agent_id"]

        await client.post(
            f"/api/v1/agents/{agent_id}/delete-request",
            json={"request_reason": "삭제 요청"},
            headers={"x-user-id": user_id},
        )

        cancel_resp = await client.post(
            f"/api/v1/agents/{agent_id}/cancel-delete",
            headers={"x-user-id": user_id},
        )
        assert cancel_resp.json()["status"] == "DEV"

        # 관리자 큐에 해당 에이전트의 DELETE WAIT 요청이 없어야 함
        target = await get_wait_request_for_agent(client, agent_id, "DELETE")
        assert target is None

        # 이력에서 CANCELLED 확인
        history = await client.get(f"/api/v1/agents/{agent_id}/history")
        delete_req = next(
            (h for h in history.json() if h["request_type"] == "DELETE"), None
        )
        assert delete_req is not None
        assert delete_req["request_status"] == "CANCELLED"

    async def test_삭제대기중_수정불가(self, client: AsyncClient):
        """DELETE_PENDING 상태에서 정보 수정 불가 → 409"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        await approve_latest_request(client, agent["agent_id"])
        agent_id = agent["agent_id"]

        await client.post(
            f"/api/v1/agents/{agent_id}/delete-request",
            json={"request_reason": "삭제 요청"},
            headers={"x-user-id": user_id},
        )

        update_resp = await client.patch(
            f"/api/v1/agents/{agent_id}",
            json={"agent_name": "수정 시도"},
            headers={"x-user-id": user_id},
        )
        assert update_resp.status_code == 409

    async def test_삭제대기중_포탈노출_유지(self, client: AsyncClient):
        """DELETE_PENDING 상태에서도 포탈에는 계속 노출"""
        user_id = unique_user()
        agent = await create_test_agent(client, user_id=user_id)
        await approve_latest_request(client, agent["agent_id"])
        agent_id = agent["agent_id"]

        await client.post(
            f"/api/v1/agents/{agent_id}/delete-request",
            json={"request_reason": "삭제 요청"},
            headers={"x-user-id": user_id},
        )

        portal_resp = await client.get("/api/v1/agents")
        portal_ids = [a["agent_id"] for a in portal_resp.json()]
        assert agent_id in portal_ids


# ─────────────────────────────────────────────
# 복합 시나리오 테스트
# ─────────────────────────────────────────────

class TestComplexScenarios:
    """복합 시나리오 - 여러 에이전트의 동시 심사"""

    async def test_다중_에이전트_독립심사(self, client: AsyncClient):
        """여러 에이전트의 신청이 서로 독립적으로 처리됨"""
        user_a, user_b = unique_user(), unique_user()
        agent1 = await create_test_agent(client, "에이전트 1", user_a)
        agent2 = await create_test_agent(client, "에이전트 2", user_b)

        # agent1만 승인
        await approve_latest_request(client, agent1["agent_id"])

        # agent1은 DEV, agent2는 PENDING
        detail1 = await client.get(f"/api/v1/agents/{agent1['agent_id']}")
        detail2 = await client.get(f"/api/v1/agents/{agent2['agent_id']}")
        assert detail1.json()["status"] == "DEV"
        assert detail2.json()["status"] == "PENDING"

        # 포탈에 agent1은 있고 agent2는 없음
        portal_resp = await client.get("/api/v1/agents")
        portal_ids = [a["agent_id"] for a in portal_resp.json()]
        assert agent1["agent_id"] in portal_ids
        assert agent2["agent_id"] not in portal_ids

    async def test_전체_생애주기_시나리오(self, client: AsyncClient):
        """신청 → 승인 → 자원추가 → 자원승인 → 삭제요청 → 삭제승인 전체 흐름"""
        user_id = unique_user()

        # 1단계: 신규 신청
        agent = await create_test_agent(client, "전체 생애주기", user_id)
        agent_id = agent["agent_id"]

        # 2단계: 승인 → DEV
        await approve_latest_request(client, agent_id)
        detail = await client.get(f"/api/v1/agents/{agent_id}")
        assert detail.json()["status"] == "DEV"

        # 3단계: 자원 추가 신청
        await client.post(
            f"/api/v1/agents/{agent_id}/resources",
            json={"req_resource": {"gpu": "1"}, "request_reason": "GPU 추가"},
            headers={"x-user-id": user_id},
        )

        # 4단계: 자원 승인
        target_res = await get_wait_request_for_agent(client, agent_id, "RESOURCE")
        await client.post(
            f"/api/v1/admin/approvals/{target_res['request_id']}/approve",
            json={"processed_by": "admin001"},
        )

        # 5단계: 삭제 요청
        await client.post(
            f"/api/v1/agents/{agent_id}/delete-request",
            json={"request_reason": "서비스 종료"},
            headers={"x-user-id": user_id},
        )

        # 6단계: 삭제 승인
        target_del = await get_wait_request_for_agent(client, agent_id, "DELETE")
        await client.post(
            f"/api/v1/admin/approvals/{target_del['request_id']}/approve",
            json={"processed_by": "admin001"},
        )

        # 최종 상태: DELETED
        final = await client.get(f"/api/v1/agents/{agent_id}")
        assert final.json()["status"] == "DELETED"

        # 전체 이력: CREATE + RESOURCE + DELETE = 3건
        history = await client.get(f"/api/v1/agents/{agent_id}/history")
        assert len(history.json()) == 3
        types = {h["request_type"] for h in history.json()}
        assert types == {"CREATE", "RESOURCE", "DELETE"}
