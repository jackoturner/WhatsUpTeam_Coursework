from typing import Literal

RoleValue = Literal["employee", "group_manager", "user_admin", "security_reviewer", "org_admin"]
PRIVILEGED_ROLES = frozenset({"group_manager", "user_admin", "security_reviewer", "org_admin"})
