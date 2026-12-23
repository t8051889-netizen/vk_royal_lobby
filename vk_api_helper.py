import re
from typing import List, Dict, Any, Tuple, Optional
from vkbottle import API
from config import GROUP_TOKEN, USER_TOKEN

group_api = API(token=GROUP_TOKEN)
user_api = API(token=USER_TOKEN) if USER_TOKEN else group_api

async def get_user_name(user_id: int) -> str:
    try:
        users = await group_api.users.get(user_ids=[user_id])
        if users:
            return f"{users[0].first_name} {users[0].last_name}"
    except Exception:
        pass
    return f"id{user_id}"

async def resolve_vk_link(raw_url: str) -> Optional[Tuple[int, str, str]]:
    slash = chr(47)
    clean = raw_url.strip().split()[0]
    screen = re.sub(r"^https?://(?:m\.)?vk\.(?:com|ru)/", "", clean).split("?")[0].split("/")[0]
    if not screen:
        return None

    if screen.startswith("id") and screen[2:].isdigit():
        uid = int(screen[2:])
        return uid, "user", f"https:{slash}{slash}vk.ru{slash}id{uid}"

    if screen.startswith(("club", "public")) and re.sub(r"^(club|public)", "", screen).isdigit():
        gid = int(re.sub(r"^(club|public)", "", screen))
        return gid, "group", f"https:{slash}{slash}vk.ru{slash}club{gid}"

    try:
        res = await group_api.utils.resolve_screen_name(screen_name=screen)
        if res:
            t_val = res.type.value
            oid = int(res.object_id)
            if t_val == "user":
                return oid, "user", f"https:{slash}{slash}vk.ru{slash}id{oid}"
            elif t_val in ("group", "page", "event"):
                return oid, "group", f"https:{slash}{slash}vk.ru{slash}club{oid}"
    except Exception:
        pass
    return None

async def verify_user_subscriptions(user_id: int, targets: List[Dict[str, Any]]):
    missing_groups = []
    manual_users = []
    verified_items = []

    for item in targets:
        if item.get("status") not in ("active", "активен", None, ""):
            continue
        tid = int(item["target_id"])
        ttype = item["target_type"]
        if ttype == "user":
            manual_users.append(item)
            continue
        try:
            is_mem = await user_api.groups.is_member(group_id=tid, user_id=user_id)
            if int(is_mem) == 1:
                verified_items.append(item)
            else:
                missing_groups.append(item)
        except Exception:
            missing_groups.append(item)

    return missing_groups, manual_users, verified_items
