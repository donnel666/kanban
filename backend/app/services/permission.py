# 权限服务层

import asyncio
import os
from typing import Optional

import casbin
from casbin.persist import Adapter

from app.core.logging import get_logger
from app.models import UserRole
from tortoise.exceptions import IntegrityError

from app.models.permission import CasbinRule, ResourceOwner

logger = get_logger(__name__)


class TortoiseAdapter(Adapter):
    """Casbin 的 Tortoise ORM 适配器"""

    def __init__(self):
        pass

    async def load_policy(self, model: casbin.Model) -> None:
        """从数据库加载策略"""
        rules = await CasbinRule.all()
        for rule in rules:
            self._load_policy_line(rule, model)

    def _load_policy_line(self, rule: CasbinRule, model: casbin.Model) -> None:
        """加载单条策略"""
        line = rule.ptype
        values = [rule.v0, rule.v1, rule.v2, rule.v3, rule.v4, rule.v5]
        # 过滤掉 None 值
        values = [v for v in values if v is not None]
        if values:
            line += ", " + ", ".join(values)
        casbin.persist.load_policy_line(line, model)

    async def save_policy(self, model: casbin.Model) -> bool:
        """保存所有策略到数据库（全量替换）"""
        await CasbinRule.all().delete()

        for ptype, ast in model.model.get("p", {}).items():
            for rule in ast.policy:
                await self._save_policy_line(ptype, rule)

        for ptype, ast in model.model.get("g", {}).items():
            for rule in ast.policy:
                await self._save_policy_line(ptype, rule)

        return True

    async def _save_policy_line(self, ptype: str, rule: list) -> None:
        """保存单条策略"""
        data = {"ptype": ptype}
        for i, v in enumerate(rule):
            data[f"v{i}"] = v
        await CasbinRule.create(**data)

    async def add_policy(self, sec: str, ptype: str, rule: list) -> bool:
        """添加策略"""
        data = {"ptype": ptype}
        for i, v in enumerate(rule):
            data[f"v{i}"] = v
        await CasbinRule.create(**data)
        return True

    async def remove_policy(self, sec: str, ptype: str, rule: list) -> bool:
        """删除策略"""
        query = CasbinRule.filter(ptype=ptype)
        for i, v in enumerate(rule):
            query = query.filter(**{f"v{i}": v})
        deleted = await query.delete()
        return deleted > 0

    async def remove_filtered_policy(
        self, sec: str, ptype: str, field_index: int, *field_values
    ) -> bool:
        """删除匹配的策略"""
        query = CasbinRule.filter(ptype=ptype)
        for i, v in enumerate(field_values):
            if v:
                query = query.filter(**{f"v{field_index + i}": v})
        deleted = await query.delete()
        return deleted > 0


class PermissionService:
    """权限服务类"""

    _instance: Optional["PermissionService"] = None
    _enforcer: Optional[casbin.Enforcer] = None
    _initialized: bool = False
    # 使用类方法延迟创建锁，确保线程安全
    _init_lock: Optional[asyncio.Lock] = None
    # 用于保护 _init_lock 创建的锁（懒加载，避免模块导入时创建）
    _lock_creation_lock: Optional[asyncio.Lock] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    @classmethod
    async def _get_init_lock(cls) -> asyncio.Lock:
        """线程安全地获取初始化锁
        
        使用双重懒加载模式，避免在模块导入时创建 asyncio.Lock，
        防止在测试中使用不同事件循环时出现问题。
        """
        if cls._init_lock is None:
            # 懒创建 _lock_creation_lock
            if cls._lock_creation_lock is None:
                cls._lock_creation_lock = asyncio.Lock()
            async with cls._lock_creation_lock:
                # 双重检查
                if cls._init_lock is None:
                    cls._init_lock = asyncio.Lock()
        return cls._init_lock

    @classmethod
    def reset_locks(cls) -> None:
        """重置所有锁（仅用于测试）"""
        cls._init_lock = None
        cls._lock_creation_lock = None

    async def init(self) -> None:
        """初始化 Casbin enforcer
        
        注意：此方法应只在应用启动时调用一次（lifespan 中）
        使用异步锁确保并发安全
        """
        init_lock = await self._get_init_lock()

        async with init_lock:
            # 使用标志位避免重复初始化
            if self._initialized:
                return

            model_path = os.path.join(
                os.path.dirname(os.path.dirname(__file__)),
                "core",
                "casbin_model.conf",
            )
            # 使用同步 Enforcer 并手动管理策略
            # AsyncEnforcer 需要特定的异步适配器，这里使用 Enforcer 配合手动加载
            self._enforcer = casbin.Enforcer(model_path)
            # 从数据库加载策略
            await self._load_policy_from_db()
            # 同步现有管理员用户的全局角色到 Casbin
            await self._sync_existing_admin_roles()
            self._initialized = True
            logger.info("权限服务初始化完成")

    async def _load_policy_from_db(self) -> None:
        """从数据库加载策略到 enforcer"""
        rules = await CasbinRule.all()
        for rule in rules:
            values = [rule.v0, rule.v1, rule.v2, rule.v3, rule.v4, rule.v5]
            values = [v for v in values if v is not None]
            if rule.ptype.startswith("p"):
                self._enforcer.add_policy(*values)
            elif rule.ptype == "g":
                self._enforcer.add_grouping_policy(*values)
            elif rule.ptype == "g2":
                self._enforcer.add_named_grouping_policy("g2", *values)

    async def _sync_existing_admin_roles(self) -> None:
        """同步现有管理员用户的全局角色到 Casbin
        
        在系统启动时检查 User 表中的管理员用户，
        确保他们的全局角色在 Casbin g2 规则中存在。
        这解决了现有管理员用户因缺少 g2 记录而权限检查失败的问题。
        """
        from app.models import User

        # 查询所有系统管理员和普通管理员
        admin_users = await User.filter(
            role__in=[UserRole.SYSTEM_ADMIN, UserRole.ADMIN]
        ).all()

        synced_count = 0
        for user in admin_users:
            role_name = "system_admin" if user.role == UserRole.SYSTEM_ADMIN else "admin"
            # 检查是否已存在 g2 规则
            existing = await CasbinRule.exists(
                ptype="g2", v0=str(user.id), v1=role_name
            )
            if not existing:
                # 创建 g2 规则
                await CasbinRule.create(ptype="g2", v0=str(user.id), v1=role_name)
                # 同步到内存中的 enforcer
                self._enforcer.add_named_grouping_policy("g2", str(user.id), role_name)
                synced_count += 1
                logger.debug(
                    f"同步管理员角色: user_id={user.id}, role={role_name}"
                )
        
        if synced_count > 0:
            logger.info(f"同步了 {synced_count} 个管理员用户的全局角色到 Casbin")

    @property
    def enforcer(self) -> casbin.Enforcer:
        """获取 enforcer"""
        if self._enforcer is None:
            raise RuntimeError("权限服务未初始化，请先调用 init()")
        return self._enforcer

    async def _ensure_initialized(self) -> None:
        """确保服务已初始化（懒初始化）"""
        if not self._initialized:
            await self.init()

    # ============ 全局角色管理 ============

    async def add_global_role(self, user_id: int, role: str) -> bool:
        """添加用户的全局角色（g2 策略）"""
        await self._ensure_initialized()
        return await self._add_g2(str(user_id), role)

    async def _add_g2(self, user_id: str, role: str) -> bool:
        """添加 g2 策略"""
        # 添加到数据库
        _, created = await CasbinRule.get_or_create(
            ptype="g2", v0=user_id, v1=role
        )
        if created:
            # 同步到内存
            self.enforcer.add_named_grouping_policy("g2", user_id, role)
        return created

    async def remove_global_role(self, user_id: int, role: str) -> bool:
        """移除用户的全局角色"""
        await self._ensure_initialized()
        # 从数据库删除
        deleted = await CasbinRule.filter(
            ptype="g2", v0=str(user_id), v1=role
        ).delete()
        if deleted > 0:
            # 同步到内存
            self.enforcer.remove_named_grouping_policy("g2", str(user_id), role)
        return deleted > 0

    async def get_global_roles(self, user_id: int) -> list[str]:
        """获取用户的全局角色列表"""
        await self._ensure_initialized()
        rules = await CasbinRule.filter(ptype="g2", v0=str(user_id)).all()
        return [rule.v1 for rule in rules if rule.v1]

    async def is_system_admin(self, user_id: int) -> bool:
        """检查用户是否是系统管理员"""
        await self._ensure_initialized()
        roles = await self.get_global_roles(user_id)
        return "system_admin" in roles

    # ============ 域内角色管理 ============

    async def add_role_in_domain(
        self, user_id: int, role: str, domain: str
    ) -> bool:
        """在域内添加用户角色（g 策略）"""
        await self._ensure_initialized()
        # 添加到数据库
        _, created = await CasbinRule.get_or_create(
            ptype="g", v0=str(user_id), v1=role, v2=domain
        )
        if created:
            # 同步到内存
            self.enforcer.add_named_grouping_policy("g", str(user_id), role, domain)
        return created

    async def remove_role_in_domain(
        self, user_id: int, role: str, domain: str
    ) -> bool:
        """在域内移除用户角色"""
        await self._ensure_initialized()
        # 从数据库删除
        deleted = await CasbinRule.filter(
            ptype="g", v0=str(user_id), v1=role, v2=domain
        ).delete()
        if deleted > 0:
            # 同步到内存
            self.enforcer.remove_named_grouping_policy("g", str(user_id), role, domain)
        return deleted > 0

    async def get_roles_in_domain(self, user_id: int, domain: str) -> list[str]:
        """获取用户在域内的角色"""
        await self._ensure_initialized()
        rules = await CasbinRule.filter(
            ptype="g", v0=str(user_id), v2=domain
        ).all()
        return [rule.v1 for rule in rules if rule.v1]

    async def get_users_in_domain_with_role(
        self, role: str, domain: str
    ) -> list[int]:
        """获取域内具有指定角色的用户"""
        await self._ensure_initialized()
        rules = await CasbinRule.filter(ptype="g", v1=role, v2=domain).all()
        return [int(rule.v0) for rule in rules if rule.v0]

    # ============ 团队域操作快捷方法 ============

    async def add_team_admin(self, user_id: int, team_id: int) -> bool:
        """添加团队管理员"""
        await self._ensure_initialized()
        return await self.add_role_in_domain(
            user_id, "team_admin", f"team_{team_id}"
        )

    async def remove_team_admin(self, user_id: int, team_id: int) -> bool:
        """移除团队管理员"""
        await self._ensure_initialized()
        return await self.remove_role_in_domain(
            user_id, "team_admin", f"team_{team_id}"
        )

    async def add_team_member(self, user_id: int, team_id: int) -> bool:
        """添加团队成员"""
        await self._ensure_initialized()
        return await self.add_role_in_domain(
            user_id, "member", f"team_{team_id}"
        )

    async def remove_team_member(self, user_id: int, team_id: int) -> bool:
        """移除团队成员"""
        await self._ensure_initialized()
        return await self.remove_role_in_domain(
            user_id, "member", f"team_{team_id}"
        )

    async def is_team_admin(self, user_id: int, team_id: int) -> bool:
        """检查用户是否是团队管理员"""
        await self._ensure_initialized()
        if await self.is_system_admin(user_id):
            return True
        roles = await self.get_roles_in_domain(user_id, f"team_{team_id}")
        return "team_admin" in roles

    # ============ 看板域操作快捷方法 ============

    async def add_board_admin(self, user_id: int, board_id: int) -> bool:
        """添加看板管理员"""
        await self._ensure_initialized()
        return await self.add_role_in_domain(
            user_id, "board_admin", f"board_{board_id}"
        )

    async def remove_board_admin(self, user_id: int, board_id: int) -> bool:
        """移除看板管理员"""
        await self._ensure_initialized()
        return await self.remove_role_in_domain(
            user_id, "board_admin", f"board_{board_id}"
        )

    async def is_board_admin(self, user_id: int, board_id: int) -> bool:
        """检查用户是否是看板管理员"""
        await self._ensure_initialized()
        if await self.is_system_admin(user_id):
            return True
        roles = await self.get_roles_in_domain(user_id, f"board_{board_id}")
        return "board_admin" in roles

    # ============ 资源所有者管理 ============

    async def add_resource_owner(
        self,
        user_id: int,
        resource_type: str,
        resource_id: int,
        using_db=None,
    ) -> None:
        """添加资源所有者记录"""
        await self._ensure_initialized()
        query = ResourceOwner.filter(
            user_id=user_id,
            resource_type=resource_type,
            resource_id=resource_id,
        )
        if using_db is not None:
            query = query.using_db(using_db)
        existed = await query.first()
        if not existed:
            try:
                if using_db is not None:
                    await ResourceOwner.create(
                        user_id=user_id,
                        resource_type=resource_type,
                        resource_id=resource_id,
                        using_db=using_db,
                    )
                else:
                    await ResourceOwner.create(
                        user_id=user_id,
                        resource_type=resource_type,
                        resource_id=resource_id,
                    )
            except IntegrityError:
                # 并发下可能同时插入，忽略重复写入
                pass
        logger.debug(
            f"添加资源所有者: user={user_id}, type={resource_type}, id={resource_id}"
        )

    async def remove_resource_owner(
        self, user_id: int, resource_type: str, resource_id: int
    ) -> bool:
        """移除资源所有者记录"""
        await self._ensure_initialized()
        deleted = await ResourceOwner.filter(
            user_id=user_id,
            resource_type=resource_type,
            resource_id=resource_id,
        ).delete()
        return deleted > 0

    async def is_resource_owner(
        self, user_id: int, resource_type: str, resource_id: int
    ) -> bool:
        """检查用户是否是资源所有者"""
        await self._ensure_initialized()
        return await ResourceOwner.exists(
            user_id=user_id,
            resource_type=resource_type,
            resource_id=resource_id,
        )

    async def get_owned_resources(
        self, user_id: int, resource_type: Optional[str] = None
    ) -> list[int]:
        """获取用户拥有的资源 ID 列表"""
        await self._ensure_initialized()
        query = ResourceOwner.filter(user_id=user_id)
        if resource_type:
            query = query.filter(resource_type=resource_type)
        records = await query.all()
        return [r.resource_id for r in records]

    # ============ 策略管理 ============

    async def add_policy(
        self, sub: str, dom: str, obj: str, act: str
    ) -> bool:
        """添加策略"""
        await self._ensure_initialized()
        # 添加到数据库
        _, created = await CasbinRule.get_or_create(
            ptype="p", v0=sub, v1=dom, v2=obj, v3=act
        )
        if created:
            # 同步到内存
            self.enforcer.add_policy(sub, dom, obj, act)
        return created

    async def remove_policy(
        self, sub: str, dom: str, obj: str, act: str
    ) -> bool:
        """移除策略"""
        await self._ensure_initialized()
        # 从数据库删除
        deleted = await CasbinRule.filter(
            ptype="p", v0=sub, v1=dom, v2=obj, v3=act
        ).delete()
        if deleted > 0:
            # 同步到内存
            self.enforcer.remove_policy(sub, dom, obj, act)
        return deleted > 0

    # ============ 权限检查 ============

    async def enforce(
        self, user_id: int, domain: str, resource: str, action: str
    ) -> bool:
        """检查权限"""
        await self._ensure_initialized()
        # 系统管理员拥有所有权限
        if await self.is_system_admin(user_id):
            return True
        return self.enforcer.enforce(str(user_id), domain, resource, action)

    async def check_permission(
        self,
        user_id: int,
        resource_type: str,
        resource_id: int,
        action: str,
    ) -> bool:
        """检查用户对资源的操作权限

        权限检查顺序：
        1. 系统管理员 -> 通过
        2. 资源所有者 -> 通过
        3. Casbin 策略检查
        """
        await self._ensure_initialized()
        # 系统管理员拥有所有权限
        if await self.is_system_admin(user_id):
            return True

        # 检查资源所有者权限
        if await self.is_resource_owner(user_id, resource_type, resource_id):
            return True

        # 使用 Casbin 检查域内权限
        domain = f"{resource_type}_{resource_id}"
        return self.enforcer.enforce(
            str(user_id), domain, resource_type, action
        )

    async def check_team_permission(
        self, user_id: int, team_id: int, action: str
    ) -> bool:
        """检查团队权限"""
        await self._ensure_initialized()
        return await self.check_permission(user_id, "team", team_id, action)

    async def check_board_permission(
        self, user_id: int, board_id: int, action: str
    ) -> bool:
        """检查看板权限"""
        await self._ensure_initialized()
        return await self.check_permission(user_id, "board", board_id, action)

    async def check_task_permission(
        self, user_id: int, task_id: int, action: str
    ) -> bool:
        """检查任务权限"""
        await self._ensure_initialized()
        return await self.check_permission(user_id, "task", task_id, action)

    # ============ 用户权限数据获取 ============

    async def get_user_permissions(self, user_id: int) -> dict:
        """获取用户的权限数据（用于前端）"""
        await self._ensure_initialized()
        from app.models import User

        user = await User.get_or_none(id=user_id)
        if not user:
            return {}

        # 全局角色
        global_role = user.role.value

        # 团队角色映射
        team_roles = {}
        team_rules = await CasbinRule.filter(ptype="g", v0=str(user_id)).all()
        for rule in team_rules:
            if rule.v2 and rule.v2.startswith("team_"):
                team_id = int(rule.v2.replace("team_", ""))
                team_roles[team_id] = rule.v1

        # 资源所有者列表
        owned_resources = {
            "teams": await self.get_owned_resources(user_id, "team"),
            "boards": await self.get_owned_resources(user_id, "board"),
            "tasks": await self.get_owned_resources(user_id, "task"),
            "subtasks": await self.get_owned_resources(user_id, "subtask"),
        }

        return {
            "globalRole": global_role,
            "teamRoles": team_roles,
            "ownedResources": owned_resources,
        }

    async def reload_policy(self) -> None:
        """重新加载策略"""
        await self._ensure_initialized()
        # 清空内存中的策略
        self.enforcer.clear_policy()
        # 从数据库重新加载
        await self._load_policy_from_db()
        logger.info("权限策略已重新加载")

    # ============ 创建者权限自动处理 ============

    async def handle_team_created(self, user_id: int, team_id: int) -> None:
        """处理团队创建后的权限设置"""
        await self._ensure_initialized()
        await self.add_resource_owner(user_id, "team", team_id)
        await self.add_team_admin(user_id, team_id)
        logger.info(f"团队创建权限设置完成: user={user_id}, team={team_id}")

    async def handle_board_created(self, user_id: int, board_id: int) -> None:
        """处理看板创建后的权限设置"""
        await self._ensure_initialized()
        await self.add_resource_owner(user_id, "board", board_id)
        await self.add_board_admin(user_id, board_id)
        logger.info(f"看板创建权限设置完成: user={user_id}, board={board_id}")

    async def handle_task_created(self, user_id: int, task_id: int) -> None:
        """处理任务创建后的权限设置"""
        await self._ensure_initialized()
        await self.add_resource_owner(user_id, "task", task_id)
        logger.info(f"任务创建权限设置完成: user={user_id}, task={task_id}")

    async def handle_subtask_created(
        self,
        user_id: int,
        subtask_id: int,
        using_db=None,
    ) -> None:
        """处理子任务创建后的权限设置"""
        await self._ensure_initialized()
        await self.add_resource_owner(user_id, "subtask", subtask_id, using_db=using_db)
        logger.info(f"子任务创建权限设置完成: user={user_id}, subtask={subtask_id}")

    # ============ 同步用户全局角色 ============

    async def sync_user_global_role(self, user_id: int, role: UserRole) -> None:
        """同步用户的全局角色到 Casbin"""
        await self._ensure_initialized()
        # 先移除所有全局角色
        await CasbinRule.filter(ptype="g2", v0=str(user_id)).delete()

        # 添加新角色
        if role == UserRole.SYSTEM_ADMIN:
            await self._add_g2(str(user_id), "system_admin")
        elif role == UserRole.ADMIN:
            await self._add_g2(str(user_id), "admin")
        # member 角色不需要添加 g2 策略

        await self.reload_policy()
        logger.info(f"用户全局角色同步完成: user={user_id}, role={role.value}")

    # ============ 资源删除时清理权限 ============

    async def cleanup_team_permissions(self, team_id: int) -> None:
        """清理团队相关的所有权限（删除团队时调用）"""
        await self._ensure_initialized()
        domain = f"team_{team_id}"
        # 删除该域下的所有角色分配
        deleted = await CasbinRule.filter(ptype="g", v2=domain).delete()
        if deleted > 0:
            await self.reload_policy()
        # 删除团队的 ResourceOwner 记录
        await ResourceOwner.filter(resource_type="team", resource_id=team_id).delete()
        logger.info(f"团队权限清理完成: team={team_id}")

    async def cleanup_board_permissions(self, board_id: int) -> None:
        """清理看板相关的所有权限（删除看板时调用）"""
        await self._ensure_initialized()
        domain = f"board_{board_id}"
        # 删除该域下的所有角色分配
        deleted = await CasbinRule.filter(ptype="g", v2=domain).delete()
        if deleted > 0:
            await self.reload_policy()
        # 删除看板的 ResourceOwner 记录
        await ResourceOwner.filter(resource_type="board", resource_id=board_id).delete()
        logger.info(f"看板权限清理完成: board={board_id}")

    async def cleanup_task_permissions(self, task_id: int) -> None:
        """清理任务相关的所有权限（删除任务时调用）"""
        await self._ensure_initialized()
        # 删除任务的 ResourceOwner 记录
        await ResourceOwner.filter(resource_type="task", resource_id=task_id).delete()
        logger.info(f"任务权限清理完成: task={task_id}")

    async def cleanup_subtask_permissions(self, subtask_id: int) -> None:
        """清理子任务相关的所有权限（删除子任务时调用）"""
        await self._ensure_initialized()
        # 删除子任务的 ResourceOwner 记录
        await ResourceOwner.filter(resource_type="subtask", resource_id=subtask_id).delete()
        logger.info(f"子任务权限清理完成: subtask={subtask_id}")


# 单例实例
permission_service = PermissionService()
