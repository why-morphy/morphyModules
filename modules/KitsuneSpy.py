# -*- coding: utf-8 -*-

# █ █ █ █▄▀ ▄▀█ █▀▄▀█ █▀█ █▀█ █ █
# █▀█ █ █ █ █▀█ █ ▀ █ █▄█ █▀▄ █▄█

# 🔒 Licensed under the GNU GPLv3
# 🌐 https://www.gnu.org/licenses/agpl-3.0.html
# 👤 https://t.me/hikamor


import asyncio
import contextlib
import hashlib
import json
import logging
import os
import re
import shutil
import time
import zipfile
from datetime import datetime

from aiogram.types import InputFile
from pyrogram import Client, enums, filters, types
from pyrogram.errors import FloodWait
from pyrogram.handlers import (
    DeletedMessagesHandler,
    EditedMessageHandler,
    RawUpdateHandler,
    UserStatusHandler,
)
from pyrogram.raw.types import (
    PeerUser,
    UpdateChannelUserTyping,
    UpdateChatUserTyping,
    UpdateReadStories,
    UpdateUserTyping,
)

from .. import loader, utils

logger = logging.getLogger(__name__)

BASE_DIR = os.path.abspath("shizu/__kitsune__")
CACHE_FILE = os.path.join(BASE_DIR, "cache.json")
ONCE_DIR = os.path.join(BASE_DIR, "once")
AVATAR_DIR = os.path.join(BASE_DIR, "avatars")
MEDIA_KINDS = (
    "photo",
    "video",
    "video_note",
    "voice",
    "audio",
    "animation",
    "document",
    "sticker",
)
TTL_KINDS = ("photo", "video", "video_note", "voice", "animation")
# Telegram rejects a caption on these, so their text goes in a separate message
NO_CAPTION = ("sticker", "video_note")
# Bots cannot upload anything larger than this through the Bot API
BOT_UPLOAD_LIMIT = 50 * 1024 * 1024
# How long a deletion notice waits for a media download that is still running
DOWNLOAD_WAIT = 20
TYPING_ACTIONS = {
    "SendMessageTypingAction": "typing",
    "SendMessageRecordAudioAction": "recording a voice message",
    "SendMessageRecordRoundAction": "recording a video message",
    "SendMessageRecordVideoAction": "recording a video",
    "SendMessageUploadPhotoAction": "sending a photo",
    "SendMessageUploadVideoAction": "sending a video",
    "SendMessageUploadDocumentAction": "sending a file",
    "SendMessageUploadAudioAction": "sending audio",
    "SendMessageUploadRoundAction": "sending a video message",
    "SendMessageChooseStickerAction": "choosing a sticker",
    "SendMessageGeoLocationAction": "sharing location",
    "SendMessageChooseContactAction": "sharing a contact",
}
CAPTION_LIMIT = 1024
TEXT_LIMIT = 4096


@loader.module("KitsuneSpy", "hikamoru", 2.2)
class KitsuneSpy(loader.Module):
    """Saves deleted and edited messages and their media (voice and video messages, photos, videos, files) from private chats. Works only while the userbot is online"""

    strings = {
        "deleted": "🗑 <b>{user}</b> deleted a message\n🕔 <i>sent {time}</i>",
        "edited": "✏️ <b>{user}</b> edited a message\n🕔 <i>sent {time}</i>\n\n<b>Before:</b>\n{old}\n\n<b>After:</b>\n{new}",
        "content": "\n\n{}",
        "media_label": "📎 {}",
        "media_in_saved": "💾 The {} is too large for the bot, it is in your Saved Messages",
        "media_failed": "<emoji id=5789837793018515028>⚠️</emoji> The saved {} could not be sent",
        "who_to_black_list": "<emoji id=5971793326599311892>❓</emoji> <b>Who do you want to add to the blacklist?</b> Reply, @username or ID",
        "who_to_unblack_list": "<emoji id=5971793326599311892>❓</emoji> <b>Who do you want to remove from the blacklist?</b> Reply, @username or ID",
        "user_added_to_blacklist": "<emoji id=5370990890095484658>👻</emoji> <b>{} added to the blacklist</b>",
        "user_removed_from_blacklist": "<emoji id=5190498248145515563>🫂</emoji> <b>{} removed from the blacklist</b>",
        "user_not_found": "<emoji id=5789837793018515028>⚠️</emoji> <b>User not found</b>",
        "blacklist": "🃏 <b>Blacklist:</b>\n\n{}",
        "blacklist_empty": "🃏 <b>Blacklist is empty</b>",
        "kitsune_enabled": "<emoji id=5204139459414597710>🕵️‍♀️</emoji> <b>Message tracking enabled</b>",
        "kitsune_disabled": "<emoji id=5204139459414597710>🕵️‍♀️</emoji> <b>Message tracking disabled</b>",
        "cache_cleared": "<emoji id=5870977305857232786>🧹</emoji> <b>Cache cleared</b>",
        "cache_info": "🗃 <b>Saved messages:</b> {}\n🗑 <b>Deleted:</b> {}\n✏️ <b>Edited:</b> {}\n📥 <b>Dumped:</b> {}\n💾 <b>Media:</b> {}\n⏳ <b>Kept for:</b> {}",
        "forever": "forever",
        "export_empty": "📭 <b>Nothing to export</b>",
        "export_building": "📦 <b>Building the archive: {} messages...</b>",
        "export_done": "🦊 KitsuneSpy export · {} messages · {}",
        "dump_start": "📥 <b>Dumping chat history...</b>",
        "dump_progress": "📥 <b>Dumping...</b> saved {}, scanned {}",
        "dump_done": "📥 <b>Dump finished</b>\n🗃 Saved: {}\n🔍 Scanned: {}",
        "dumpall_start": "📥 <b>Dumping all private chats...</b>",
        "dumpall_progress": "📥 <b>Dumping...</b> chats {}, saved {}",
        "dumpall_done": "📥 <b>Dump finished</b>\n💬 Chats: {}\n🗃 Saved: {}\n🔍 Scanned: {}",
        "dumpall_collecting": "📥 <b>Collecting private chats...</b> found {}",
        "dumpall_current": "📥 <b>Dumping:</b> {}\n💬 {}/{} chats · 🗃 saved {}",
        "dumpall_stopped": "🛑 <b>Dump stopped</b>\n💬 Chats: {}\n🗃 Saved: {}\n🔍 Scanned: {}",
        "btn_skip": "⏭ Skip chat",
        "btn_stop": "🛑 Stop",
        "skipping": "⏭ Skipping this chat",
        "stopping": "🛑 Stopping...",
        "flood_wait": "⏳ <b>Flood wait: sleeping {}s...</b>",
        "dump_error": "<emoji id=5789837793018515028>⚠️</emoji> <b>Could not read this chat</b>",
        "story_new": "👁 <b>New views of story #{}</b>\n\n{}",
        "story_hidden": "🫥 <b>Hid from the viewers of story #{}</b>\n\n{}",
        "once_caught": "🔥 <b>View-once {} saved</b>\nFrom {}",
        "act_online": "🟢 {} is now online",
        "act_offline": "⚪️ {} went offline",
        "act_typing": "⌨️ {} — {}",
        "act_typing_group": "⌨️ {} — {} (in a group)",
        "act_online_active": "🟢 {} is online (caught by activity)",
        "prof_header": "✏️ <b>Profile changed</b> — {}",
        "prof_name": "• Name: {} → {}",
        "prof_username": "• Username: {} → {}",
        "prof_avatar": "• 🖼 New profile photo",
        "prof_deleted": "• ☠️ Account deleted",
        "prof_new_avatar": "🖼 New profile photo",
        "watch_added": "👁 <b>Now watching</b> {}",
        "watch_removed": "🙈 <b>Stopped watching</b> {}",
        "watch_empty": "📭 <b>Nobody is being watched</b>",
        "watch_title": "👁 <b>Watched people</b>  (👤 profile · 🟢 activity)",
        "cfg_catch_once": "Intercept view-once / self-destructing media and save it to Saved Messages",
        "cfg_profile_ids": "User IDs to watch for name, username and avatar changes",
        "cfg_profile_interval": "How often to check watched profiles, in seconds",
        "cfg_activity_ids": "User IDs to watch for going online and typing",
        "cfg_notify_online": "Notify when a watched user goes online or offline",
        "cfg_notify_typing": "Notify when a watched user is typing or recording in PM",
        "cfg_notify_reactions": "Notify when someone sets, changes or removes a reaction on your story",
        "cfg_log_my_views": "Log whose stories you viewed yourself",
        "story_react": "💘 <b>Reactions on story #{}</b>\n\n{}",
        "react_set": "• {} reacted {}",
        "react_change": "• {} changed reaction to {}",
        "react_remove": "• {} removed their reaction",
        "react_title": "💘 <b>Reactions on story #{}</b>",
        "react_removed_mark": "removed ❌",
        "react_empty": "📭 <b>No reactions on your stories yet</b>",
        "stats_head": "📊 <b>KitsuneSpy stats</b>\n\n🗃 Saved: {}\n🗑 Deleted: {}\n✏️ Edited: {}\n💾 Media: {}\n📥 Dumped: {}",
        "stats_top_deleted": "🗑 <b>Top by deleted:</b>",
        "stats_top_edited": "✏️ <b>Top by edited:</b>",
        "stats_none": "—",
        "find_usage": "🔎 <b>Usage:</b> <code>kfind text</code>",
        "find_empty": "🔎 <b>Nothing found for</b> <code>{}</code>",
        "find_head": "🔎 <b>{} match(es) for</b> <code>{}</code>",
        "seen_empty": "📭 <b>No viewed stories logged</b> (enable log_my_views)",
        "seen_title": "👀 <b>Stories you viewed</b>",
        "views_title": "👁 <b>Story #{}</b> — {} viewer(s)",
        "views_legend": "\n🫥 = viewed, then hid from the list",
        "views_empty": "📭 <b>No story views recorded yet</b>",
        "hidden_title": "🫥 <b>Viewed story #{}, then hid</b>",
        "hidden_empty": "✅ <b>Nobody hid from your story views</b>",
        "views_cleared": "🧹 <b>Story views cleared</b>",
        "cfg_track_stories": "Watch who views your stories and keep them even if they hide later",
        "cfg_stories_interval": "How often to poll your story viewers, in seconds (lower = better at catching those who hide)",
        "cfg_notify_views": "Send a message when a new person views your story",
        "cfg_persist": "Keep the cache in a file so it survives restarts. It is stored in shizu/__kitsune__, not in the main database",
        "cfg_media_types": "Media types to save: " + ", ".join(MEDIA_KINDS),
        "cfg_ttl": "How many hours to keep messages (0 = forever)",
        "cfg_max_messages": "Maximum number of saved messages (0 = no limit)",
        "cfg_max_media_mb": "Do not save media larger than this size in MB (0 = no limit)",
        "cfg_track_edits": "Notify about edited messages",
    }

    strings_ru = {
        "deleted": "🗑 <b>{user}</b> удалил(а) сообщение\n🕔 <i>отправлено {time}</i>",
        "edited": "✏️ <b>{user}</b> изменил(а) сообщение\n🕔 <i>отправлено {time}</i>\n\n<b>Было:</b>\n{old}\n\n<b>Стало:</b>\n{new}",
        "media_in_saved": "💾 {} слишком большое для бота, файл лежит в твоём «Избранном»",
        "media_failed": "<emoji id=5789837793018515028>⚠️</emoji> Сохранённое медиа ({}) не удалось отправить",
        "who_to_black_list": "<emoji id=5971793326599311892>❓</emoji> <b>Кого добавить в чёрный список?</b> Ответ, @username или ID",
        "who_to_unblack_list": "<emoji id=5971793326599311892>❓</emoji> <b>Кого убрать из чёрного списка?</b> Ответ, @username или ID",
        "user_added_to_blacklist": "<emoji id=5370990890095484658>👻</emoji> <b>{} добавлен(а) в чёрный список</b>",
        "user_removed_from_blacklist": "<emoji id=5190498248145515563>🫂</emoji> <b>{} убран(а) из чёрного списка</b>",
        "user_not_found": "<emoji id=5789837793018515028>⚠️</emoji> <b>Пользователь не найден</b>",
        "blacklist": "🃏 <b>Чёрный список:</b>\n\n{}",
        "blacklist_empty": "🃏 <b>Чёрный список пуст</b>",
        "kitsune_enabled": "<emoji id=5204139459414597710>🕵️‍♀️</emoji> <b>Отслеживание сообщений включено</b>",
        "kitsune_disabled": "<emoji id=5204139459414597710>🕵️‍♀️</emoji> <b>Отслеживание сообщений выключено</b>",
        "cache_cleared": "<emoji id=5870977305857232786>🧹</emoji> <b>Кэш очищен</b>",
        "cache_info": "🗃 <b>Сохранено сообщений:</b> {}\n🗑 <b>Удалённых:</b> {}\n✏️ <b>Изменённых:</b> {}\n📥 <b>Из дампа:</b> {}\n💾 <b>Медиа:</b> {}\n⏳ <b>Хранятся:</b> {}",
        "forever": "бессрочно",
        "export_empty": "📭 <b>Нечего экспортировать</b>",
        "export_building": "📦 <b>Собираю архив: {} сообщений...</b>",
        "export_done": "🦊 Экспорт KitsuneSpy · {} сообщений · {}",
        "dump_start": "📥 <b>Дамплю историю чата...</b>",
        "dump_progress": "📥 <b>Дамплю...</b> сохранено {}, просмотрено {}",
        "dump_done": "📥 <b>Дамп завершён</b>\n🗃 Сохранено: {}\n🔍 Просмотрено: {}",
        "dumpall_start": "📥 <b>Дамплю все личные чаты...</b>",
        "dumpall_progress": "📥 <b>Дамплю...</b> чатов {}, сохранено {}",
        "dumpall_done": "📥 <b>Дамп завершён</b>\n💬 Чатов: {}\n🗃 Сохранено: {}\n🔍 Просмотрено: {}",
        "dumpall_collecting": "📥 <b>Собираю личные чаты...</b> найдено {}",
        "dumpall_current": "📥 <b>Дамплю:</b> {}\n💬 {}/{} чатов · 🗃 сохранено {}",
        "dumpall_stopped": "🛑 <b>Дамп остановлен</b>\n💬 Чатов: {}\n🗃 Сохранено: {}\n🔍 Просмотрено: {}",
        "btn_skip": "⏭ Пропустить чат",
        "btn_stop": "🛑 Остановить",
        "skipping": "⏭ Пропускаю этот чат",
        "stopping": "🛑 Останавливаю...",
        "flood_wait": "⏳ <b>Флуд-лимит: жду {}с...</b>",
        "dump_error": "<emoji id=5789837793018515028>⚠️</emoji> <b>Не удалось прочитать этот чат</b>",
        "story_new": "👁 <b>Новые просмотры истории #{}</b>\n\n{}",
        "story_hidden": "🫥 <b>Скрылись из зрителей истории #{}</b>\n\n{}",
        "once_caught": "🔥 <b>Одноразовое медиа ({}) сохранено</b>\nОт {}",
        "act_online": "🟢 {} сейчас в сети",
        "act_offline": "⚪️ {} вышел(а) из сети",
        "act_typing": "⌨️ {} — {}",
        "act_typing_group": "⌨️ {} — {} (в группе)",
        "act_online_active": "🟢 {} в сети (по активности)",
        "prof_header": "✏️ <b>Профиль изменён</b> — {}",
        "prof_name": "• Имя: {} → {}",
        "prof_username": "• Юзернейм: {} → {}",
        "prof_avatar": "• 🖼 Новое фото профиля",
        "prof_deleted": "• ☠️ Аккаунт удалён",
        "prof_new_avatar": "🖼 Новое фото профиля",
        "watch_added": "👁 <b>Слежу за</b> {}",
        "watch_removed": "🙈 <b>Больше не слежу за</b> {}",
        "watch_empty": "📭 <b>Ни за кем не слежу</b>",
        "watch_title": "👁 <b>Под наблюдением</b>  (👤 профиль · 🟢 активность)",
        "cfg_catch_once": "Перехватывать одноразовые / самоуничтожающиеся медиа и сохранять в «Избранное»",
        "cfg_profile_ids": "ID пользователей, у кого отслеживать смену имени, юзернейма и аватара",
        "cfg_profile_interval": "Как часто проверять профили, в секундах",
        "cfg_activity_ids": "ID пользователей, у кого отслеживать заход в сеть и набор текста",
        "cfg_notify_online": "Уведомлять, когда отслеживаемый заходит в сеть / выходит",
        "cfg_notify_typing": "Уведомлять, когда отслеживаемый печатает или записывает в личке",
        "cfg_notify_reactions": "Уведомлять, когда на твою историю ставят, меняют или убирают реакцию",
        "cfg_log_my_views": "Логировать, чьи истории ты смотрел сам",
        "story_react": "💘 <b>Реакции на историю #{}</b>\n\n{}",
        "react_set": "• {} поставил(а) {}",
        "react_change": "• {} сменил(а) реакцию на {}",
        "react_remove": "• {} убрал(а) реакцию",
        "react_title": "💘 <b>Реакции на историю #{}</b>",
        "react_removed_mark": "убрал(а) ❌",
        "react_empty": "📭 <b>На твои истории пока нет реакций</b>",
        "stats_head": "📊 <b>Статистика KitsuneSpy</b>\n\n🗃 Сохранено: {}\n🗑 Удалено: {}\n✏️ Изменено: {}\n💾 Медиа: {}\n📥 Из дампа: {}",
        "stats_top_deleted": "🗑 <b>Топ по удалённым:</b>",
        "stats_top_edited": "✏️ <b>Топ по изменённым:</b>",
        "stats_none": "—",
        "find_usage": "🔎 <b>Использование:</b> <code>kfind текст</code>",
        "find_empty": "🔎 <b>Ничего не найдено по</b> <code>{}</code>",
        "find_head": "🔎 <b>Найдено совпадений: {}</b> по <code>{}</code>",
        "seen_empty": "📭 <b>Просмотренные истории не логируются</b> (включи log_my_views)",
        "seen_title": "👀 <b>Истории, которые ты смотрел</b>",
        "views_title": "👁 <b>История #{}</b> — просмотров: {}",
        "views_legend": "\n🫥 = посмотрел, потом скрылся из списка",
        "views_empty": "📭 <b>Просмотров историй пока нет</b>",
        "hidden_title": "🫥 <b>Посмотрели историю #{} и скрылись</b>",
        "hidden_empty": "✅ <b>Из просмотров историй никто не скрывался</b>",
        "views_cleared": "🧹 <b>Просмотры историй очищены</b>",
        "cfg_track_stories": "Следить, кто смотрит твои истории, и сохранять их, даже если потом скроются",
        "cfg_stories_interval": "Как часто опрашивать зрителей историй, в секундах (меньше = лучше ловит тех, кто скрывается)",
        "cfg_notify_views": "Присылать сообщение, когда твою историю посмотрел новый человек",
        "cfg_persist": "Хранить кэш в файле, чтобы он переживал перезапуск. Лежит в shizu/__kitsune__, не в основной БД",
        "cfg_media_types": "Какие медиа сохранять: " + ", ".join(MEDIA_KINDS),
        "cfg_ttl": "Сколько часов хранить сообщения (0 = бессрочно)",
        "cfg_max_messages": "Максимум сохранённых сообщений (0 = без лимита)",
        "cfg_max_media_mb": "Не сохранять медиа больше этого размера в МБ (0 = без лимита)",
        "cfg_track_edits": "Уведомлять об изменённых сообщениях",
    }

    def __init__(self):
        self.config = loader.ModuleConfig(
            "persist",
            True,
            lambda m: self.strings("cfg_persist"),
            "media_types",
            list(MEDIA_KINDS),
            lambda m: self.strings("cfg_media_types"),
            "ttl_hours",
            0,
            lambda m: self.strings("cfg_ttl"),
            "max_messages",
            0,
            lambda m: self.strings("cfg_max_messages"),
            "max_media_mb",
            0,
            lambda m: self.strings("cfg_max_media_mb"),
            "track_edits",
            True,
            lambda m: self.strings("cfg_track_edits"),
            "track_stories",
            True,
            lambda m: self.strings("cfg_track_stories"),
            "stories_interval",
            90,
            lambda m: self.strings("cfg_stories_interval"),
            "notify_views",
            False,
            lambda m: self.strings("cfg_notify_views"),
            "catch_once",
            True,
            lambda m: self.strings("cfg_catch_once"),
            "profile_ids",
            [],
            lambda m: self.strings("cfg_profile_ids"),
            "profile_interval",
            600,
            lambda m: self.strings("cfg_profile_interval"),
            "activity_ids",
            [],
            lambda m: self.strings("cfg_activity_ids"),
            "notify_online",
            True,
            lambda m: self.strings("cfg_notify_online"),
            "notify_typing",
            False,
            lambda m: self.strings("cfg_notify_typing"),
            "notify_reactions",
            True,
            lambda m: self.strings("cfg_notify_reactions"),
            "log_my_views",
            False,
            lambda m: self.strings("cfg_log_my_views"),
        )
        self.cache = {}
        self._save_task = None
        self._dump_skip = False
        self._dump_stop = False
        self._dump_form_uid = None
        self._last_status = {}
        self._last_typing = {}
        self._last_active = {}

    async def on_load(self, app: Client):
        os.makedirs(BASE_DIR, exist_ok=True)
        with contextlib.suppress(Exception):
            os.chmod(BASE_DIR, 0o700)
        if self.db.get("KitsuneSpy", "messages") is not None:
            self.db.pop("KitsuneSpy", "messages")
        if self.config["persist"]:
            with contextlib.suppress(FileNotFoundError, ValueError):
                with open(CACHE_FILE, encoding="utf-8") as f:
                    self.cache = json.load(f)
        self._prune()
        self.story_viewers = self.pointer("story_views", {})
        self.profiles = self.pointer("profiles", {})
        self.my_views = self.pointer("my_views", {})
        for folder in (ONCE_DIR, AVATAR_DIR):
            os.makedirs(folder, exist_ok=True)

        app.add_handler(DeletedMessagesHandler(self._on_deleted), group=66)
        app.add_handler(
            EditedMessageHandler(self._on_edited, filters.private & filters.incoming),
            group=89,
        )
        app.add_handler(UserStatusHandler(self._on_status), group=71)
        app.add_handler(RawUpdateHandler(self._on_raw_update), group=73)

    def _enabled(self) -> bool:
        return self.db.get("KitsuneSpy", "enabled", False)

    def _blacklist(self) -> list:
        return self.db.get("KitsuneSpy", "blacklist", [])

    def _schedule_save(self):
        if not self.config["persist"] or (
            self._save_task and not self._save_task.done()
        ):
            return

        async def save_later():
            await asyncio.sleep(5)
            tmp = CACHE_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.cache, f, ensure_ascii=False)
            os.replace(tmp, CACHE_FILE)
            with contextlib.suppress(Exception):
                os.chmod(CACHE_FILE, 0o600)

        self._save_task = asyncio.ensure_future(save_later())

    def _drop(self, key: str):
        entry = self.cache.pop(key, None)
        if entry and entry.get("media_dir"):
            shutil.rmtree(entry["media_dir"], ignore_errors=True)

    def _prune(self):
        ttl = float(self.config["ttl_hours"] or 0)
        if ttl > 0:
            deadline = time.time() - ttl * 3600
            for key in [
                k
                for k, v in self.cache.items()
                if not v.get("dumped") and v.get("ts", 0) < deadline
            ]:
                self._drop(key)
        limit = int(self.config["max_messages"] or 0)
        auto = [k for k, v in self.cache.items() if not v.get("dumped")]
        overflow = len(auto) - limit if limit > 0 else 0
        if overflow > 0:
            for key in sorted(auto, key=lambda k: self.cache[k].get("ts", 0))[
                :overflow
            ]:
                self._drop(key)
        self._schedule_save()

    @staticmethod
    def _user_link(user: types.User) -> str:
        name = " ".join(filter(None, [user.first_name, user.last_name])) or str(user.id)
        return f"<a href='tg://user?id={user.id}'>{utils.escape_html(name)}</a>"

    @staticmethod
    def _html(message: types.Message) -> str:
        text = message.text or message.caption
        return text.html if text else ""

    @staticmethod
    def _fmt_time(ts: float) -> str:
        return time.strftime("%d.%m.%Y %H:%M", time.localtime(ts))

    def _media_kind(self, message: types.Message):
        for kind in MEDIA_KINDS:
            if getattr(message, kind, None) and kind in self.config["media_types"]:
                return kind, getattr(message, kind)
        return None, None

    def _base_entry(self, message: types.Message, ts: float) -> dict:
        user = message.from_user
        return {
            "user": self._user_link(user),
            "user_id": user.id,
            "user_name": " ".join(filter(None, [user.first_name, user.last_name])),
            "username": user.username,
            "text": self._html(message),
            "ts": ts,
        }

    async def _save_media(
        self, message: types.Message, entry: dict, download: bool = True
    ):
        kind, media = self._media_kind(message)
        if not kind:
            return
        size = getattr(media, "file_size", 0) or 0
        limit_mb = int(self.config["max_media_mb"] or 0)
        if not download or (limit_mb > 0 and size > limit_mb * 1024 * 1024):
            entry["kind_skipped"] = kind
            return
        media_dir = os.path.join(BASE_DIR, str(message.id))
        try:
            path = await message.download(file_name=media_dir + os.sep)
        except Exception:
            logger.exception("KitsuneSpy could not download media")
            shutil.rmtree(media_dir, ignore_errors=True)
            entry["kind_skipped"] = kind
        else:
            entry.update({"kind": kind, "path": path, "media_dir": media_dir})

    async def watcher_message(self, app: Client, message: types.Message):
        if (
            not message.from_user
            or message.outgoing
            or message.from_user.is_self
            or message.from_user.is_bot
            or message.chat.type != enums.ChatType.PRIVATE
            or message.via_bot
            or message.from_user.id in self._blacklist()
        ):
            return

        if self.config["catch_once"]:
            kind, _ = self._ttl_media(message)
            if kind:
                await self._capture_once(message, kind)

        if not self._enabled():
            return

        entry = self._base_entry(message, time.time())
        await self._save_media(message, entry)

        if not entry["text"] and "path" not in entry and "kind_skipped" not in entry:
            return

        self.cache[str(message.id)] = entry
        self._prune()

    # --- View-once / self-destruct media -------------------------------------

    @staticmethod
    def _ttl_media(message: types.Message):
        for kind in TTL_KINDS:
            media = getattr(message, kind, None)
            if media and getattr(media, "ttl_seconds", None):
                return kind, media
        return None, None

    async def _capture_once(self, message: types.Message, kind: str):
        try:
            path = await message.download(
                file_name=os.path.join(ONCE_DIR, f"{message.chat.id}_{message.id}_")
            )
        except Exception:
            logger.exception("KitsuneSpy could not grab a view-once %s", kind)
            return
        caption = self.strings("once_caught").format(
            kind, self._user_link(message.from_user)
        )
        senders = {
            "photo": self.app.send_photo,
            "video": self.app.send_video,
            "animation": self.app.send_animation,
            "voice": self.app.send_voice,
        }
        try:
            if kind == "video_note":
                await self.app.send_video_note("me", path)
                await self.app.send_message("me", caption)
            else:
                await senders[kind]("me", path, caption=caption)
        except Exception:
            logger.exception("KitsuneSpy could not resend view-once media")

    # --- Profile watcher -----------------------------------------------------

    def _id_list(self, key: str) -> set:
        out = set()
        for value in self.config[key] or []:
            try:
                out.add(int(value))
            except (TypeError, ValueError):
                continue
        return out

    def _id_link(self, uid: int) -> str:
        info = self.profiles.get(str(uid)) if hasattr(self, "profiles") else None
        name = (
            utils.escape_html(info["name"]) if info and info.get("name") else str(uid)
        )
        return f"<a href='tg://user?id={uid}'>{name}</a>"

    @loader.loop(interval="profile_interval", autostart=True)
    async def _profile_watcher(self):
        if not hasattr(self, "profiles"):
            return
        for uid in self._id_list("profile_ids"):
            try:
                user = await self.app.get_users(uid)
            except Exception:
                continue
            with contextlib.suppress(Exception):
                await self._check_profile(user)

    async def _avatar_state(self, user, old: dict):
        photo = getattr(user, "photo", None)
        if not photo or not getattr(photo, "big_file_id", None):
            return None, None
        try:
            buffer = await self.app.download_media(photo.big_file_id, in_memory=True)
        except Exception:
            return old.get("avatar"), None
        data = buffer.getvalue() if hasattr(buffer, "getvalue") else b""
        digest = hashlib.md5(data).hexdigest()
        if digest == old.get("avatar"):
            return digest, None
        folder = os.path.join(AVATAR_DIR, str(user.id))
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, f"{int(time.time())}_{digest[:8]}.jpg")
        with contextlib.suppress(Exception):
            with open(path, "wb") as stream:
                stream.write(data)
        return digest, path

    async def _check_profile(self, user):
        uid = str(user.id)
        old = dict(self.profiles.get(uid, {}))
        avatar_hash, new_avatar = await self._avatar_state(user, old)
        new = {
            "name": " ".join(filter(None, [user.first_name, user.last_name])),
            "username": user.username,
            "deleted": bool(getattr(user, "is_deleted", False)),
            "avatar": avatar_hash,
        }

        if not old:
            self.profiles[uid] = new
            return

        changes = []
        if old.get("name") != new["name"]:
            changes.append(
                self.strings("prof_name").format(
                    utils.escape_html(old.get("name") or "—"),
                    utils.escape_html(new["name"] or "—"),
                )
            )
        if old.get("username") != new["username"]:
            changes.append(
                self.strings("prof_username").format(
                    f"@{old['username']}" if old.get("username") else "—",
                    f"@{new['username']}" if new["username"] else "—",
                )
            )
        if old.get("avatar") != new["avatar"]:
            changes.append(self.strings("prof_avatar"))
        if new["deleted"] and not old.get("deleted"):
            changes.append(self.strings("prof_deleted"))

        self.profiles[uid] = new
        if not changes:
            return

        text = self.strings("prof_header").format(self._id_link(user.id))
        text += "\n\n" + "\n".join(changes)
        with contextlib.suppress(Exception):
            await self.bot.bot.send_message(
                self.tg_id, text, disable_web_page_preview=True
            )
            if new_avatar and os.path.isfile(new_avatar):
                await self.bot.bot.send_photo(
                    self.tg_id,
                    InputFile(new_avatar),
                    caption=self.strings("prof_new_avatar"),
                )

    # --- Online / typing activity -------------------------------------------

    async def _on_status(self, client: Client, user):
        if (
            not user
            or not self.config["notify_online"]
            or user.id not in self._id_list("activity_ids")
        ):
            return
        status = getattr(user, "status", None)
        previous = self._last_status.get(user.id)
        self._last_status[user.id] = status
        if status == previous:
            return
        if status == enums.UserStatus.ONLINE:
            text = self.strings("act_online").format(self._user_link(user))
        elif previous == enums.UserStatus.ONLINE:
            text = self.strings("act_offline").format(self._user_link(user))
        else:
            return
        with contextlib.suppress(Exception):
            await self.bot.bot.send_message(
                self.tg_id, text, disable_web_page_preview=True
            )

    @staticmethod
    def _typing_user(update):
        """Return (user_id, in_group) for a typing update, else (None, None)."""
        if isinstance(update, UpdateUserTyping):
            return update.user_id, False
        if isinstance(update, (UpdateChatUserTyping, UpdateChannelUserTyping)):
            peer = update.from_id
            if isinstance(peer, PeerUser):
                return peer.user_id, True
        return None, None

    async def _on_raw_update(self, client: Client, update, users, chats):
        if isinstance(update, UpdateReadStories):
            if self.config["log_my_views"] and hasattr(self, "my_views"):
                peer = update.peer
                pid = getattr(peer, "user_id", None) or getattr(
                    peer, "channel_id", None
                )
                if pid:
                    self.my_views[str(pid)] = {
                        "max_id": update.max_id,
                        "ts": time.time(),
                    }
            return

        uid, in_group = self._typing_user(update)
        if uid is None or uid not in self._id_list("activity_ids"):
            return
        now = time.time()
        action = TYPING_ACTIONS.get(type(update.action).__name__, "doing something")

        if self.config["notify_typing"] and now - self._last_typing.get(uid, 0) >= 60:
            self._last_typing[uid] = now
            key = "act_typing_group" if in_group else "act_typing"
            with contextlib.suppress(Exception):
                await self.bot.bot.send_message(
                    self.tg_id,
                    self.strings(key).format(self._id_link(uid), action),
                    disable_web_page_preview=True,
                )

        if self.config["notify_online"] and now - self._last_active.get(uid, 0) >= 300:
            self._last_active[uid] = now
            self._last_status[uid] = enums.UserStatus.ONLINE
            with contextlib.suppress(Exception):
                await self.bot.bot.send_message(
                    self.tg_id,
                    self.strings("act_online_active").format(self._id_link(uid)),
                    disable_web_page_preview=True,
                )

    @loader.command()
    async def kwatch(self, app: Client, message: types.Message):
        """<reply | @username | ID> — watch this person's profile and activity"""
        user = await self._resolve_user(app, message)
        if not user:
            return await utils.answer(message, self.strings("user_not_found"))
        for key in ("profile_ids", "activity_ids"):
            ids = self._id_list(key)
            ids.add(user.id)
            self.config[key] = list(ids)
        await utils.answer(
            message, self.strings("watch_added").format(self._user_link(user))
        )

    @loader.command()
    async def kunwatch(self, app: Client, message: types.Message):
        """<reply | @username | ID> — stop watching this person"""
        user = await self._resolve_user(app, message)
        if not user:
            return await utils.answer(message, self.strings("user_not_found"))
        for key in ("profile_ids", "activity_ids"):
            ids = self._id_list(key)
            ids.discard(user.id)
            self.config[key] = list(ids)
        self._last_status.pop(user.id, None)
        await utils.answer(
            message, self.strings("watch_removed").format(self._user_link(user))
        )

    @loader.command()
    async def kwatchlist(self, app: Client, message: types.Message):
        """Show who is being watched"""
        profiles = self._id_list("profile_ids")
        activity = self._id_list("activity_ids")
        ids = sorted(profiles | activity)
        if not ids:
            return await utils.answer(message, self.strings("watch_empty"))
        lines = []
        for uid in ids:
            marks = ("👤" if uid in profiles else "") + (
                "🟢" if uid in activity else ""
            )
            lines.append(f"• {self._id_link(uid)} {marks}")
        await utils.answer(
            message, self.strings("watch_title") + "\n\n" + "\n".join(lines)
        )

    async def _on_deleted(self, app: Client, messages: list):
        if not self._enabled():
            return
        for message in messages:
            if message.chat and message.chat.type in (
                enums.ChatType.CHANNEL,
                enums.ChatType.SUPERGROUP,
            ):
                continue
            entry = self.cache.get(str(message.id))
            if not entry or entry.get("deleted_at"):
                continue
            entry["deleted_at"] = time.time()
            try:
                await self._notify_deleted(entry)
            except Exception:
                logger.exception("KitsuneSpy could not send deleted message")
        self._schedule_save()

    async def _notify_deleted(self, entry: dict):
        head = self.strings("deleted").format(
            user=entry["user"], time=self._fmt_time(entry["ts"])
        )
        if skipped := entry.get("kind_skipped"):
            head += "\n" + self.strings("media_label").format(skipped)
        body = self.strings("content").format(entry["text"]) if entry["text"] else ""
        bot = self.bot.bot

        path = entry.get("path")
        if path and os.path.isfile(path):
            kind = entry["kind"]
            # The Bot API cannot upload files over 50 MB; such media is resent
            # through the userbot to Saved Messages so it is not lost.
            if os.path.getsize(path) > BOT_UPLOAD_LIMIT:
                note = self.strings("media_in_saved").format(kind)
                await bot.send_message(
                    self.tg_id, (head + body + "\n\n" + note)[:TEXT_LIMIT]
                )
                await self._send_to_saved(kind, path, head + body)
                return
            caption = head + body
            if len(caption) > CAPTION_LIMIT or kind in NO_CAPTION:
                await bot.send_message(self.tg_id, (head + body)[:TEXT_LIMIT])
                caption = None
            send = getattr(bot, f"send_{kind}")
            kwargs = {kind: InputFile(path)}
            if caption:
                kwargs["caption"] = caption
            try:
                await send(self.tg_id, **kwargs)
            except Exception:
                logger.exception(
                    "KitsuneSpy could not resend a deleted %s via bot", kind
                )
                await bot.send_message(
                    self.tg_id, self.strings("media_failed").format(kind)
                )
                await self._send_to_saved(kind, path, head + body)
            return

        await bot.send_message(self.tg_id, (head + body)[:TEXT_LIMIT])

    async def _send_to_saved(self, kind: str, path: str, caption: str):
        """Resend media to Saved Messages through the userbot (no 50 MB limit)."""
        try:
            send = getattr(self.app, f"send_{kind}")
            if kind in NO_CAPTION:
                await send("me", path)
                await self.app.send_message("me", caption[:TEXT_LIMIT])
            else:
                await send("me", path, caption=caption[:CAPTION_LIMIT])
        except Exception:
            logger.exception("KitsuneSpy could not resend a deleted %s to Saved", kind)

    async def _on_edited(self, app: Client, message: types.Message):
        if not self._enabled() or not self.config["track_edits"]:
            return
        entry = self.cache.get(str(message.id))
        new = self._html(message)
        if not entry or new == entry["text"]:
            return
        await self.bot.bot.send_message(
            self.tg_id,
            self.strings("edited").format(
                user=entry["user"],
                time=self._fmt_time(entry["ts"]),
                old=entry["text"] or "—",
                new=new or "—",
            )[:TEXT_LIMIT],
        )
        entry.setdefault("edits", []).append({"ts": time.time(), "text": entry["text"]})
        entry["text"] = new
        self._schedule_save()

    async def _resolve_user(self, app: Client, message: types.Message):
        reply = message.reply_to_message
        if reply and reply.from_user:
            return reply.from_user
        args = utils.get_args(message)
        if not args:
            return None
        try:
            return await app.get_users(
                int(args) if args.lstrip("-").isdigit() else args
            )
        except Exception:
            return None

    @loader.command()
    async def kitsune(self, app: Client, message: types.Message):
        """Enable/disable message tracking"""
        enabled = not self._enabled()
        self.db.set("KitsuneSpy", "enabled", enabled)
        await utils.answer(
            message, self.strings("kitsune_enabled" if enabled else "kitsune_disabled")
        )

    @loader.command()
    async def kdump(self, app: Client, message: types.Message):
        """[limit] [media] [reply | @username | ID] — save a chat's existing history into the cache"""
        raw = utils.get_args(message).split()
        download = "media" in raw
        raw = [arg for arg in raw if arg != "media"]

        reply = message.reply_to_message
        target = None
        limit = 0
        if reply and reply.from_user:
            target = reply.from_user.id
            if raw and raw[0].isdigit():
                limit = int(raw[0])
        elif raw:
            chat = raw[0]
            target = int(chat) if chat.lstrip("-").isdigit() else chat
            if len(raw) > 1 and raw[1].isdigit():
                limit = int(raw[1])
        else:
            target = message.chat.id

        self._dump_skip = False
        self._dump_stop = False
        self._dump_form_uid = None
        status = await utils.answer(message, self.strings("dump_start"))

        async def progress(saved, scanned):
            with contextlib.suppress(Exception):
                await status.edit(self.strings("dump_progress").format(saved, scanned))

        try:
            saved, scanned = await self._dump_chat(
                app, target, limit, download, on_progress=progress
            )
        except Exception:
            logger.exception("KitsuneSpy could not dump chat %s", target)
            self._schedule_save()
            return await status.edit(self.strings("dump_error"))

        self._prune()
        await status.edit(self.strings("dump_done").format(saved, scanned))

    @loader.command()
    async def kdumpall(self, app: Client, message: types.Message):
        """[limit] [media] — save the history of every private chat into the cache"""
        raw = utils.get_args(message).split()
        download = "media" in raw
        raw = [arg for arg in raw if arg != "media"]
        limit = int(raw[0]) if raw and raw[0].isdigit() else 0

        self._dump_skip = False
        self._dump_stop = False
        blacklist = self._blacklist()

        uid = await self.inline.form(
            text=self.strings("dumpall_start"),
            message=message,
            reply_markup=[
                [{"text": self.strings("btn_skip"), "callback": self._dump_skip_cb}],
                [{"text": self.strings("btn_stop"), "callback": self._dump_stop_cb}],
            ],
            force_me=True,
        )
        if not uid:
            return
        self._dump_form_uid = uid

        targets = await self._collect_private_chats(app, blacklist)
        if not targets:
            self._schedule_save()
            self._dump_form_uid = None
            return await self._status_edit(self.strings("dump_error"))

        chats = saved = scanned = 0
        for chat_id, name in targets:
            if self._dump_stop:
                break
            chats += 1
            await self._status_edit(
                self.strings("dumpall_current").format(
                    utils.escape_html(name), chats, len(targets), saved
                )
            )
            try:
                one_saved, one_scanned = await self._dump_chat(
                    app, chat_id, limit, download, blacklist
                )
                saved += one_saved
                scanned += one_scanned
            except Exception:
                logger.exception("KitsuneSpy could not dump chat %s", chat_id)
            if self._dump_skip:
                self._dump_skip = False

        self._prune()
        self._dump_form_uid = None
        done = "dumpall_stopped" if self._dump_stop else "dumpall_done"
        await self._status_edit(self.strings(done).format(chats, saved, scanned))

    async def _dump_skip_cb(self, call):
        self._dump_skip = True
        await call.answer(self.strings("skipping"))

    async def _dump_stop_cb(self, call):
        self._dump_stop = True
        await call.answer(self.strings("stopping"))

    async def _status_edit(self, text: str):
        """Edit the live dump status message, keeping the Skip/Stop buttons."""
        uid = getattr(self, "_dump_form_uid", None)
        form = self.inline._forms.get(uid) if uid else None
        if not form or not form.get("message_id"):
            return
        with contextlib.suppress(Exception):
            await self.bot.bot.edit_message_text(
                text,
                chat_id=form["chat"],
                message_id=form["message_id"],
                parse_mode="HTML",
                disable_web_page_preview=True,
                reply_markup=self.inline._generate_markup(uid),
            )

    async def _collect_private_chats(self, app, blacklist):
        """Enumerate private chats as (id, name), surviving timeouts and flood waits."""
        seen = {}
        for _ in range(5):
            try:
                async for dialog in app.get_dialogs():
                    if self._dump_stop:
                        return list(seen.items())
                    chat = dialog.chat
                    if (
                        not chat
                        or chat.type != enums.ChatType.PRIVATE
                        or chat.id == self.tg_id
                        or chat.id in blacklist
                    ):
                        continue
                    seen[chat.id] = self._chat_name(chat)
                    if len(seen) % 50 == 0:
                        await self._status_edit(
                            self.strings("dumpall_collecting").format(len(seen))
                        )
                return list(seen.items())
            except FloodWait as error:
                await self._wait_flood(error.value)
            except (TimeoutError, OSError):
                await asyncio.sleep(5)
        return list(seen.items())

    @staticmethod
    def _chat_name(chat) -> str:
        name = " ".join(filter(None, [chat.first_name, chat.last_name]))
        return (
            name
            or chat.title
            or (f"@{chat.username}" if chat.username else str(chat.id))
        )

    async def _wait_flood(self, seconds: int):
        await self._status_edit(self.strings("flood_wait").format(seconds))
        await asyncio.sleep(int(seconds) + 1)

    async def _dump_chat(
        self, app, target, limit=0, download=False, blacklist=None, on_progress=None
    ):
        if blacklist is None:
            blacklist = self._blacklist()
        saved = scanned = 0
        offset_id = 0
        remaining = limit
        for _ in range(10):
            try:
                async for msg in app.get_chat_history(
                    target, limit=remaining, offset_id=offset_id
                ):
                    if self._dump_stop or self._dump_skip:
                        return saved, scanned
                    offset_id = msg.id
                    scanned += 1
                    if remaining:
                        remaining -= 1
                    if (
                        not msg.from_user
                        or msg.from_user.is_bot
                        or msg.via_bot
                        or msg.from_user.id in blacklist
                    ):
                        continue
                    key = str(msg.id)
                    if key in self.cache:
                        continue
                    ts = msg.date.timestamp() if msg.date else time.time()
                    entry = self._base_entry(msg, ts)
                    entry["dumped"] = True
                    await self._save_media(msg, entry, download=download)
                    if (
                        not entry["text"]
                        and "path" not in entry
                        and "kind_skipped" not in entry
                    ):
                        continue
                    self.cache[key] = entry
                    saved += 1
                    if on_progress and saved % 200 == 0:
                        await on_progress(saved, scanned)
                return saved, scanned
            except FloodWait as error:
                if self._dump_stop:
                    return saved, scanned
                await self._wait_flood(error.value)
        return saved, scanned

    @loader.loop(interval="stories_interval", autostart=True)
    async def _story_watcher(self):
        if not self.config["track_stories"] or not hasattr(self, "story_viewers"):
            return
        try:
            stories = [story async for story in self.app.get_chat_stories("me")]
        except Exception:
            logger.exception("KitsuneSpy could not read own stories")
            return
        for story in stories:
            await self._record_story_views(story)

    async def _record_story_views(self, story):
        sid = str(story.id)
        entry = dict(self.story_viewers.get(sid, {}))
        entry.setdefault("ts", time.time())
        viewers = dict(entry.get("viewers", {}))
        live = set()
        new_users = []
        reaction_events = []
        try:
            async for view in self.app.get_story_views("me", story.id):
                user = view.from_user
                if not user:
                    continue
                uid = str(user.id)
                live.add(uid)
                reaction = self._reaction_emoji(view.reaction)
                seen = view.date.timestamp() if view.date else time.time()
                if uid not in viewers:
                    new_users.append(user)
                    viewers[uid] = {
                        "name": " ".join(
                            filter(None, [user.first_name, user.last_name])
                        ),
                        "username": user.username,
                        "first": seen,
                        "reaction": reaction,
                        "had_reaction": bool(reaction),
                        "hidden": False,
                    }
                    if reaction:
                        reaction_events.append((self._user_link(user), None, reaction))
                else:
                    old_reaction = viewers[uid].get("reaction")
                    if reaction != old_reaction:
                        reaction_events.append(
                            (self._user_link(user), old_reaction, reaction)
                        )
                    viewers[uid]["reaction"] = reaction
                    if reaction:
                        viewers[uid]["had_reaction"] = True
                    viewers[uid]["hidden"] = False
        except Exception:
            logger.exception("KitsuneSpy could not read views of story %s", story.id)
            return

        newly_hidden = []
        for uid, info in viewers.items():
            if uid not in live:
                if not info.get("hidden"):
                    newly_hidden.append((uid, info))
                info["hidden"] = True

        entry["viewers"] = viewers
        self.story_viewers[sid] = entry

        if self.config["notify_views"] and new_users:
            names = "\n".join("• " + self._user_link(user) for user in new_users)
            with contextlib.suppress(Exception):
                await self.bot.bot.send_message(
                    self.tg_id,
                    self.strings("story_new").format(story.id, names),
                    disable_web_page_preview=True,
                )

        if newly_hidden:
            names = "\n".join(
                "• " + self._stored_link(uid, info) for uid, info in newly_hidden
            )
            with contextlib.suppress(Exception):
                await self.bot.bot.send_message(
                    self.tg_id,
                    self.strings("story_hidden").format(story.id, names),
                    disable_web_page_preview=True,
                )

        if self.config["notify_reactions"] and reaction_events:
            lines = []
            for link, old_r, new_r in reaction_events:
                if new_r and not old_r:
                    lines.append(self.strings("react_set").format(link, new_r))
                elif new_r and old_r:
                    lines.append(self.strings("react_change").format(link, new_r))
                else:
                    lines.append(self.strings("react_remove").format(link))
            with contextlib.suppress(Exception):
                await self.bot.bot.send_message(
                    self.tg_id,
                    self.strings("story_react").format(story.id, "\n".join(lines)),
                    disable_web_page_preview=True,
                )

    @staticmethod
    def _stored_link(uid: str, info: dict) -> str:
        name = utils.escape_html(info.get("name") or uid)
        reaction = f" {info['reaction']}" if info.get("reaction") else ""
        return f"<a href='tg://user?id={uid}'>{name}</a>{reaction}"

    @staticmethod
    def _reaction_emoji(reaction):
        if not reaction:
            return None
        emoji = getattr(reaction, "emoji", None)
        if emoji:
            return emoji
        custom = getattr(reaction, "custom_emoji_id", None)
        return f"[{custom}]" if custom else None

    @loader.command()
    async def kviews(self, app: Client, message: types.Message):
        """[story_id | clear] — show who viewed your stories (including those who hid)"""
        arg = utils.get_args(message).strip()
        if arg == "clear":
            self.story_viewers.clear()
            return await utils.answer(message, self.strings("views_cleared"))
        if not self.story_viewers:
            return await utils.answer(message, self.strings("views_empty"))

        if arg.isdigit() and arg in self.story_viewers:
            sids = [arg]
        else:
            sids = sorted(
                self.story_viewers,
                key=lambda s: self.story_viewers[s].get("ts", 0),
                reverse=True,
            )

        blocks = []
        for sid in sids:
            viewers = self.story_viewers[sid].get("viewers", {})
            lines = [self.strings("views_title").format(sid, len(viewers))]
            for uid, info in sorted(
                viewers.items(), key=lambda kv: kv[1].get("first", 0), reverse=True
            ):
                name = utils.escape_html(info.get("name") or uid)
                link = f"<a href='tg://user?id={uid}'>{name}</a>"
                reaction = f" {info['reaction']}" if info.get("reaction") else ""
                hidden = " 🫥" if info.get("hidden") else ""
                when = self._fmt_time(info.get("first", 0))
                lines.append(f"• {link}{reaction}{hidden} · <i>{when}</i>")
            blocks.append("\n".join(lines))

        text = "\n\n".join(blocks) + self.strings("views_legend")
        await utils.answer(message, text[:TEXT_LIMIT])

    @loader.command()
    async def khidden(self, app: Client, message: types.Message):
        """[story_id] — show exactly who viewed your story and then hid themselves"""
        arg = utils.get_args(message).strip()
        if not self.story_viewers:
            return await utils.answer(message, self.strings("views_empty"))

        if arg.isdigit() and arg in self.story_viewers:
            sids = [arg]
        else:
            sids = sorted(
                self.story_viewers,
                key=lambda s: self.story_viewers[s].get("ts", 0),
                reverse=True,
            )

        blocks = []
        for sid in sids:
            viewers = self.story_viewers[sid].get("viewers", {})
            hidden = [
                (uid, info) for uid, info in viewers.items() if info.get("hidden")
            ]
            if not hidden:
                continue
            lines = [self.strings("hidden_title").format(sid)]
            for uid, info in sorted(
                hidden, key=lambda kv: kv[1].get("first", 0), reverse=True
            ):
                name = utils.escape_html(info.get("name") or uid)
                link = f"<a href='tg://user?id={uid}'>{name}</a>"
                reaction = f" {info['reaction']}" if info.get("reaction") else ""
                when = self._fmt_time(info.get("first", 0))
                lines.append(f"• {link}{reaction} · <i>{when}</i>")
            blocks.append("\n".join(lines))

        if not blocks:
            return await utils.answer(message, self.strings("hidden_empty"))
        await utils.answer(message, "\n\n".join(blocks)[:TEXT_LIMIT])

    @loader.command()
    async def kclear(self, app: Client, message: types.Message):
        """Clear the cache of saved messages and media"""
        for key in list(self.cache):
            self._drop(key)
        for name in os.listdir(BASE_DIR):
            path = os.path.join(BASE_DIR, name)
            if os.path.isdir(path):
                shutil.rmtree(path, ignore_errors=True)
            elif path != CACHE_FILE:
                os.remove(path)
        self._schedule_save()
        await utils.answer(message, self.strings("cache_cleared"))

    @loader.command()
    async def kcache(self, app: Client, message: types.Message):
        """Show cache size"""
        media = sum(1 for e in self.cache.values() if e.get("path"))
        deleted = sum(1 for e in self.cache.values() if e.get("deleted_at"))
        edited = sum(1 for e in self.cache.values() if e.get("edits"))
        dumped = sum(1 for e in self.cache.values() if e.get("dumped"))
        ttl = self.config["ttl_hours"] or 0
        await utils.answer(
            message,
            self.strings("cache_info").format(
                len(self.cache),
                deleted,
                edited,
                dumped,
                media,
                ttl if ttl > 0 else self.strings("forever"),
            ),
        )

    @loader.command()
    async def kstats(self, app: Client, message: types.Message):
        """Show totals and the top chats by deleted/edited messages"""
        if not self.cache:
            return await utils.answer(message, self.strings("views_empty"))
        totals = {"total": 0, "deleted": 0, "edited": 0, "media": 0, "dumped": 0}
        per_user = {}
        for entry in self.cache.values():
            totals["total"] += 1
            uid = entry.get("user_id")
            stat = per_user.setdefault(
                uid,
                {
                    "name": entry.get("user_name") or str(uid),
                    "deleted": 0,
                    "edited": 0,
                    "total": 0,
                },
            )
            stat["total"] += 1
            if entry.get("deleted_at"):
                totals["deleted"] += 1
                stat["deleted"] += 1
            if entry.get("edits"):
                totals["edited"] += 1
                stat["edited"] += 1
            if entry.get("path"):
                totals["media"] += 1
            if entry.get("dumped"):
                totals["dumped"] += 1

        def top(metric):
            ranked = sorted(
                (s for s in per_user.values() if s[metric]),
                key=lambda s: s[metric],
                reverse=True,
            )[:5]
            if not ranked:
                return self.strings("stats_none")
            return "\n".join(
                f"{i}. {utils.escape_html(s['name'])} — {s[metric]}"
                for i, s in enumerate(ranked, 1)
            )

        text = self.strings("stats_head").format(
            totals["total"],
            totals["deleted"],
            totals["edited"],
            totals["media"],
            totals["dumped"],
        )
        text += "\n\n" + self.strings("stats_top_deleted") + "\n" + top("deleted")
        text += "\n\n" + self.strings("stats_top_edited") + "\n" + top("edited")
        await utils.answer(message, text[:TEXT_LIMIT])

    @loader.command()
    async def kfind(self, app: Client, message: types.Message):
        """<text> — search saved (incl. deleted) messages by word"""
        query = utils.get_args(message).strip().lower()
        if not query:
            return await utils.answer(message, self.strings("find_usage"))
        matches = []
        for entry in self.cache.values():
            plain = self._plain(entry.get("text"))
            if query in plain.lower():
                matches.append((entry, plain))
        matches.sort(key=lambda m: m[0].get("ts", 0), reverse=True)
        if not matches:
            return await utils.answer(message, self.strings("find_empty").format(query))

        lines = [
            self.strings("find_head").format(len(matches), utils.escape_html(query))
        ]
        for entry, plain in matches[:20]:
            marks = ("🗑" if entry.get("deleted_at") else "") + (
                "✏️" if entry.get("edits") else ""
            )
            snippet = utils.escape_html(plain[:200])
            lines.append(
                f"\n{entry.get('user') or entry.get('user_id')} {marks}"
                f" · <i>{self._fmt_time(entry.get('ts', 0))}</i>\n{snippet}"
            )
        await utils.answer(message, "\n".join(lines)[:TEXT_LIMIT])

    @loader.command()
    async def kreactions(self, app: Client, message: types.Message):
        """[story_id] — show who reacted to your stories and who removed a reaction"""
        arg = utils.get_args(message).strip()
        if not self.story_viewers:
            return await utils.answer(message, self.strings("views_empty"))
        if arg.isdigit() and arg in self.story_viewers:
            sids = [arg]
        else:
            sids = sorted(
                self.story_viewers,
                key=lambda s: self.story_viewers[s].get("ts", 0),
                reverse=True,
            )
        blocks = []
        for sid in sids:
            viewers = self.story_viewers[sid].get("viewers", {})
            reacted = [
                (uid, info)
                for uid, info in viewers.items()
                if info.get("reaction") or info.get("had_reaction")
            ]
            if not reacted:
                continue
            lines = [self.strings("react_title").format(sid)]
            for uid, info in reacted:
                name = utils.escape_html(info.get("name") or uid)
                link = f"<a href='tg://user?id={uid}'>{name}</a>"
                if info.get("reaction"):
                    lines.append(f"• {link} — {info['reaction']}")
                else:
                    lines.append(f"• {link} — {self.strings('react_removed_mark')}")
            blocks.append("\n".join(lines))
        if not blocks:
            return await utils.answer(message, self.strings("react_empty"))
        await utils.answer(message, "\n\n".join(blocks)[:TEXT_LIMIT])

    @loader.command()
    async def kseen(self, app: Client, message: types.Message):
        """Show whose stories you have viewed (needs log_my_views enabled)"""
        if not self.my_views:
            return await utils.answer(message, self.strings("seen_empty"))
        items = sorted(
            self.my_views.items(), key=lambda kv: kv[1].get("ts", 0), reverse=True
        )
        lines = [self.strings("seen_title")]
        for pid, info in items[:50]:
            try:
                user = await app.get_users(int(pid))
                who = self._user_link(user)
            except Exception:
                who = f"<code>{pid}</code>"
            lines.append(
                f"• {who} · #{info.get('max_id', 0)} · <i>{self._fmt_time(info.get('ts', 0))}</i>"
            )
        await utils.answer(message, "\n".join(lines)[:TEXT_LIMIT])

    def _matches(self, entry: dict, mode: str, user) -> bool:
        if (
            user is not None
            and entry.get("user_id") != user.id
            and f"id={user.id}'" not in entry["user"]
        ):
            return False
        if mode == "deleted":
            return bool(entry.get("deleted_at"))
        if mode == "edited":
            return bool(entry.get("edits"))
        return True

    @staticmethod
    def _plain(html: str) -> str:
        return (
            re.sub(r"<[^>]+>", "", html or "")
            .replace("&lt;", "<")
            .replace("&gt;", ">")
            .replace("&quot;", '"')
            .replace("&amp;", "&")
        )

    @staticmethod
    def _iso(ts):
        return datetime.fromtimestamp(ts).isoformat(timespec="seconds") if ts else None

    def _export_record(self, key: str, entry: dict, media_name) -> dict:
        iso = self._iso
        return {
            "message_id": int(key),
            "user_id": entry.get("user_id"),
            "user_name": entry.get("user_name") or self._plain(entry["user"]),
            "username": entry.get("username"),
            "sent_at": iso(entry.get("ts")),
            "deleted_at": iso(entry.get("deleted_at")),
            "dumped": bool(entry.get("dumped")),
            "text": self._plain(entry.get("text")),
            "text_html": entry.get("text"),
            "edits": [
                {"at": iso(e["ts"]), "text_before": self._plain(e["text"])}
                for e in entry.get("edits", [])
            ],
            "media_type": entry.get("kind") or entry.get("kind_skipped"),
            "media_file": media_name,
        }

    @loader.command()
    async def kexport(self, app: Client, message: types.Message):
        """[all | deleted | edited] [reply | @username | ID] — export saved messages to a zip archive in Saved Messages"""
        args = utils.get_args(message).split()
        mode = (
            args.pop(0) if args and args[0] in ("all", "deleted", "edited") else "all"
        )
        user = None
        if message.reply_to_message or args:
            user = await self._resolve_user(app, message) if not args else None
            if args:
                try:
                    user = await app.get_users(
                        int(args[0]) if args[0].lstrip("-").isdigit() else args[0]
                    )
                except Exception:
                    user = None
            if not user:
                return await utils.answer(message, self.strings("user_not_found"))

        items = sorted(
            ((k, e) for k, e in self.cache.items() if self._matches(e, mode, user)),
            key=lambda item: item[1].get("ts", 0),
        )
        if not items:
            return await utils.answer(message, self.strings("export_empty"))

        await utils.answer(message, self.strings("export_building").format(len(items)))
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
        archive = os.path.join(BASE_DIR, f"kitsune_{mode}_{stamp}.zip")
        records, lines = [], []
        try:
            with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
                for key, entry in items:
                    media_name = None
                    path = entry.get("path")
                    if path and os.path.isfile(path):
                        media_name = f"media/{key}_{os.path.basename(path)}"
                        zf.write(path, media_name)
                    record = self._export_record(key, entry, media_name)
                    records.append(record)
                    lines.append(self._export_line(record))
                zf.writestr(
                    "messages.json", json.dumps(records, ensure_ascii=False, indent=2)
                )
                zf.writestr("messages.txt", "\n\n".join(lines))
            await app.send_document(
                "me",
                archive,
                caption=self.strings("export_done").format(len(records), mode),
            )
        finally:
            with contextlib.suppress(FileNotFoundError):
                os.remove(archive)
        with contextlib.suppress(Exception):
            await message.delete()

    @staticmethod
    def _export_line(r: dict) -> str:
        who = (
            r["user_name"]
            + (f" (@{r['username']})" if r["username"] else "")
            + f" [{r['user_id']}]"
        )
        out = [f"#{r['message_id']} · {r['sent_at']} · {who}"]
        if r["deleted_at"]:
            out.append(f"deleted: {r['deleted_at']}")
        for e in r["edits"]:
            out.append(f"before edit {e['at']}: {e['text_before']}")
        if r["media_type"]:
            out.append(
                f"media: {r['media_type']}"
                + (f" -> {r['media_file']}" if r["media_file"] else "")
            )
        if r["text"]:
            out.append(r["text"])
        return "\n".join(out)

    @loader.command()
    async def kblackadd(self, app: Client, message: types.Message):
        """<reply | @username | ID> — do not save messages from this user"""
        await self._blacklist_change(app, message, add=True)

    @loader.command()
    async def kblackdel(self, app: Client, message: types.Message):
        """<reply | @username | ID> — remove a user from the blacklist"""
        await self._blacklist_change(app, message, add=False)

    async def _blacklist_change(self, app: Client, message: types.Message, add: bool):
        if not message.reply_to_message and not utils.get_args(message):
            return await utils.answer(
                message,
                self.strings("who_to_black_list" if add else "who_to_unblack_list"),
            )
        user = await self._resolve_user(app, message)
        if not user:
            return await utils.answer(message, self.strings("user_not_found"))
        blacklist = set(self._blacklist())
        if add:
            blacklist.add(user.id)
            for key in [
                k
                for k, v in self.cache.items()
                if v.get("user_id") == user.id or f"id={user.id}'" in v["user"]
            ]:
                self._drop(key)
            self._schedule_save()
        else:
            blacklist.discard(user.id)
        self.db.set("KitsuneSpy", "blacklist", list(blacklist))
        key = "user_added_to_blacklist" if add else "user_removed_from_blacklist"
        await utils.answer(message, self.strings(key).format(self._user_link(user)))

    @loader.command()
    async def kblacklist(self, app: Client, message: types.Message):
        """Show the blacklist"""
        ids = self._blacklist()
        if not ids:
            return await utils.answer(message, self.strings("blacklist_empty"))
        lines = []
        for user_id in ids:
            try:
                lines.append("• " + self._user_link(await app.get_users(user_id)))
            except Exception:
                lines.append(f"• <code>{user_id}</code>")
        await utils.answer(message, self.strings("blacklist").format("\n".join(lines)))
