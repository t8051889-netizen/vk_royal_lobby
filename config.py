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

_s = chr(47)

ACTIVE_CHAT_LINKS = (
    f"💎 Royal Актив | Взаимный топ (главная рабочая площадка для постов):\n"
    f"https:{_s}{_s}vk.me{_s}join{_s}CA_RzRmXDdO8PBmKEC7lGZ8DU{_s}yEsEpIg3A=\n\n"
    f"💬 Royal Lounge | Нетворкинг (болталка для общения, знакомств и вопросов):\n"
    f"https:{_s}{_s}vk.me{_s}join{_s}d0bufDi_b31{_s}ROYj_D{_s}6PUNXCnDN_r{_s}ZpLk=\n\n"
    f"📢 Royal ADV | News (новости, графики проверок и важные объявления):\n"
    f"https:{_s}{_s}vk.me{_s}join{_s}csNkbNXLamqH_arAA_WnAV_tkbo2YAX1Iog="
)

LIGHT_CHAT_LINKS = (
    f"🕊 Royal Light | Взаимный актив:\n"
    f"https:{_s}{_s}vk.me{_s}join{_s}Skd1rkwCUkfann1teW3bEaIGn6L2Tmdam6w="
)

REPOST_CHAT_BLOCK = (
    f"🔄 Royal Repost ♻️ | Шеринг (чат для обмена репостами):\n"
    f"https:{_s}{_s}vk.me{_s}join{_s}mDD24vc8coXvomWgu5TCmHxKr7GBV2sjzLI="
)

WELCOME_TEXT = (
    "@id{uid} ({name}), добро пожаловать в приёмную клуба Royal ADV! 🌸✨\n"
    "Мы рады новым живым страничкам и сообществам, готовым к тёплой и честной взаимной поддержке в ВК 🫶🏼\n\n"
    "Выберите формат участия, который вам подходит (от выбора зависит список на подписку):\n"
    "💎 Royal ADV | Актив — основной чат со строгим графиком (пн, вт, чт, пт — до 2 постов, сб — 1) и контролем бота.\n"
    "🕊 Royal Light | Взаимный актив — круглосуточный чат без дедлайнов и отчётов бота по цепочке взаимности (правило 5 постов).\n"
    "👑 Оба чата сразу — максимальные охваты и поддержка во всех ветках клуба.\n\n"
    "👇 Нажмите на нужную кнопку ниже, чтобы получить свой список для подписок:"
)
