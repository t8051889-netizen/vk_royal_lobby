import json
import logging
from typing import Dict, Any
from vkbottle import Keyboard, KeyboardButtonColor, Callback
from vkbottle.bot import BotLabeler, Message, MessageEvent
from vkbottle_types.events import GroupEventType

import database as db
from config import (
    LOBBY_PEER_ID,
    ADMIN_PEER_ID,
    ACTIVE_CHAT_PEER_ID,
    LIGHT_CHAT_PEER_ID,
    ADMIN_IDS,
    ACTIVE_CHAT_LINKS,
    LIGHT_CHAT_LINKS,
    REPOST_CHAT_BLOCK,
    WELCOME_TEXT,
)
from vk_api_helper import group_api, get_user_name, resolve_vk_link, verify_user_subscriptions

logger = logging.getLogger(__name__)
labeler = BotLabeler()

def get_welcome_keyboard(target_user_id: int) -> str:
    kb = Keyboard(inline=True)
    kb.add(Callback("💎 В Royal Актив", payload={"cmd": "plan", "plan": "active", "uid": target_user_id}), color=KeyboardButtonColor.PRIMARY)
    kb.row()
    kb.add(Callback("🕊 В Royal Light", payload={"cmd": "plan", "plan": "light", "uid": target_user_id}), color=KeyboardButtonColor.POSITIVE)
    kb.row()
    kb.add(Callback("👑 В оба чата", payload={"cmd": "plan", "plan": "both", "uid": target_user_id}), color=KeyboardButtonColor.SECONDARY)
    return kb.get_json()

def get_change_plan_keyboard(target_user_id: int) -> str:
    kb = Keyboard(inline=True)
    kb.add(Callback("🔄 Сменить выбор", payload={"cmd": "change_plan", "uid": target_user_id}), color=KeyboardButtonColor.SECONDARY)
    return kb.get_json()

def get_admin_approve_keyboard(applicant_id: int) -> str:
    kb = Keyboard(inline=True)
    kb.add(Callback("✅ Подтвердить вход", payload={"cmd": "admin_approve", "uid": applicant_id}), color=KeyboardButtonColor.POSITIVE)
    return kb.get_json()

def format_subscription_list(plan: str, data: Dict[str, Any]) -> str:
    plan_titles = {
        "active": "💎 Royal ADV | Актив",
        "light": "🕊 Royal Light | Взаимный актив",
        "both": "👑 Royal ADV | Актив + Royal Light",
    }
    lines = [f"📋 Ваш список для подписки ({plan_titles.get(plan, plan)}):\n"]

    if data["admins"]:
        lines.append("⚜️ Каналы админов:")
        for idx, adm in enumerate(data["admins"], 1):
            status_note = f" ({adm['status']})" if adm["status"] not in ("active", "активен") else ""
            lines.append(f"{idx}. {adm['name']}{status_note} — {adm['url']}")
        lines.append("")

    section_title = "✅ Участники клуба:"
    if plan == "active":
        section_title = "✅ Участники Royal Актив:"
    elif plan == "light":
        section_title = "✅ Участники Royal Light:"

    lines.append(section_title)
    if not data["members"]:
        lines.append("Список участников пока пуст.")
    else:
        for idx, mem in enumerate(data["members"], 1):
            status_note = f" ({mem['status']})" if mem["status"] not in ("active", "активен") else ""
            lines.append(f"{idx}. {mem['name']}{status_note} — {mem['url']}")

    lines.append(
        "\n📌 Инструкция:\n"
        "Не рассылайте ссылку в ЛС — команда подпишется на вас сама.\n"
        "Как подпишитесь на всех, напишите в чат одно слово: ГОТОВО 🚀"
    )
    return "\n".join(lines)

async def finalize_applicant_approval(applicant_id: int, plan: str) -> None:
    """Шаг 1 после проверки подписок: переводит в waiting_link и просит ссылку на сообщество."""
    name = await get_user_name(applicant_id)
    await db.upsert_applicant(applicant_id, status="waiting_link", chosen_plan=plan)

    slash = chr(47)
    ask_link_msg = (
        f"🎉 @id{applicant_id} ({name}), проверка подписок успешно пройдена!\n\n"
        f"🔗 Перед тем как я выдам вам ссылки для входа в рабочие чаты, отправьте ответным сообщением "
        f"прямую ссылку на ваше сообщество или страницу ВК (например: https:{slash}{slash}vk.ru{slash}ваша_ссылка), "
        f"чтобы команда и следующие участники тоже могли на вас подписаться 👇"
    )

    await group_api.messages.send(
        peer_id=LOBBY_PEER_ID,
        message=ask_link_msg,
        random_id=0,
        dont_parse_links=1
    )

async def send_chat_invites_after_link(applicant_id: int, plan: str, channel_url: str) -> None:
    """Шаг 2: после получения и сохранения ссылки на сообщество выдаёт ссылки для входа в чаты."""
    name = await get_user_name(applicant_id)

    if plan == "active":
        links_text = f"{ACTIVE_CHAT_LINKS}\n\n{REPOST_CHAT_BLOCK}"
    elif plan == "light":
        links_text = f"{LIGHT_CHAT_LINKS}\n\n{REPOST_CHAT_BLOCK}"
    else:
        links_text = f"{ACTIVE_CHAT_LINKS}\n\n{LIGHT_CHAT_LINKS}\n\n{REPOST_CHAT_BLOCK}"

    full_msg = (
        f"✅ Ваше сообщество ({channel_url}) добавлено в общую базу клуба — теперь следующие новички будут подписываться и на вас!\n\n"
        f"🎉 @id{applicant_id} ({name}), проверка пройдена! Добро пожаловать в клуб!\n\n"
        f"{links_text}"
    )

    try:
        await group_api.messages.send(
            peer_id=applicant_id,
            message=full_msg,
            random_id=0,
            dont_parse_links=1,
            disable_mentions=False
        )
        await group_api.messages.send(
            peer_id=LOBBY_PEER_ID,
            message=(
                f"✅ @id{applicant_id} ({name}), ваше сообщество ({channel_url}) добавлено в базу клуба!\n"
                f"📩 Ссылки-приглашения для входа в чаты отправлены вам в личные сообщения."
            ),
            random_id=0,
            dont_parse_links=1,
            disable_mentions=False
        )
    except Exception:
        await group_api.messages.send(
            peer_id=LOBBY_PEER_ID,
            message=full_msg,
            random_id=0,
            dont_parse_links=1,
            disable_mentions=False
        )

async def try_delete_message(message: Message) -> None:
    """Удаляет сообщение в чате для всех участников и пишет ошибку в лог, если прав не хватает."""
    if message.action:
        return
    try:
        if message.conversation_message_id:
            await group_api.messages.delete(
                peer_id=message.peer_id,
                cmids=[message.conversation_message_id],
                delete_for_all=1
            )
            logger.info(f"Удалено лишнее сообщение от {message.from_id} в чате {message.peer_id}")
    except Exception as e:
        logger.error(f"Ошибка удаления сообщения (peer_id={message.peer_id}, cmid={message.conversation_message_id}): {e}")

@labeler.message()
async def handle_all_messages(message: Message):
    uid = message.from_id
    if uid < 0:
        return

    text = (message.text or "").strip()
    lower_text = text.lower()
    is_admin = uid in ADMIN_IDS

    # --- 1. ОБРАБОТКА АДМИН-КОМАНД В ЛЮБОМ ЧАТЕ ---
    if is_admin and text.startswith("/"):
        parts = text.split()
        cmd = parts[0].lower()

        if cmd in ("/команды", "/help"):
            await message.answer(
                "🛠 Команды управления RoyalLobbyBot (Бот №3):\n\n"
                "1️⃣ /add [роль] [Название] [ссылка] — добавить канал/страницу в базу (роли: admin, active, light, both)\n"
                "2️⃣ /del [ID или ссылка] — удалить запись из базы подписок\n"
                "3️⃣ /status [ссылка] [статус] — изменить статус канала в списке\n"
                "4️⃣ /list [active|light|both] — показать список каналов и участников в базе\n"
                "5️⃣ /fix_links — исправить битые ссылки в базе данных\n"
                "6️⃣ /approve [@упоминание или ID] — вручную одобрить новичка и запросить у него ссылку на сообщество\n"
                "7️⃣ /start — запустить приветственное сообщение с кнопками выбора"
            )
            return

        if cmd == "/add" and len(parts) >= 4:
            role = parts[1].lower()
            if role not in ("admin", "active", "light", "both"):
                await message.answer("⚠️ Роль должна быть одной из: admin, active, light, both")
                return

            url = parts[-1]
            name = " ".join(parts[2:-1])

            resolved = await resolve_vk_link(url)
            if not resolved:
                await message.answer("⚠️ Не удалось распознать ссылку ВК. Проверьте правильность URL.")
                return

            target_id, target_type, std_url = resolved
            await db.add_member(name=name, url=std_url, target_id=target_id, target_type=target_type, role=role)
            await message.answer(f"✅ Добавлено в базу:\nИмя: {name}\nРоль: {role}\nТип: {target_type}\nID: {target_id}\nURL: {std_url}")
            return

        if cmd == "/import":
            lines = [line.strip() for line in text.splitlines()[1:] if line.strip()]
            if not lines:
                await message.answer("⚠️ Пришлите список строк с новой строки после /import.")
                return

            added_ok = 0
            errors = []
            for line in lines:
                if line.lower().startswith("/add "):
                    line = line[5:].strip()
                l_parts = line.split()
                if len(l_parts) < 3:
                    errors.append(f"Неверный формат: {line}")
                    continue
                role = l_parts[0].lower()
                if role not in ("admin", "active", "light", "both"):
                    errors.append(f"Неизвестная роль ({role}): {line}")
                    continue
                url = l_parts[-1]
                name = " ".join(l_parts[1:-1])
                resolved = await resolve_vk_link(url)
                if not resolved:
                    errors.append(f"Не распознана ссылка: {url}")
                    continue
                target_id, target_type, std_url = resolved
                await db.add_member(name=name, url=std_url, target_id=target_id, target_type=target_type, role=role)
                added_ok += 1

            res_msg = f"✅ Массовый импорт завершён! Добавлено/обновлено записей: {added_ok} из {len(lines)}."
            if errors:
                res_msg += "\n\n⚠️ Ошибки:\n" + "\n".join(errors[:10])
            await message.answer(res_msg, dont_parse_links=1)
            return

        if cmd == "/del" and len(parts) >= 2:
            identifier = parts[1]
            deleted = await db.delete_member(identifier)
            if deleted:
                await message.answer(f"🗑 Запись '{identifier}' удалена из списка.")
            else:
                await message.answer(f"⚠️ Запись '{identifier}' не найдена в базе.")
            return

        if cmd == "/status" and len(parts) >= 3:
            url = parts[1]
            new_status = " ".join(parts[2:])
            updated = await db.update_member_status(url, new_status)
            if updated:
                await message.answer(f"🔄 Статус для {url} обновлён на: «{new_status}».")
            else:
                await message.answer(f"⚠️ Канал {url} не найден в базе.")
            return

        if cmd == "/list":
            plan = parts[1].lower() if len(parts) > 1 and parts[1].lower() in ("active", "light", "both") else "both"
            data = await db.get_members_for_plan(plan)

            lines = [f"📊 Текущий список в базе (фильтр: {plan}):\n"]
            lines.append("⚜️ Админы:")
            for a in data["admins"]:
                lines.append(f"[ID:{a['id']}] {a['name']} ({a['status']}) — {a['url']}")
            lines.append("\n✅ Участники:")
            for m in data["members"]:
                lines.append(f"[ID:{m['id']}] [{m['role']}] {m['name']} ({m['status']}) — {m['url']}")

            await message.answer("\n".join(lines), dont_parse_links=1)
            return

        if cmd == "/fix_links":
            fixed_count = await db.fix_broken_urls()
            await message.answer(f"✅ Исправлено ссылок в базе: {fixed_count} шт. Проверьте через /list.")
            return

        if cmd == "/approve" and len(parts) >= 2:
            raw_user = parts[1]
            digits = "".join([c for c in raw_user.split("|")[0] if c.isdigit()])
            if not digits:
                await message.answer("⚠️ Укажите пользователя через @упоминание или числовой ID.")
                return

            target_uid = int(digits)
            applicant = await db.get_applicant(target_uid)
            plan = applicant["chosen_plan"] if (applicant and applicant["chosen_plan"]) else "both"

            await finalize_applicant_approval(target_uid, plan)
            await message.answer(f"✅ Пользователь @id{target_uid} переведён на этап отправки ссылки на сообщество (тариф {plan}).")
            return

    # --- 2. УВЕДОМЛЕНИЕ О НОВЫХ УЧАСТНИКАХ В АКТИВ И ЛАЙТ ЧАТАХ ---
    if message.peer_id in (ACTIVE_CHAT_PEER_ID, LIGHT_CHAT_PEER_ID) and message.peer_id > 2000000000:
        if message.action and message.action.type.value in ("chat_invite_user", "chat_invite_user_by_link"):
            new_uid = message.action.member_id or message.from_id
            if new_uid > 0:
                chat_title = "💎 Royal Актив" if message.peer_id == ACTIVE_CHAT_PEER_ID else "🕊 Royal Light"
                user_name = await get_user_name(new_uid)
                member_info = await db.get_member_by_owner(new_uid)
                slash = chr(47)

                if member_info and member_info.get("url"):
                    channel_url = member_info["url"]
                else:
                    channel_url = f"https:{slash}{slash}vk.ru{slash}id{new_uid} (ссылку на канал не прислал)"

                notify_text = (
                    f"🎉 У вас новый участник в чате {chat_title}!\n\n"
                    f"👤 Участник: @id{new_uid} ({user_name})\n"
                    f"🔗 Сообщество / страница: {channel_url}"
                )
                await group_api.messages.send(
                    peer_id=ADMIN_PEER_ID,
                    message=notify_text,
                    random_id=0,
                    dont_parse_links=1
                )
        return

    # --- 3. ОБРАБОТКА СООБЩЕНИЙ ТОЛЬКО В ЧАТЕ ПРИЁМНОЙ ---
    if message.peer_id != LOBBY_PEER_ID:
        return

    # Событие входа нового участника в чат приёмной
    if message.action and message.action.type.value in ("chat_invite_user", "chat_invite_user_by_link"):
        new_uid = message.action.member_id or message.from_id
        if new_uid > 0:
            existing = await db.get_applicant(new_uid)
            if existing and existing["status"] == "banned":
                return
            await db.upsert_applicant(new_uid, status="waiting_choice")
            name = await get_user_name(new_uid)
            await message.answer(
                WELCOME_TEXT.format(uid=new_uid, name=name),
                keyboard=get_welcome_keyboard(new_uid),
                disable_mentions=False
            )
        return

    applicant = await db.get_applicant(uid)
    if applicant and applicant["status"] == "banned":
        await try_delete_message(message)
        return

    # Команда /start (для запуска воронки)
    if lower_text == "/start":
        await db.upsert_applicant(uid, status="waiting_choice")
        name = await get_user_name(uid)
        await message.answer(
            WELCOME_TEXT.format(uid=uid, name=name),
            keyboard=get_welcome_keyboard(uid),
            disable_mentions=False
        )
        if not is_admin:
            await try_delete_message(message)
        return

    # Кодовое слово ГОТОВО (в любом регистре) — НЕ удаляем, запускаем проверку
    if lower_text == "готово":
        user_name = await get_user_name(uid)
        if not applicant or applicant["status"] != "waiting_ready":
            await message.answer(
                f"@id{uid} ({user_name}), сначала выберите формат участия по кнопкам выше (или введите /start).",
                disable_mentions=False
            )
            return

        plan = applicant["chosen_plan"]
        sub_data = await db.get_members_for_plan(plan)
        all_targets = sub_data["admins"] + sub_data["members"]

        await message.answer(
            f"⏳ @id{uid} ({user_name}), проверяю ваши подписки, подождите пару секунд...",
            disable_mentions=False
        )

        missing_groups, manual_users, verified_items = await verify_user_subscriptions(uid, all_targets)

        if missing_groups:
            miss_list = "\n".join([f"• {m['name']} — {m['url']}" for m in missing_groups])
            await message.answer(
                f"⚠️ @id{uid} ({user_name}), проверка не пройдена! Вы не подписались на следующие каналы:\n\n"
                f"{miss_list}\n\n"
                f"Подпишитесь на них и снова напишите ГОТОВО.",
                disable_mentions=False
            )
            return

        await db.save_approved_subscriptions(uid, verified_items)

        if manual_users:
            await db.upsert_applicant(uid, status="waiting_admin", chosen_plan=plan)
            users_links = "\n".join([f"• {u['name']} — {u['url']}" for u in manual_users])

            await message.answer(
                f"⏳ @id{uid} ({user_name}), все сообщества проверены ✅! Ожидаем ручную проверку подписки на личные страницы администратором.",
                disable_mentions=False
            )
            await group_api.messages.send(
                peer_id=ADMIN_PEER_ID,
                message=(
                    f"🔔 Новичок @id{uid} ({user_name}) нажал ГОТОВО.\n"
                    f"Сообщества проверены ✅.\n"
                    f"Проверьте вручную подписку на личные страницы:\n{users_links}"
                ),
                keyboard=get_admin_approve_keyboard(uid),
                random_id=0
            )
            return

        await finalize_applicant_approval(uid, plan)
        return

    # Приём ссылки на канал/страницу после проверки подписок (status == 'waiting_link')
    slash = chr(47)
    if applicant and applicant["status"] == "waiting_link":
        user_name = await get_user_name(uid)
        if not (f"vk.com{slash}" in lower_text or f"vk.ru{slash}" in lower_text):
            await message.answer(
                f"🔗 @id{uid} ({user_name}), чтобы получить ссылки на рабочие чаты, сначала отправьте сюда прямую ссылку на ваше сообщество или страницу ВК (например: https:{slash}{slash}vk.ru{slash}ваша_ссылка).",
                disable_mentions=False,
                dont_parse_links=1
            )
            if not is_admin:
                await try_delete_message(message)
            return

        resolved = await resolve_vk_link(text)
        if not resolved:
            await message.answer(
                f"⚠️ @id{uid} ({user_name}), не удалось распознать ссылку. Пожалуйста, отправьте корректную ссылку вида https:{slash}{slash}vk.ru{slash}...",
                disable_mentions=False,
                dont_parse_links=1
            )
            if not is_admin:
                await try_delete_message(message)
            return

        target_id, target_type, std_url = resolved
        plan = applicant["chosen_plan"] or "active"

        await db.add_member(
            name=user_name,
            url=std_url,
            target_id=target_id,
            target_type=target_type,
            role=plan,
            status="active",
            owner_id=uid
        )
        await db.upsert_applicant(uid, status="approved", chosen_plan=plan)
        await send_chat_invites_after_link(uid, plan, std_url)
        return

    # Все остальные сообщения в приёмной (кроме админских) автоматически удаляем
    if not is_admin:
        await try_delete_message(message)

@labeler.raw_event(GroupEventType.MESSAGE_EVENT, dataclass=MessageEvent)
async def handle_callback_buttons(event: MessageEvent):
    payload = event.object.payload or {}
    if isinstance(payload, str):
        payload = json.loads(payload)

    cmd = payload.get("cmd")
    clicker_id = event.object.user_id
    peer_id = event.object.peer_id

    if cmd == "admin_approve":
        if clicker_id not in ADMIN_IDS:
            await group_api.messages.send_message_event_answer(
                event_id=event.object.event_id,
                user_id=clicker_id,
                peer_id=peer_id,
                event_data=json.dumps({"type": "show_snackbar", "text": "⛔ Доступно только администраторам!"})
            )
            return

        applicant_id = payload.get("uid")
        applicant = await db.get_applicant(applicant_id)
        if not applicant or applicant["status"] in ("approved", "waiting_link"):
            await group_api.messages.send_message_event_answer(
                event_id=event.object.event_id,
                user_id=clicker_id,
                peer_id=peer_id,
                event_data=json.dumps({"type": "show_snackbar", "text": "Заявка уже подтверждена."})
            )
            return

        await group_api.messages.send_message_event_answer(
            event_id=event.object.event_id,
            user_id=clicker_id,
            peer_id=peer_id,
            event_data=json.dumps({"type": "show_snackbar", "text": "✅ Вход подтверждён! Запрашиваем ссылку у новичка."})
        )
        await finalize_applicant_approval(applicant_id, applicant["chosen_plan"])
        return

    applicant = await db.get_applicant(clicker_id)
    if applicant and applicant["status"] == "banned":
        await group_api.messages.send_message_event_answer(
            event_id=event.object.event_id,
            user_id=clicker_id,
            peer_id=peer_id,
            event_data=json.dumps({"type": "show_snackbar", "text": "⛔ Вы заблокированы в клубе."})
        )
        return

    target_uid = payload.get("uid")
    if target_uid and clicker_id != target_uid and (applicant and applicant["status"] == "approved"):
        await group_api.messages.send_message_event_answer(
            event_id=event.object.event_id,
            user_id=clicker_id,
            peer_id=peer_id,
            event_data=json.dumps({"type": "show_snackbar", "text": "Эта кнопка предназначена для новичка."})
        )
        return

    if cmd == "change_plan":
        await db.upsert_applicant(clicker_id, status="waiting_choice")
        name = await get_user_name(clicker_id)
        await group_api.messages.send_message_event_answer(
            event_id=event.object.event_id,
            user_id=clicker_id,
            peer_id=peer_id,
            event_data=json.dumps({"type": "show_snackbar", "text": "Выберите новый формат участия"})
        )
        await group_api.messages.send(
            peer_id=peer_id,
            message=WELCOME_TEXT.format(uid=clicker_id, name=name),
            keyboard=get_welcome_keyboard(clicker_id),
            random_id=0
        )
        return

    if cmd == "plan":
        plan = payload.get("plan")
        await db.upsert_applicant(clicker_id, status="waiting_ready", chosen_plan=plan)
        sub_data = await db.get_members_for_plan(plan)
        list_text = format_subscription_list(plan, sub_data)
        clicker_name = await get_user_name(clicker_id)

        await group_api.messages.send_message_event_answer(
            event_id=event.object.event_id,
            user_id=clicker_id,
            peer_id=peer_id,
            event_data=json.dumps({"type": "show_snackbar", "text": "Список сформирован!"})
        )
        await group_api.messages.send(
            peer_id=peer_id,
            message=f"@id{clicker_id} ({clicker_name}), вот ваш список:\n\n{list_text}",
            keyboard=get_change_plan_keyboard(clicker_id),
            random_id=0,
            dont_parse_links=1
        )
