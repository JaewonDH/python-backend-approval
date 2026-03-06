from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.agent.repository import agent_member_repo, agent_repo
from app.domains.agent.schemas import (
    AgentCreate,
    AgentReapplyRequest,
    AgentUpdate,
    DeleteRequest,
    ResourceAddRequest,
)
from app.domains.approval.repository import approval_repo


class AgentService:
    """에이전트 서비스 - 생애주기 시나리오 처리"""

    async def get_portal_agents(self, db: AsyncSession):
        """공용 포탈 에이전트 목록 조회 (DEV, DELETE_PENDING 상태만 노출)"""
        return await agent_repo.get_all_active_async(db)

    async def get_my_agents(self, db: AsyncSession, user_id: str):
        """마이페이지 - 내 에이전트 전체 조회 (모든 상태 포함)"""
        return await agent_repo.get_my_agents_async(db, user_id)

    async def get_agent_detail(self, db: AsyncSession, agent_id: str):
        """에이전트 상세 조회 (멤버 포함)"""
        agent = await agent_repo.get_with_members_async(db, agent_id)
        if not agent:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="에이전트를 찾을 수 없습니다.",
            )
        return agent

    async def create_agent(
        self, db: AsyncSession, data: AgentCreate, requester_id: str
    ):
        """
        시나리오 A: 신규 에이전트 신청
        - 에이전트 생성 (PENDING 상태)
        - 참여 개발자 등록
        - 승인 요청 내역 생성 (CREATE 타입)
        """
        # OWNER 멤버 필수 검증
        owner_count = sum(1 for m in data.members if m.role == "OWNER")
        if owner_count == 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="OWNER 권한의 멤버가 최소 1명 필요합니다.",
            )

        # 에이전트 생성
        agent = await agent_repo.create_async(
            db,
            agent_name=data.agent_name,
            description=data.description,
            status="PENDING",
            created_by=requester_id,
        )

        # 멤버 등록
        await agent_member_repo.replace_members_async(
            db,
            agent.agent_id,
            [m.model_dump() for m in data.members],
        )

        # 신청 시점 스냅샷 구성 (이력 추적 및 Diff 비교용)
        snapshot = {
            "agent_name": data.agent_name,
            "description": data.description,
            "members": [m.model_dump() for m in data.members],
            "req_resource": data.req_resource,
            "request_reason": data.request_reason,
        }

        # 승인 요청 이력 생성
        await approval_repo.create_async(
            db,
            agent_id=agent.agent_id,
            request_type="CREATE",
            request_status="WAIT",
            request_payload=snapshot,
            request_reason=data.request_reason,
            req_resource=data.req_resource,
            requested_by=requester_id,
        )

        return await agent_repo.get_with_members_async(db, agent.agent_id)

    async def cancel_agent(
        self, db: AsyncSession, agent_id: str, user_id: str
    ):
        """
        시나리오 B: 신청 취소
        - PENDING 상태에서만 취소 가능
        - 관리자 심사 목록에서 제거
        """
        agent = await self._get_agent_or_404(db, agent_id)
        self._check_membership(agent, user_id)

        if agent.status != "PENDING":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="승인 대기 중인 에이전트만 취소할 수 있습니다.",
            )

        # 대기 중인 CREATE 요청 취소 처리
        pending_request = await approval_repo.get_pending_by_agent_and_type_async(
            db, agent_id, "CREATE"
        )
        if pending_request:
            await approval_repo.update_async(
                db,
                pending_request,
                request_status="CANCELLED",
                processed_at=datetime.now(),
            )

        return await agent_repo.update_status_async(db, agent, "CANCELLED")

    async def reapply_agent(
        self,
        db: AsyncSession,
        agent_id: str,
        data: AgentReapplyRequest,
        requester_id: str,
    ):
        """
        시나리오 A/B: 반려/취소 후 재신청
        - REJECTED 또는 CANCELLED 상태에서만 가능
        - 기존 데이터 업데이트 후 PENDING 으로 전환
        - 새 승인 요청 이력 생성 (Append-only)
        """
        agent = await self._get_agent_or_404(db, agent_id)
        self._check_membership(agent, user_id=requester_id)

        if agent.status not in ("REJECTED", "CANCELLED"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="반려되거나 취소된 에이전트만 재신청할 수 있습니다.",
            )

        # 에이전트 정보 업데이트
        await agent_repo.update_async(
            db,
            agent,
            agent_name=data.agent_name,
            description=data.description,
            status="PENDING",
            sub_status=None,
        )

        # 멤버 교체
        await agent_member_repo.replace_members_async(
            db,
            agent_id,
            [m.model_dump() for m in data.members],
        )

        # 재신청 시점 스냅샷 구성 (기존 데이터와 Diff 비교 가능)
        snapshot = {
            "agent_name": data.agent_name,
            "description": data.description,
            "members": [m.model_dump() for m in data.members],
            "req_resource": data.req_resource,
            "request_reason": data.request_reason,
        }

        # 새 승인 요청 이력 추가 (Append-only)
        await approval_repo.create_async(
            db,
            agent_id=agent_id,
            request_type="CREATE",
            request_status="WAIT",
            request_payload=snapshot,
            request_reason=data.request_reason,
            req_resource=data.req_resource,
            requested_by=requester_id,
        )

        return await agent_repo.get_with_members_async(db, agent_id)

    async def request_resource(
        self,
        db: AsyncSession,
        agent_id: str,
        data: ResourceAddRequest,
        requester_id: str,
    ):
        """
        시나리오 C: 운영 중 자원 추가 신청
        - DEV 상태이며 sub_status 가 None인 경우에만 신청 가능
        - 에이전트 서비스는 중단 없이 유지 (sub_status = RESOURCE_PENDING)
        """
        agent = await self._get_agent_or_404(db, agent_id)
        self._check_membership(agent, user_id=requester_id)

        if agent.status != "DEV":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="운영 중인 에이전트만 자원 추가 신청이 가능합니다.",
            )
        if agent.sub_status == "RESOURCE_PENDING":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="이미 자원 추가 심사가 진행 중입니다.",
            )

        # 서브 상태 변경 (메인 상태 DEV 유지)
        await agent_repo.update_status_async(db, agent, "DEV", "RESOURCE_PENDING")

        # 자원 추가 신청 시점 스냅샷 구성
        snapshot = {
            "agent_name": agent.agent_name,
            "description": agent.description,
            "current_resource": agent.current_resource,
            "req_resource": data.req_resource,
            "request_reason": data.request_reason,
        }

        # 승인 요청 이력 생성
        await approval_repo.create_async(
            db,
            agent_id=agent_id,
            request_type="RESOURCE",
            request_status="WAIT",
            request_payload=snapshot,
            request_reason=data.request_reason,
            req_resource=data.req_resource,
            requested_by=requester_id,
        )

        return await agent_repo.get_with_members_async(db, agent_id)

    async def request_delete(
        self,
        db: AsyncSession,
        agent_id: str,
        data: DeleteRequest,
        requester_id: str,
    ):
        """
        시나리오 D: 에이전트 삭제 요청
        - DEV 상태에서만 삭제 요청 가능
        - 승인 전까지 포탈 노출 유지 (DELETE_PENDING)
        - 정보 수정은 불가
        """
        agent = await self._get_agent_or_404(db, agent_id)
        self._check_membership(agent, user_id=requester_id)

        if agent.status != "DEV":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="운영 중인 에이전트만 삭제 요청이 가능합니다.",
            )

        # 상태 변경
        await agent_repo.update_status_async(db, agent, "DELETE_PENDING")

        # 삭제 요청 시점 스냅샷 구성
        snapshot = {
            "agent_name": agent.agent_name,
            "description": agent.description,
            "current_resource": agent.current_resource,
            "request_reason": data.request_reason,
        }

        # 승인 요청 이력 생성
        await approval_repo.create_async(
            db,
            agent_id=agent_id,
            request_type="DELETE",
            request_status="WAIT",
            request_payload=snapshot,
            request_reason=data.request_reason,
            requested_by=requester_id,
        )

        return await agent_repo.get_with_members_async(db, agent_id)

    async def cancel_delete_request(
        self, db: AsyncSession, agent_id: str, user_id: str
    ):
        """
        시나리오 D: 삭제 요청 취소
        - DELETE_PENDING 상태에서 사용자가 취소 가능
        """
        agent = await self._get_agent_or_404(db, agent_id)
        self._check_membership(agent, user_id)

        if agent.status != "DELETE_PENDING":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="삭제 대기 중인 에이전트만 삭제 요청을 취소할 수 있습니다.",
            )

        # 대기 중인 DELETE 요청 취소
        pending_request = await approval_repo.get_pending_by_agent_and_type_async(
            db, agent_id, "DELETE"
        )
        if pending_request:
            await approval_repo.update_async(
                db,
                pending_request,
                request_status="CANCELLED",
                processed_at=datetime.now(),
            )

        return await agent_repo.update_status_async(db, agent, "DEV")

    async def update_agent_info(
        self,
        db: AsyncSession,
        agent_id: str,
        data: AgentUpdate,
        user_id: str,
    ):
        """에이전트 정보 수정 - DEV 상태이며 sub_status가 없을 때만 허용"""
        agent = await self._get_agent_or_404(db, agent_id)
        self._check_membership(agent, user_id)

        if agent.status not in ("DEV",) or agent.sub_status is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="현재 상태에서는 에이전트 정보를 수정할 수 없습니다.",
            )

        update_data = data.model_dump(exclude_none=True)
        members = update_data.pop("members", None)

        if update_data:
            await agent_repo.update_async(db, agent, **update_data)

        if members is not None:
            await agent_member_repo.replace_members_async(db, agent_id, members)

        return await agent_repo.get_with_members_async(db, agent_id)

    # ─── 내부 헬퍼 ────────────────────────────────────────
    async def _get_agent_or_404(self, db: AsyncSession, agent_id: str):
        """에이전트 조회 (멤버 포함, 없으면 404) - async 멤버십 검증을 위해 멤버 eager load 필수"""
        agent = await agent_repo.get_with_members_async(db, agent_id)
        if not agent:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="에이전트를 찾을 수 없습니다.",
            )
        return agent

    def _check_membership(self, agent, user_id: str):
        """에이전트 멤버 여부 검증"""
        member_ids = {m.user_id for m in agent.members} if agent.members else set()
        if user_id not in member_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="해당 에이전트에 접근 권한이 없습니다.",
            )


# 서비스 인스턴스
agent_service = AgentService()
