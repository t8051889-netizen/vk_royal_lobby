import asyncio
import logging
from vkbottle.bot import Bot
from config import GROUP_TOKEN, ADMIN_PEER_ID
import database as db
from handlers import labeler
from vk_api_helper import user_api, get_user_name

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logging.getLogger("vkbottle").setLevel(logging.WARNING)
logger = logging.getLogger("RoyalLobbyBot")

bot = Bot(token=GROUP_TOKEN)
bot.labeler.load(labeler)

async def unsub_checker_loop():
    while True:
        await asyncio.sleep(86400)
        try:
            subs = await db.get_all_active_subscriptions()
            alerts = []
            for s in subs:
                try:
                    ok = await user_api.groups.is_member(group_id=s["target_id"], user_id=s["user_id"])
                    if int(ok) != 1:
                        uname = await get_user_name(s["user_id"])
                        alerts.append(f"• @id{s['user_id']} ({uname}) отписался от {s['url']}")
                except Exception:
                    pass
            if alerts and ADMIN_PEER_ID:
                await bot.api.messages.send(
                    peer_id=ADMIN_PEER_ID,
                    message="⚠️ Проверка подписок: обнаружены отписки:\n\n" + "\n".join(alerts[:30]),
                    random_id=0,
                    dont_parse_links=1,
                )
        except Exception as e:
            logger.error(f"Ошибка фоновой проверки отписок: {e}")

async def on_startup():
    await db.init_db()
    asyncio.create_task(unsub_checker_loop())
    logger.info("RoyalLobbyBot успешно запущен!")

if __name__ == "__main__":
    bot.loop_wrapper.on_startup.append(on_startup())
    bot.run_forever()

