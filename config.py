import os

GROUP_TOKEN = os.getenv("BOT_TOKEN") or os.getenv("VK_COMMUNITY_TOKEN") or os.getenv("GROUP_TOKEN", "")
USER_TOKEN = os.getenv("USER_TOKEN", "")

# ID администраторов (через запятую в переменной ADMIN_IDS на Bothost или напрямую здесь)
_env_admins = os.getenv("ADMIN_IDS", "524426501")
ADMIN_IDS = [int(x.strip()) for x in _env_admins.split(",") if x.strip().isdigit()]

# ID бесед (peer_id для группового бота начинается с 2000000000)
LOBBY_PEER_ID = int(os.getenv("LOBBY_PEER_ID", "2000000020"))        # Чат приёмной
ADMIN_PEER_ID = int(os.getenv("ADMIN_PEER_ID", "2000000016"))        # Закрытый админ-чат
ACTIVE_CHAT_PEER_ID = int(os.getenv("ACTIVE_CHAT_PEER_ID", "2000000015"))  # Чат Royal Актив
LIGHT_CHAT_PEER_ID = int(os.getenv("LIGHT_CHAT_PEER_ID", "2000000017"))    # Чат Royal Light

# Ссылки-приглашения в рабочие чаты (выдаются ПОСЛЕ того, как участник скинет ссылку на своё сообщество)
ACTIVE_CHAT_LINKS = (
    "💎 Чат Royal ADV | Актив:\n"
    "https://vk.me"
)

LIGHT_CHAT_LINKS = (
    "🕊 Чат Royal Light:\n"
    "https://vk.me"
)

REPOST_CHAT_BLOCK = (
    "📢 Чат взаимопиара и репостов:\n"
    "https://vk.me"
)

WELCOME_TEXT = (
    "👋 Добро пожаловать в клуб взаимоподдержки Royal ADV, @id{uid} ({name})!\n\n"
    "Выберите ниже формат участия, чтобы получить список каналов для подписки 👇"
)
