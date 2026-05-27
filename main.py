import discord
from discord.ext import commands, tasks
import pytz
from datetime import datetime, timedelta
import os
from asyncio import sleep
from dotenv import load_dotenv
from collections import defaultdict
import logging
import asyncio
import random
import re
import json
import pickle
import time

# Загрузка переменных окружения из файла .env
load_dotenv()

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('discord_bot')

# Настройка бота
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.reactions = True
intents.presences = True
intents.voice_states = True
intents.moderation = True
bot = commands.Bot(command_prefix='!', intents=intents, help_command=None)

# ============================================
# ЗАГРУЗКА ТОКЕНА И НАСТРОЕК ИЗ .env ФАЙЛА
# ============================================

# ТОКЕН БОТА (обязательный параметр)
BOT_TOKEN = os.getenv('BOT_TOKEN')

# Проверка наличия токена
if not BOT_TOKEN:
    logger.error("❌ ТОКЕН НЕ НАЙДЕН! Создайте файл .env и добавьте строку: BOT_TOKEN=ваш_токен")
    logger.error("Пример содержимого .env файла:")
    BOT_TOKEN = os.getenv('BOT_TOKEN')
    exit(1)

# ID модераторов и ролей модераторов (загрузка из .env)
MODERATOR_USER_IDS = [int(x.strip()) for x in os.getenv('MODERATOR_USER_IDS', '1060932711004516450').split(',')]
MODERATOR_ROLE_IDS = [int(x.strip()) for x in os.getenv('MODERATOR_ROLE_IDS', '1060932711004516448').split(',')]

# Роль для создания сборов
FARM_CREATOR_ROLE_ID = int(os.getenv('FARM_CREATOR_ROLE_ID', '1440978417217568856'))

# Специальные пользователи с доступом к команде выключения
SPECIAL_USERS = [x.strip().lower() for x in os.getenv('SPECIAL_USERS', 'voinandr').split(',')]

# Роль "Умер" (айди роли)
DEAD_ROLE_ID = int(os.getenv('DEAD_ROLE_ID', '1439852157380858016'))

# Канал для логирования действий
LOG_CHANNEL_ID = int(os.getenv('LOG_CHANNEL_ID', '1439503734202826824'))

# ID пользователя, которого не нужно логировать (Ultron)
NO_LOG_USER_ID = int(os.getenv('NO_LOG_USER_ID', '1417840584801910917'))

# ID пользователя с неограниченными браками (voinandr)
UNLIMITED_MARRIAGES_USER_ID = int(os.getenv('UNLIMITED_MARRIAGES_USER_ID', '695830072556257280'))

# ID роли Фарм лорда для упоминания (НОВАЯ РОЛЬ)
FARM_LORD_ROLE_ID = int(os.getenv('FARM_LORD_ROLE_ID', '1475523383579119752'))

# ID роли для упоминания в сборе
FARM_MENTION_ROLE_ID = int(os.getenv('FARM_MENTION_ROLE_ID', '1060932711004516445'))

# Канал для отправки сообщений о сборе
FARM_ANNOUNCE_CHANNEL_ID = int(os.getenv('FARM_ANNOUNCE_CHANNEL_ID', '1467522457186340874'))

# ID канала для отправки сообщений
CHANNEL_ID = int(os.getenv('CHANNEL_ID', '1439798171860734042'))

# Выводим информацию о загрузке
logger.info(f"✅ Загружены настройки из .env файла")
logger.info(f"📋 Токен бота: {'✓' if BOT_TOKEN else '✗'}")

# Файлы для сохранения данных
MARRIAGES_FILE = "marriages.json"
LOVERS_FILE = "lovers.json"
CHILDREN_FILE = "children.json"
FARM_DATA_FILE = "farm_data.pkl"
MEMBERS_FILE = "members.json"

# Хранилище для сообщений с записью на фарм
farm_messages = {}

# Хранилище для сборов
farm_events = {}

# Хранилище для таймеров роли "Умер"
dead_timers = {}

# Хранилище для повторяющихся сообщений
repeating_messages = {}

# Хранилище для браков
marriages = {}

# Хранилище для логов действий пользователей
user_actions_log = defaultdict(lambda: {
    'actions': [],
    'last_updated': None
})

# Хранилище для старых участников
old_members = {}

# Настройки перевода
TRANSLATION_ENABLED = True

# Списки персонажей с ограничениями
CHARACTERS = {
    'dps': [
        "Чёрная Пантера", "Чёрная Вдова", "Соколиный Глаз", "Хела", "Человек-Факел",
        "Железный Человек", "Мэджик", "Мистер Фантастик", "Лунный Рыцарь",
        "Нэмор", "Псайлок", "Каратель", "Алая Ведьма", "Человек-Паук", "Девушка-Белка",
        "Звёздный Лорд", "Шторм", "Зимний Солдат", "Росомаха", "Блэйд", "Феникс", "Сорвиголова",
        "Мантис", "Альтрон", "Гамбит", "Эльза Бладстоун", "Дэдпул", "Адам Уорлак"
    ],
    'tank': [
        "Халк", "Существо", "Эмма Фрост", "Веном", "Магнето", "Анджела", 
        "Капитан Америка", "Доктор Стрэндж", "Тор", "Грут", "Пенни Паркер",
        "Дэдпул", "Дьявольский динозавр"
    ],
    'support': [
        "Ракета", "Локи", "Джефф", "Луна Сноу",
        "Женщина Невидимка", "Белая лиса"
    ]
}

# Дополнительные персонажи для определенных типов фарма
SPECIAL_CHARACTERS = {
    'ko_farm_arcade': {
        'support': ["Мантис", "Альтрон", "Гамбит", "Адам Уорлак", "Плащ и Кинжал", "Дэдпул"]
    },
    'hybrid_farm': {
        'support': ["Мантис", "Альтрон", "Гамбит", "Адам Уорлак", "Плащ и Кинжал", "Дэдпул"]
    }
}

# Запрещенные персонажи для разных типов фарма
BANNED_CHARACTERS = {
    'farm_336': ["Адам Уорлак", "Альтрон", "Мантис", "Плащ и Кинжал"],
    'farm_336_arcade': ["Адам Уорлак", "Альтрон", "Мантис", "Плащ и Кинжал"],
    'farm_222': ["Плащ и Кинжал"],
    'farm_222_arcade': ["Плащ и Кинжал"],
    'ko_farm_arcade': [],
    'hybrid_farm': []
}

# Типы фарма и их композиции
FARM_TYPES = {
    'farm_336': {
        'name': 'Фарм 336 в быстрой игре',
        'composition': '6 ДПС, 3 Саппорта, 3 Танка',
        'roles': {
            'tank': {'limit': 3, 'emoji': '🛡️', 'display_name': 'Танки'},
            'support': {'limit': 3, 'emoji': '💖', 'display_name': 'Саппорты'},
            'dps': {'limit': 6, 'emoji': '⚔️', 'display_name': 'ДПС'}
        }
    },
    'farm_336_arcade': {
        'name': 'Фарм 336 в аркаде',
        'composition': '6 ДПС, 3 Саппорта, 3 Танка',
        'roles': {
            'tank': {'limit': 3, 'emoji': '🛡️', 'display_name': 'Танки'},
            'support': {'limit': 3, 'emoji': '💖', 'display_name': 'Саппорты'},
            'dps': {'limit': 6, 'emoji': '⚔️', 'display_name': 'ДПС'}
        }
    },
    'farm_222': {
        'name': 'Фарм 222 в быстрой игре',
        'composition': '2 команды: 2 ДПС, 2 Саппорта, 2 Танка в каждой',
        'roles': {
            'team1_tank': {'limit': 2, 'emoji': '🛡️', 'display_name': 'Танки команды 1', 'team': 1},
            'team1_support': {'limit': 2, 'emoji': '💖', 'display_name': 'Саппорты команды 1', 'team': 1},
            'team1_dps': {'limit': 2, 'emoji': '⚔️', 'display_name': 'ДПС команды 1', 'team': 1},
            'team2_tank': {'limit': 2, 'emoji': '🛡️', 'display_name': 'Танки команды 2', 'team': 2},
            'team2_support': {'limit': 2, 'emoji': '💖', 'display_name': 'Саппорты команды 2', 'team': 2},
            'team2_dps': {'limit': 2, 'emoji': '⚔️', 'display_name': 'ДПС команды 2', 'team': 2}
        }
    },
    'farm_222_arcade': {
        'name': 'Фарм 222 в аркаде',
        'composition': '2 команды: 2 ДПС, 2 Саппорта, 2 Танка в каждой',
        'roles': {
            'team1_tank': {'limit': 2, 'emoji': '🛡️', 'display_name': 'Танки команды 1', 'team': 1},
            'team1_support': {'limit': 2, 'emoji': '💖', 'display_name': 'Саппорты команды 1', 'team': 1},
            'team1_dps': {'limit': 2, 'emoji': '⚔️', 'display_name': 'ДПС команды 1', 'team': 1},
            'team2_tank': {'limit': 2, 'emoji': '🛡️', 'display_name': 'Танки команды 2', 'team': 2},
            'team2_support': {'limit': 2, 'emoji': '💖', 'display_name': 'Саппорты команды 2', 'team': 2},
            'team2_dps': {'limit': 2, 'emoji': '⚔️', 'display_name': 'ДПС команды 2', 'team': 2}
        }
    },
    'ko_farm_arcade': {
        'name': 'КО фарм в аркаде',
        'composition': '2 команды: 2 ДПС, 2 Саппорта, 2 Танка в каждой',
        'roles': {
            'team1_tank': {'limit': 2, 'emoji': '🛡️', 'display_name': 'Танки команды 1', 'team': 1},
            'team1_support': {'limit': 2, 'emoji': '💖', 'display_name': 'Саппорты команды 1', 'team': 1},
            'team1_dps': {'limit': 2, 'emoji': '⚔️', 'display_name': 'ДПС команды 1', 'team': 1},
            'team2_tank': {'limit': 2, 'emoji': '🛡️', 'display_name': 'Танки команды 2', 'team': 2},
            'team2_support': {'limit': 2, 'emoji': '💖', 'display_name': 'Саппорты команды 2', 'team': 2},
            'team2_dps': {'limit': 2, 'emoji': '⚔️', 'display_name': 'ДПС команды 2', 'team': 2}
        }
    },
    'hybrid_farm': {
        'name': 'Гибрид фарм',
        'composition': '2 команды: 2 ДПС, 2 Саппорта, 2 Танка в каждой',
        'roles': {
            'team1_tank': {'limit': 2, 'emoji': '🛡️', 'display_name': 'Танки команды 1', 'team': 1},
            'team1_support': {'limit': 2, 'emoji': '💖', 'display_name': 'Саппорты команды 1', 'team': 1},
            'team1_dps': {'limit': 2, 'emoji': '⚔️', 'display_name': 'ДПС команды 1', 'team': 1},
            'team2_tank': {'limit': 2, 'emoji': '🛡️', 'display_name': 'Танки команды 2', 'team': 2},
            'team2_support': {'limit': 2, 'emoji': '💖', 'display_name': 'Саппорты команды 2', 'team': 2},
            'team2_dps': {'limit': 2, 'emoji': '⚔️', 'display_name': 'ДПС команды 2', 'team': 2}
        }
    }
}

# Временные интервалы для выбора (МСК)
TIME_SLOTS_1 = []
TIME_SLOTS_2 = []

for hour in range(0, 12):
    TIME_SLOTS_1.append(f"{hour:02d}:00")
    TIME_SLOTS_1.append(f"{hour:02d}:30")

for hour in range(12, 24):
    TIME_SLOTS_2.append(f"{hour:02d}:00")
    TIME_SLOTS_2.append(f"{hour:02d}:30")

# Часовые пояса для каждого региона
TIMEZONES = {
    'Токио': 'Asia/Tokyo',
    'Северная Вирджиния': 'America/New_York',
    'Орегон': 'America/Los_Angeles',
    'Москва': 'Europe/Moscow',
    'Даллас': 'America/Chicago',
    'Сидней': 'Australia/Sydney',
    'Даммам': 'Asia/Riyadh'
}

# ID сообщений для каждого региона
message_ids = {
    'Токио': None,
    'Северная Вирджиния': None,
    'Орегон': None,
    'Москва': None,
    'Даллас': None,
    'Сидней': None,
    'Даммам': None
}

# ID каналов для статистики
STATS_CHANNELS = {
    'total_members': None,
    'online_members': None
}

# Категоция для каналов статистики
STATS_CATEGORY_NAME = "📊 СТАТИСТИКА СЕРВЕРА"

# Система предупреждений
WARNING_ROLES = {
    1: "предупреждение 1",
    2: "предупреждение 2", 
    3: "предупреждение 3"
}

# Хранение активных предупреждений
active_warnings = defaultdict(list)

# Хранение статистики пользователей
user_stats = defaultdict(lambda: {
    'messages_sent': 0,
    'messages_edited': 0,
    'messages_deleted': 0,
    'join_date': None,
    'last_activity': None
})

# Расширенный список Marvel гифок (оставлен для других целей)
MARVEL_GIFS = [
    "https://media1.tenor.com/m/P2H_yRCc7RAAAAAC/avengers-assemble-avengers.gif",
    "https://media1.tenor.com/m/-J3ZV26PudIAAAAC/avengers-endgame-avengers.gif",
    "https://media1.tenor.com/m/6acRkAfF_mMAAAAC/avengers-age-of-ultron.gif",
]

# URL для ошибок
ERROR_IMAGE_URL = "https://media.discordapp.net/attachments/1439459952505651210/1440338290057285769/IMG_1408.jpg"

# Функции для сохранения и загрузки данных
def save_marriages():
    try:
        with open(MARRIAGES_FILE, 'w', encoding='utf-8') as f:
            serializable_marriages = {}
            for marriage_id, marriage_data in marriages.items():
                serializable_marriages[marriage_id] = {
                    'partners': marriage_data['partners'],
                    'status': marriage_data['status'],
                    'proposed_by': marriage_data['proposed_by'],
                    'proposed_at': marriage_data['proposed_at'].isoformat() if marriage_data.get('proposed_at') else None,
                    'married_at': marriage_data['married_at'].isoformat() if marriage_data.get('married_at') else None
                }
            json.dump(serializable_marriages, f, ensure_ascii=False, indent=2)
        logger.info("Браки сохранены в файл")
    except Exception as e:
        logger.error(f"Ошибка сохранения браков: {e}")

def load_marriages():
    global marriages
    try:
        if os.path.exists(MARRIAGES_FILE):
            with open(MARRIAGES_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                for marriage_id, marriage_data in data.items():
                    marriages[marriage_id] = {
                        'partners': marriage_data['partners'],
                        'status': marriage_data['status'],
                        'proposed_by': marriage_data['proposed_by'],
                        'proposed_at': datetime.fromisoformat(marriage_data['proposed_at']) if marriage_data.get('proposed_at') else None,
                        'married_at': datetime.fromisoformat(marriage_data['married_at']) if marriage_data.get('married_at') else None
                    }
            logger.info("Браки загружены из файла")
        else:
            marriages = {}
    except Exception as e:
        logger.error(f"Ошибка загрузки браков: {e}")
        marriages = {}

def save_farm_data():
    try:
        with open(FARM_DATA_FILE, 'wb') as f:
            pickle.dump({
                'farm_messages': farm_messages,
                'farm_events': farm_events
            }, f)
        logger.info("Данные фарма сохранены")
    except Exception as e:
        logger.error(f"Ошибка сохранения данных фарма: {e}")

def load_farm_data():
    global farm_messages, farm_events
    try:
        if os.path.exists(FARM_DATA_FILE):
            with open(FARM_DATA_FILE, 'rb') as f:
                data = pickle.load(f)
                farm_messages = data.get('farm_messages', {})
                farm_events = data.get('farm_events', {})
            logger.info("Данные фарма загружены")
    except Exception as e:
        logger.error(f"Ошибка загрузки данных фарма: {e}")

def save_members():
    global old_members
    try:
        with open(MEMBERS_FILE, 'w', encoding='utf-8') as f:
            json.dump(old_members, f, ensure_ascii=False, indent=2)
        logger.info("Список участников сохранен")
    except Exception as e:
        logger.error(f"Ошибка сохранения участников: {e}")

def load_members():
    global old_members
    try:
        if os.path.exists(MEMBERS_FILE):
            with open(MEMBERS_FILE, 'r', encoding='utf-8') as f:
                old_members = json.load(f)
            logger.info("Список участников загружен")
        else:
            old_members = {}
    except Exception as e:
        logger.error(f"Ошибка загрузки участников: {e}")
        old_members = {}

def get_unix_timestamp(time_str):
    msk_tz = pytz.timezone('Europe/Moscow')
    now = datetime.now(msk_tz)
    
    try:
        hour, minute = map(int, time_str.split(':'))
        event_time = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        
        if event_time < now:
            event_time += timedelta(days=1)
        
        utc_time = event_time.astimezone(pytz.UTC)
        timestamp = int(utc_time.timestamp())
        
        return timestamp, event_time
    except Exception as e:
        logger.error(f"Ошибка получения timestamp: {e}")
        return None, None

def format_time_info(time_str):
    timestamp, event_time = get_unix_timestamp(time_str)
    
    if timestamp:
        return {
            'full': f"<t:{timestamp}:F>",
            'time': f"<t:{timestamp}:t>",
            'date': f"<t:{timestamp}:d>",
            'relative': f"<t:{timestamp}:R>"
        }
    return None

def add_user_action(user_id, action_type, details, target=None, channel=None):
    if user_id == NO_LOG_USER_ID:
        return
        
    action_entry = {
        'type': action_type,
        'details': details,
        'timestamp': datetime.now(),
        'target': target,
        'channel': channel
    }
    
    user_actions_log[user_id]['actions'].insert(0, action_entry)
    
    if len(user_actions_log[user_id]['actions']) > 50:
        user_actions_log[user_id]['actions'] = user_actions_log[user_id]['actions'][:50]
    
    user_actions_log[user_id]['last_updated'] = datetime.now()

def is_moderator(ctx):
    """Проверка на модератора по роли"""
    if ctx.author.id in MODERATOR_USER_IDS:
        return True
    
    if hasattr(ctx.author, 'roles'):
        for role in ctx.author.roles:
            if role.id in MODERATOR_ROLE_IDS:
                return True
    
    return ctx.author.guild_permissions.administrator

def is_farm_creator(ctx):
    """Проверка на наличие роли для создания сборов"""
    if is_moderator(ctx):
        return True
    
    if hasattr(ctx.author, 'roles'):
        for role in ctx.author.roles:
            if role.id == FARM_CREATOR_ROLE_ID:
                return True
    
    return False

def is_special_user(ctx):
    return ctx.author.name.lower() in [user.lower() for user in SPECIAL_USERS]

def get_current_time(timezone_name):
    tz = pytz.timezone(timezone_name)
    current_time = datetime.now(tz)
    return current_time.strftime("%H:%M:%S"), current_time.strftime("%d.%m.%Y")

def create_time_embed(region, timezone):
    time_str, date_str = get_current_time(timezone)
    
    embed = discord.Embed(
        title=f"🕐 Время в {region}",
        color=0x7289da
    )
    
    embed.add_field(name="Время", value=f"**{time_str}**", inline=True)
    embed.add_field(name="Дата", value=f"**{date_str}**", inline=True)
    embed.add_field(name="Часовой пояс", value=f"`{timezone}`", inline=True)
    
    return embed

def create_farm_embed(event_data, farm_type):
    farm_config = FARM_TYPES[farm_type]
    
    embed = discord.Embed(
        title=f"📋 Лист фарм лорд - {farm_config['name']}",
        description=f"**Композиция:** {farm_config['composition']}\n\nНажмите на кнопку ниже чтобы записаться",
        color=0x00ff00
    )
    
    if 'team1_' in list(farm_config['roles'].keys())[0]:
        team1_roles = {k: v for k, v in farm_config['roles'].items() if v.get('team') == 1}
        team2_roles = {k: v for k, v in farm_config['roles'].items() if v.get('team') == 2}
        
        embed.add_field(
            name="🎯 **КОМАНДА 1**",
            value="───────────────",
            inline=False
        )
        
        for role_key, role_config in team1_roles.items():
            role_data = event_data[role_key]
            count = len(role_data)
            limit = role_config['limit']
            emoji = role_config['emoji']
            display_name = role_config['display_name']
            
            role_list = "\n".join([f"{i+1}) {entry['character']} ({entry['user'].mention})" 
                                  for i, entry in enumerate(role_data)]) or "➖ Пусто"
            
            embed.add_field(name=f"{emoji} {display_name} ({count}/{limit})", value=role_list, inline=True)
        
        embed.add_field(
            name="🎯 **КОМАНДА 2**",
            value="───────────────",
            inline=False
        )
        
        for role_key, role_config in team2_roles.items():
            role_data = event_data[role_key]
            count = len(role_data)
            limit = role_config['limit']
            emoji = role_config['emoji']
            display_name = role_config['display_name']
            
            role_list = "\n".join([f"{i+1}) {entry['character']} ({entry['user'].mention})" 
                                  for i, entry in enumerate(role_data)]) or "➖ Пусто"
            
            embed.add_field(name=f"{emoji} {display_name} ({count}/{limit})", value=role_list, inline=True)
            
    else:
        for role_key, role_config in farm_config['roles'].items():
            role_data = event_data[role_key]
            count = len(role_data)
            limit = role_config['limit']
            emoji = role_config['emoji']
            display_name = role_config['display_name']
            
            role_list = "\n".join([f"{i+1}) {entry['character']} ({entry['user'].mention})" 
                                  for i, entry in enumerate(role_data)]) or "➖ Пусто"
            
            embed.add_field(name=f"{emoji} {display_name} ({count}/{limit})", value=role_list, inline=False)
    
    embed.set_footer(text="Используйте кнопки ниже для записи или выхода")
    
    return embed

async def update_farm_message(message, event_data, farm_type):
    embed = create_farm_embed(event_data, farm_type)
    await message.edit(embed=embed)

async def remove_user_from_farm(event_data, user_id):
    removed = False
    for role_type in list(event_data.keys()):
        for i, entry in enumerate(event_data[role_type][:]):
            if entry['user'].id == user_id:
                event_data[role_type].pop(i)
                removed = True
                break
    return removed

async def remove_specific_user_from_farm(event_data, user):
    removed = False
    removed_from = []
    
    for role_type, role_list in event_data.items():
        for i, entry in enumerate(role_list[:]):
            if entry['user'].id == user.id:
                character_name = entry['character']
                role_list.pop(i)
                removed = True
                
                if 'tank' in role_type:
                    role_name = 'танк'
                elif 'support' in role_type:
                    role_name = 'саппорт'
                elif 'dps' in role_type:
                    role_name = 'дпс'
                else:
                    role_name = role_type
                
                if 'team1' in role_type:
                    role_name += ' команды 1'
                elif 'team2' in role_type: 
                    role_name += ' команды 2'
                
                removed_from.append(f"{role_name} ({character_name})")
                break
    
    return removed, removed_from

async def remove_warning_after_delay(member, role, delay_seconds, user_id, warning_level, warning_id):
    try:
        await asyncio.sleep(delay_seconds)
        
        if role in member.roles:
            await member.remove_roles(role)
            logger.info(f"Автоматически снята роль предупреждения {warning_level} с пользователя {member}")
            
            try:
                await member.send(f"✅ Ваше предупреждение уровня {warning_level} было автоматически снято.")
            except:
                pass
            
        if user_id in active_warnings:
            active_warnings[user_id] = [w for w in active_warnings[user_id] if w['warning_id'] != warning_id]
            
            if not active_warnings[user_id]:
                del active_warnings[user_id]
            
    except Exception as e:
        logger.error(f"Ошибка при автоматическом снятии роли: {e}")

async def remove_dead_role_after_delay(member, delay_seconds, user_id):
    try:
        await asyncio.sleep(delay_seconds)
        
        dead_role = member.guild.get_role(DEAD_ROLE_ID)
        if dead_role and dead_role in member.roles:
            await member.remove_roles(dead_role)
            logger.info(f"Автоматически снята роль 'Умер' с пользователя {member}")
            
            try:
                await member.send("✅ Роль 'Умер' была автоматически снята. Вы снова живы!")
            except:
                pass
            
        if user_id in dead_timers:
            del dead_timers[user_id]
            
    except Exception as e:
        logger.error(f"Ошибка при автоматическом снятии роли 'Умер': {e}")

async def create_stats_channels(guild):
    category = discord.utils.get(guild.categories, name=STATS_CATEGORY_NAME)
    if not category:
        category = await guild.create_category(STATS_CATEGORY_NAME)
        logger.info(f"Создана категория для статистики: {STATS_CATEGORY_NAME}")
    
    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        guild.me: discord.PermissionOverwrite(view_channel=True)
    }
    
    total_members = guild.member_count
    online_members = len([m for m in guild.members if m.status != discord.Status.offline and not m.bot])
    
    if STATS_CHANNELS['total_members']:
        try:
            total_channel = guild.get_channel(STATS_CHANNELS['total_members'])
            if total_channel:
                await total_channel.edit(name=f"👥・людей: {total_members}")
            else:
                total_channel = await guild.create_voice_channel(
                    name=f"👥・людей: {total_members}",
                    category=category,
                    overwrites=overwrites
                )
                STATS_CHANNELS['total_members'] = total_channel.id
        except discord.NotFound:
            total_channel = await guild.create_voice_channel(
                name=f"👥・людей: {total_members}",
                category=category,
                overwrites=overwrites
            )
            STATS_CHANNELS['total_members'] = total_channel.id
    else:
        total_channel = await guild.create_voice_channel(
            name=f"👥・людей: {total_members}",
            category=category,
            overwrites=overwrites
        )
        STATS_CHANNELS['total_members'] = total_channel.id
    
    if STATS_CHANNELS['online_members']:
        try:
            online_channel = guild.get_channel(STATS_CHANNELS['online_members'])
            if online_channel:
                await online_channel.edit(name=f"🟢・В сети: {online_members}")
            else:
                online_channel = await guild.create_voice_channel(
                    name=f"🟢・В сети: {online_members}",
                    category=category,
                    overwrites=overwrites
                )
                STATS_CHANNELS['online_members'] = online_channel.id
        except discord.NotFound:
            online_channel = await guild.create_voice_channel(
                name=f"🟢・В сети: {online_members}",
                category=category,
                overwrites=overwrites
            )
            STATS_CHANNELS['online_members'] = online_channel.id
    else:
        online_channel = await guild.create_voice_channel(
            name=f"🟢・В сети: {online_members}",
            category=category,
            overwrites=overwrites
        )
        STATS_CHANNELS['online_members'] = online_channel.id
    
    logger.info(f"Созданы/обновлены каналы статистики: Всего {total_members}, Онлайн {online_members}")
    return total_channel, online_channel

async def update_stats_channels(guild):
    try:
        total_members = guild.member_count
        online_members = len([m for m in guild.members if m.status != discord.Status.offline and not m.bot])
        
        if STATS_CHANNELS['total_members']:
            total_channel = guild.get_channel(STATS_CHANNELS['total_members'])
            if total_channel:
                await total_channel.edit(name=f"👥・людей: {total_members}")
        
        if STATS_CHANNELS['online_members']:
            online_channel = guild.get_channel(STATS_CHANNELS['online_members'])
            if online_channel:
                await online_channel.edit(name=f"🟢・В сети: {online_members}")
        
        logger.debug(f"Статистика обновлена: Всего {total_members}, Онлайн {online_members}")
    except Exception as e:
        logger.error(f"Ошибка обновления статистики: {e}")

async def cleanup_old_stats_channels(guild):
    category = discord.utils.get(guild.categories, name=STATS_CATEGORY_NAME)
    if category:
        for channel in category.channels:
            if channel.id not in STATS_CHANNELS.values():
                try:
                    await channel.delete()
                    logger.info(f"Удален старый канал статистики: {channel.name}")
                except Exception as e:
                    logger.error(f"Ошибка удаления канала {channel.name}: {e}")

async def send_log(guild, message_content):
    try:
        log_channel = guild.get_channel(LOG_CHANNEL_ID)
        if log_channel:
            clean_content = re.sub(r'<@!?(\d+)>', r'ID: \1', message_content)
            
            embed = discord.Embed(
                description=clean_content,
                color=0x2f3136,
                timestamp=datetime.now()
            )
            await log_channel.send(embed=embed)
    except Exception as e:
        logger.error(f"Ошибка отправки лога: {e}")

def should_log_user(user):
    if user.bot:
        return False
    
    if user.id == NO_LOG_USER_ID:
        return False
    
    return True

async def get_audit_log_entry(guild, action, target=None, delay=2.0):
    await asyncio.sleep(delay)
    
    try:
        async for entry in guild.audit_logs(limit=5, action=action):
            if target is None or entry.target == target:
                return entry
    except Exception as e:
        logger.error(f"Ошибка получения аудит-лога: {e}")
    
    return None

# Класс для кнопок навигации по списку участников
class MembersPaginationView(discord.ui.View):
    def __init__(self, members_list, page, total_pages, members_per_page=10):
        super().__init__(timeout=120)
        self.members_list = members_list
        self.current_page = page
        self.total_pages = total_pages
        self.members_per_page = members_per_page
    
    @discord.ui.button(label="◀️ Назад", style=discord.ButtonStyle.secondary, custom_id="prev_members")
    async def prev_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.current_page > 1:
            self.current_page -= 1
            await self.update_message(interaction)
    
    @discord.ui.button(label="➡️ Вперед", style=discord.ButtonStyle.secondary, custom_id="next_members")
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.current_page < self.total_pages:
            self.current_page += 1
            await self.update_message(interaction)
    
    @discord.ui.button(label="🔍 Поиск", style=discord.ButtonStyle.primary, custom_id="search_members")
    async def search_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(MemberSearchModal())
    
    async def update_message(self, interaction: discord.Interaction):
        start_idx = (self.current_page - 1) * self.members_per_page
        end_idx = start_idx + self.members_per_page
        page_members = self.members_list[start_idx:end_idx]
        
        embed = discord.Embed(
            title=f"📜 Список участников сервера (Страница {self.current_page}/{self.total_pages})",
            description=f"Всего сохранено: {len(self.members_list)} участников",
            color=0x00ff00,
            timestamp=datetime.now()
        )
        
        for member_id, member_data in page_members:
            member_name = member_data.get('display_name') or member_data.get('name', 'Неизвестно')
            joined_date = member_data.get('joined_at', 'Неизвестно')
            member_mention = f"<@{member_id}>"
            
            if joined_date != 'Неизвестно':
                try:
                    joined_dt = datetime.fromisoformat(joined_date)
                    joined_date = joined_dt.strftime('%d.%m.%Y')
                except:
                    pass
            
            embed.add_field(
                name=f"👤 {member_name}",
                value=f"**ID:** {member_id}\n**На сервере с:** {joined_date}\n**Упоминание:** {member_mention}",
                inline=False
            )
        
        embed.set_footer(text=f"Страница {self.current_page}/{self.total_pages} • Используйте кнопки для навигации")
        await interaction.response.edit_message(embed=embed, view=self)
    
    @discord.ui.button(label="🚪 Закрыть", style=discord.ButtonStyle.danger, custom_id="close_members")
    async def close_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.message.delete()

# Класс для модального окна поиска
class MemberSearchModal(discord.ui.Modal, title="🔍 Поиск участника"):
    search_query = discord.ui.TextInput(
        label="Введите ник для поиска",
        placeholder="Например: Алексей",
        required=True,
        max_length=100
    )
    
    async def on_submit(self, interaction: discord.Interaction):
        query = self.search_query.value.lower()
        found_members = []
        
        for member_id, member_data in old_members.items():
            name = member_data.get('name', '').lower()
            display_name = member_data.get('display_name', '').lower()
            
            if query in name or query in display_name:
                found_members.append((member_id, member_data))
        
        if not found_members:
            embed = discord.Embed(
                title="❌ Результаты поиска",
                description=f"Участники с ником '{self.search_query.value}' не найдены",
                color=0xff0000
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return
        
        embed = discord.Embed(
            title=f"🔍 Результаты поиска: '{self.search_query.value}'",
            description=f"Найдено: {len(found_members)} участников",
            color=0x00ff00,
            timestamp=datetime.now()
        )
        
        for member_id, member_data in found_members[:20]:
            member_name = member_data.get('display_name') or member_data.get('name', 'Неизвестно')
            joined_date = member_data.get('joined_at', 'Неизвестно')
            member_mention = f"<@{member_id}>"
            
            if joined_date != 'Неизвестно':
                try:
                    joined_dt = datetime.fromisoformat(joined_date)
                    joined_date = joined_dt.strftime('%d.%m.%Y')
                except:
                    pass
            
            embed.add_field(
                name=f"👤 {member_name}",
                value=f"**ID:** {member_id}\n**На сервере с:** {joined_date}\n**Упоминание:** {member_mention}",
                inline=False
            )
        
        if len(found_members) > 20:
            embed.set_footer(text=f"Показано 20 из {len(found_members)} участников")
        
        view = discord.ui.View()
        
        # Добавляем кнопку "Закрыть"
        close_button = discord.ui.Button(label="🚪 Закрыть", style=discord.ButtonStyle.danger)
        async def close_callback(interaction_close):
            await interaction_close.message.delete()
        close_button.callback = close_callback
        view.add_item(close_button)
        
        await interaction.response.send_message(embed=embed, view=view)

# Класс для кнопок выбора роли в командном фарме (улучшенный, столбиком)
class TeamFarmRoleSelectionView(discord.ui.View):
    def __init__(self, message_id, farm_type):
        super().__init__(timeout=None)
        self.message_id = message_id
        self.farm_type = farm_type
        
        # Создаем кнопки в два столбца
        self.add_item(discord.ui.Button(label='🛡️ Танк 1', style=discord.ButtonStyle.success, custom_id=f'team_tank1_{random.randint(1000,9999)}'))
        self.add_item(discord.ui.Button(label='💖 Саппорт 1', style=discord.ButtonStyle.primary, custom_id=f'team_support1_{random.randint(1000,9999)}'))
        self.add_item(discord.ui.Button(label='⚔️ ДПС 1', style=discord.ButtonStyle.danger, custom_id=f'team_dps1_{random.randint(1000,9999)}'))
        self.add_item(discord.ui.Button(label='🛡️ Танк 2', style=discord.ButtonStyle.success, custom_id=f'team_tank2_{random.randint(1000,9999)}'))
        self.add_item(discord.ui.Button(label='💖 Саппорт 2', style=discord.ButtonStyle.primary, custom_id=f'team_support2_{random.randint(1000,9999)}'))
        self.add_item(discord.ui.Button(label='⚔️ ДПС 2', style=discord.ButtonStyle.danger, custom_id=f'team_dps2_{random.randint(1000,9999)}'))
        self.add_item(discord.ui.Button(label='🚪 Выйти', style=discord.ButtonStyle.secondary, custom_id=f'team_leave_farm_{random.randint(1000,9999)}'))
        
        # Устанавливаем обработчики
        for item in self.children:
            if isinstance(item, discord.ui.Button):
                if 'Танк 1' in item.label:
                    item.callback = self.create_callback('team1_tank')
                elif 'Саппорт 1' in item.label:
                    item.callback = self.create_callback('team1_support')
                elif 'ДПС 1' in item.label:
                    item.callback = self.create_callback('team1_dps')
                elif 'Танк 2' in item.label:
                    item.callback = self.create_callback('team2_tank')
                elif 'Саппорт 2' in item.label:
                    item.callback = self.create_callback('team2_support')
                elif 'ДПС 2' in item.label:
                    item.callback = self.create_callback('team2_dps')
                elif 'Выйти' in item.label:
                    item.callback = self.remove_from_farm
    
    def create_callback(self, role_key):
        async def callback(interaction: discord.Interaction):
            await self.show_character_selection(interaction, role_key)
        return callback
    
    async def show_character_selection(self, interaction: discord.Interaction, role_key):
        if self.message_id not in farm_messages:
            await interaction.response.send_message("❌ Этот лист фарма больше не активен", ephemeral=True)
            return
        
        farm_config = FARM_TYPES[self.farm_type]
        event_data = farm_messages[self.message_id]['data']
        
        max_limit = farm_config['roles'][role_key]['limit']
        current_list = event_data[role_key]
        
        if len(current_list) >= max_limit:
            await interaction.response.send_message(
                f"❌ {farm_config['roles'][role_key]['display_name']} список уже заполнен ({max_limit}/{max_limit})", 
                ephemeral=True
            )
            return
        
        if 'tank' in role_key:
            role_type = 'tank'
        elif 'support' in role_key:
            role_type = 'support'
        else:
            role_type = 'dps'
        
        characters = self.get_filtered_characters(role_type, self.farm_type)
        view = CharacterSelectionView(self.message_id, role_key, characters, self.farm_type)
        
        embed = discord.Embed(
            title=f"🎭 Выбор персонажа - {farm_config['roles'][role_key]['display_name']}",
            description="Выберите персонажа для записи:",
            color=0x7289da
        )
        
        char_list = "\n".join([f"• {char}" for char in characters])
        embed.add_field(name="Доступные персонажи", value=char_list, inline=False)
        
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)
    
    def get_filtered_characters(self, role_type, farm_type):
        characters = CHARACTERS[role_type].copy()
        
        if farm_type in SPECIAL_CHARACTERS and role_type in SPECIAL_CHARACTERS[farm_type]:
            characters.extend(SPECIAL_CHARACTERS[farm_type][role_type])
        
        characters = list(dict.fromkeys(characters))
        
        banned_chars = BANNED_CHARACTERS.get(farm_type, [])
        characters = [char for char in characters if char not in banned_chars]
        
        return characters
    
    async def remove_from_farm(self, interaction: discord.Interaction):
        if self.message_id not in farm_messages:
            await interaction.response.send_message("❌ Этот лист фарма больше не активен", ephemeral=True)
            return
        
        event_data = farm_messages[self.message_id]['data']
        removed = await remove_user_from_farm(event_data, interaction.user.id)
        
        if removed:
            try:
                message = await interaction.channel.fetch_message(self.message_id)
                await update_farm_message(message, event_data, self.farm_type)
                await interaction.response.send_message("✅ Вы удалены из списка записи", ephemeral=True)
            except discord.NotFound:
                await interaction.response.send_message("❌ Сообщение фарма не найдено", ephemeral=True)
        else:
            await interaction.response.send_message("❌ Вы не были записаны в списке", ephemeral=True)

# Класс для кнопок выбора роли в стандартном фарме (улучшенный)
class RoleSelectionView(discord.ui.View):
    def __init__(self, message_id, farm_type):
        super().__init__(timeout=None)
        self.message_id = message_id
        self.farm_type = farm_type
        
        # Создаем кнопки в столбик
        self.add_item(discord.ui.Button(label='⚔️ ДПС', style=discord.ButtonStyle.danger, custom_id=f'role_dps_{random.randint(1000,9999)}'))
        self.add_item(discord.ui.Button(label='🛡️ Танк', style=discord.ButtonStyle.success, custom_id=f'role_tank_{random.randint(1000,9999)}'))
        self.add_item(discord.ui.Button(label='💖 Хил/Саппорт', style=discord.ButtonStyle.primary, custom_id=f'role_support_{random.randint(1000,9999)}'))
        self.add_item(discord.ui.Button(label='🚪 Выйти', style=discord.ButtonStyle.secondary, custom_id=f'leave_farm_{random.randint(1000,9999)}'))
        
        # Устанавливаем обработчики
        for item in self.children:
            if isinstance(item, discord.ui.Button):
                if 'ДПС' in item.label:
                    item.callback = self.create_callback('dps')
                elif 'Танк' in item.label:
                    item.callback = self.create_callback('tank')
                elif 'Хил/Саппорт' in item.label:
                    item.callback = self.create_callback('support')
                elif 'Выйти' in item.label:
                    item.callback = self.remove_from_farm
    
    def create_callback(self, role_type):
        async def callback(interaction: discord.Interaction):
            await self.show_character_selection(interaction, role_type)
        return callback
    
    async def show_character_selection(self, interaction: discord.Interaction, role_type):
        if self.message_id not in farm_messages:
            await interaction.response.send_message("❌ Этот лист фарма больше не активен", ephemeral=True)
            return
        
        farm_config = FARM_TYPES[self.farm_type]
        event_data = farm_messages[self.message_id]['data']
        role_key = role_type
        
        if role_key not in farm_config['roles']:
            await interaction.response.send_message("❌ Эта роль недоступна в данном типе фарма", ephemeral=True)
            return
        
        max_limit = farm_config['roles'][role_key]['limit']
        current_list = event_data[role_key]
        
        if len(current_list) >= max_limit:
            await interaction.response.send_message(
                f"❌ {farm_config['roles'][role_key]['display_name']} список уже заполнен ({max_limit}/{max_limit})", 
                ephemeral=True
            )
            return
        
        characters = self.get_filtered_characters(role_type, self.farm_type)
        view = CharacterSelectionView(self.message_id, role_key, characters, self.farm_type)
        
        embed = discord.Embed(
            title=f"🎭 Выбор персонажа - {farm_config['roles'][role_key]['display_name']}",
            description="Выберите персонажа для записи:",
            color=0x7289da
        )
        
        char_list = "\n".join([f"• {char}" for char in characters])
        embed.add_field(name="Доступные персонажи", value=char_list, inline=False)
        
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)
    
    def get_filtered_characters(self, role_type, farm_type):
        characters = CHARACTERS[role_type].copy()
        
        if farm_type in SPECIAL_CHARACTERS and role_type in SPECIAL_CHARACTERS[farm_type]:
            characters.extend(SPECIAL_CHARACTERS[farm_type][role_type])
        
        characters = list(dict.fromkeys(characters))
        
        banned_chars = BANNED_CHARACTERS.get(farm_type, [])
        characters = [char for char in characters if char not in banned_chars]
        
        return characters
    
    async def remove_from_farm(self, interaction: discord.Interaction):
        if self.message_id not in farm_messages:
            await interaction.response.send_message("❌ Этот лист фарма больше не активен", ephemeral=True)
            return
        
        event_data = farm_messages[self.message_id]['data']
        removed = await remove_user_from_farm(event_data, interaction.user.id)
        
        if removed:
            try:
                message = await interaction.channel.fetch_message(self.message_id)
                await update_farm_message(message, event_data, self.farm_type)
                await interaction.response.send_message("✅ Вы удалены из списка записи", ephemeral=True)
            except discord.NotFound:
                await interaction.response.send_message("❌ Сообщение фарма не найдено", ephemeral=True)
        else:
            await interaction.response.send_message("❌ Вы не были записаны в списке", ephemeral=True)

# Класс для выбора персонажа
class CharacterSelectionView(discord.ui.View):
    def __init__(self, message_id, role_key, characters, farm_type):
        super().__init__(timeout=60)
        self.message_id = message_id
        self.role_key = role_key
        self.characters = characters
        self.farm_type = farm_type
        
        options = []
        for char in characters[:25]:
            options.append(discord.SelectOption(label=char, value=char))
        
        self.character_select = discord.ui.Select(
            placeholder="Выберите персонажа...",
            options=options,
            max_values=1
        )
        self.character_select.callback = self.character_selected
        self.add_item(self.character_select)
    
    async def character_selected(self, interaction: discord.Interaction):
        character_name = self.character_select.values[0]
        
        if self.message_id not in farm_messages:
            await interaction.response.send_message("❌ Этот лист фарма больше не активен", ephemeral=True)
            return
        
        event_data = farm_messages[self.message_id]['data']
        farm_config = FARM_TYPES[self.farm_type]
        
        max_limit = farm_config['roles'][self.role_key]['limit']
        current_list = event_data[self.role_key]
        
        if len(current_list) >= max_limit:
            await interaction.response.send_message(
                f"❌ Список уже заполнен ({max_limit}/{max_limit})", 
                ephemeral=True
            )
            return
        
        await remove_user_from_farm(event_data, interaction.user.id)
        
        current_list.append({
            'user': interaction.user,
            'character': character_name
        })
        
        try:
            message = await interaction.channel.fetch_message(self.message_id)
            await update_farm_message(message, event_data, self.farm_type)
            
            role_display = farm_config['roles'][self.role_key]['display_name']
            await interaction.response.send_message(
                f"✅ Вы записаны как **{role_display}** на персонаже **{character_name}**", 
                ephemeral=True
            )
            
            save_farm_data()
            
            logger.info(f"Пользователь {interaction.user} записался как {role_display} ({character_name})")
            
        except discord.NotFound:
            await interaction.response.send_message("❌ Сообщение фарма не найдено", ephemeral=True)
        except Exception as e:
            logger.error(f"Ошибка при записи на фарм: {e}")
            await interaction.response.send_message("❌ Произошла ошибка при записи", ephemeral=True)

# Класс для меню выбора времени и фарма
class FarmEventCreationView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=300)
        self.selected_time = None
        self.selected_farm = None
    
    @discord.ui.select(
        placeholder="🕐 Утро/День (00:00-11:30 МСК)",
        options=[discord.SelectOption(label=time, value=time) for time in TIME_SLOTS_1]
    )
    async def select_time_1(self, interaction: discord.Interaction, select: discord.ui.Select):
        self.selected_time = select.values[0]
        
        time_info = format_time_info(self.selected_time)
        if time_info:
            embed = discord.Embed(
                title="✅ Время выбрано",
                description=f"**Выбрано время:** {self.selected_time} МСК\n"
                           f"**Дата и время:** {time_info['full']}\n"
                           f"**Относительно:** {time_info['relative']}",
                color=0x00ff00
            )
            await interaction.response.send_message(embed=embed, ephemeral=True, delete_after=10)
        else:
            await interaction.response.send_message(f"✅ Выбрано время: **{self.selected_time} МСК**", ephemeral=True, delete_after=5)
    
    @discord.ui.select(
        placeholder="🕐 День/Вечер (12:00-23:30 МСК)", 
        options=[discord.SelectOption(label=time, value=time) for time in TIME_SLOTS_2]
    )
    async def select_time_2(self, interaction: discord.Interaction, select: discord.ui.Select):
        self.selected_time = select.values[0]
        
        time_info = format_time_info(self.selected_time)
        if time_info:
            embed = discord.Embed(
                title="✅ Время выбрано",
                description=f"**Выбрано время:** {self.selected_time} МСК\n"
                           f"**Дата и время:** {time_info['full']}\n"
                           f"**Относительно:** {time_info['relative']}",
                color=0x00ff00
            )
            await interaction.response.send_message(embed=embed, ephemeral=True, delete_after=10)
        else:
            await interaction.response.send_message(f"✅ Выбрано время: **{self.selected_time} МСК**", ephemeral=True, delete_after=5)
    
    @discord.ui.select(
        placeholder="⚔️ Выберите тип фарма",
        options=[
            discord.SelectOption(label="Фарм 336 в быстрой игре", value="farm_336", emoji="⚔️"),
            discord.SelectOption(label="Фарм 336 в аркаде", value="farm_336_arcade", emoji="🎮"),
            discord.SelectOption(label="Фарм 222 в быстрой игре", value="farm_222", emoji="⚔️"),
            discord.SelectOption(label="Фарм 222 в аркаде", value="farm_222_arcade", emoji="🎮"),
            discord.SelectOption(label="КО фарм в аркаде", value="ko_farm_arcade", emoji="🏆"),
            discord.SelectOption(label="Гибрид фарм", value="hybrid_farm", emoji="🔄")
        ]
    )
    async def select_farm(self, interaction: discord.Interaction, select: discord.ui.Select):
        self.selected_farm = select.values[0]
        farm_name = FARM_TYPES[self.selected_farm]['name']
        await interaction.response.send_message(f"✅ Выбран тип фарма: **{farm_name}**", ephemeral=True, delete_after=5)
    
    @discord.ui.button(label="✅ Создать сбор", style=discord.ButtonStyle.success, emoji="📢")
    async def create_event(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.selected_time or not self.selected_farm:
            await interaction.response.send_message("❌ Пожалуйста, выберите время и тип фарма!", ephemeral=True)
            return
        
        await create_farm_event(interaction, self.selected_time, self.selected_farm)
        await interaction.message.delete()

# Класс для кнопок выбора типа фарма
class FarmTypeView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=300)
    
    @discord.ui.button(label='⚔️ Фарм 336 в быстрой игре', style=discord.ButtonStyle.primary, emoji='⚔️')
    async def farm_336(self, interaction: discord.Interaction, button: discord.ui.Button):
        await create_farm_list_from_button(interaction, 'farm_336')
    
    @discord.ui.button(label='🎮 Фарм 336 в аркаде', style=discord.ButtonStyle.primary, emoji='🎮')
    async def farm_336_arcade(self, interaction: discord.Interaction, button: discord.ui.Button):
        await create_farm_list_from_button(interaction, 'farm_336_arcade')
    
    @discord.ui.button(label='⚔️ Фарм 222 в быстрой игре', style=discord.ButtonStyle.primary, emoji='⚔️')
    async def farm_222(self, interaction: discord.Interaction, button: discord.ui.Button):
        await create_farm_list_from_button(interaction, 'farm_222')
    
    @discord.ui.button(label='🎮 Фарм 222 в аркаде', style=discord.ButtonStyle.primary, emoji='🎮')
    async def farm_222_arcade(self, interaction: discord.Interaction, button: discord.ui.Button):
        await create_farm_list_from_button(interaction, 'farm_222_arcade')
    
    @discord.ui.button(label='🏆 КО фарм в аркаде', style=discord.ButtonStyle.primary, emoji='🏆')
    async def ko_farm_arcade(self, interaction: discord.Interaction, button: discord.ui.Button):
        await create_farm_list_from_button(interaction, 'ko_farm_arcade')
    
    @discord.ui.button(label='🔄 Гибрид фарм', style=discord.ButtonStyle.primary, emoji='🔄')
    async def hybrid_farm(self, interaction: discord.Interaction, button: discord.ui.Button):
        await create_farm_list_from_button(interaction, 'hybrid_farm')

async def create_farm_event(interaction: discord.Interaction, time_str: str, farm_type: str):
    farm_config = FARM_TYPES[farm_type]
    
    farm_mention_role = interaction.guild.get_role(FARM_MENTION_ROLE_ID)
    mention_text = farm_mention_role.mention if farm_mention_role else "@Фарм лорда"
    
    time_info = format_time_info(time_str)
    
    message_content = (
        f"# **СБОР НА ФАРМ**\n\n"
        f"**⏰ Время:** {time_str} МСК\n"
        f"**📅 Дата и время:** {time_info['full'] if time_info else time_str}\n"
        f"**⏳ До начала:** {time_info['relative'] if time_info else 'Неизвестно'}\n"
        f"**⚔️ Тип: {farm_config['name']}**\n"
        f"**📋 Состав: {farm_config['composition']}**\n\n"
        f"**📢 Участники**\n{mention_text} - присоединяйтесь!\n\n"
        f"**📝 Запись открыта!**"
    )
    
    main_message = await interaction.channel.send(content=message_content)
    
    thread = await main_message.create_thread(
        name=f"⚔️ Фарм {time_str} - {farm_config['name']}",
        auto_archive_duration=1440
    )
    
    event_data = {}
    for role_key in farm_config['roles'].keys():
        event_data[role_key] = []
    
    farm_embed = create_farm_embed(event_data, farm_type)
    
    if 'team1_' in list(farm_config['roles'].keys())[0]:
        view = TeamFarmRoleSelectionView(0, farm_type)
    else:
        view = RoleSelectionView(0, farm_type)
    
    farm_message = await thread.send(embed=farm_embed, view=view)
    
    view.message_id = farm_message.id
    farm_messages[farm_message.id] = {
        'data': event_data,
        'type': farm_type,
        'thread_id': thread.id,
        'event_time': time_str,
        'main_message_id': main_message.id
    }
    
    save_farm_data()
    
    await schedule_event_ping(interaction.guild, thread, farm_message.id, time_str, farm_type)
    
    announce_channel = bot.get_channel(FARM_ANNOUNCE_CHANNEL_ID)
    if announce_channel:
        announce_content = (
            f"# **СБОР НА ФАРМ**\n\n"
            f"**⏰ Время:** {time_str} МСК\n"
            f"**📅 Дата и время:** {time_info['full'] if time_info else time_str}\n"
            f"**⏳ До начала:** {time_info['relative'] if time_info else 'Неизвестно'}\n"
            f"**⚔️ Тип: {farm_config['name']}**\n"
            f"**📋 Состав: {farm_config['composition']}**\n\n"
            f"**📝 Запись**\n"
            f"Для записи перейдите в тред: {thread.mention}\n\n"
            f"**[Ссылка на сообщение для записи]({farm_message.jump_url})**\n\n"
            f"**Создал сбор:** {interaction.user} • {datetime.now().strftime('%d.%m.%Y %H:%M')}\n\n"
            f"@👑 Farm lord 👑"
        )
        await announce_channel.send(content=announce_content)
        logger.info(f"Отправлено уведомление о сборе в канал {announce_channel.name}")
    
    await interaction.response.send_message(
        f"✅ Сбор создан! Время: **{time_str} МСК** ({time_info['relative'] if time_info else 'Неизвестно'}), Тип: **{farm_config['name']}**\nТред: {thread.mention}", 
        ephemeral=True, 
        delete_after=10
    )

async def schedule_event_ping(guild, thread, message_id, time_str, farm_type):
    msk_tz = pytz.timezone('Europe/Moscow')
    now = datetime.now(msk_tz)
    
    try:
        event_hour, event_minute = map(int, time_str.split(':'))
        event_time = now.replace(hour=event_hour, minute=event_minute, second=0, microsecond=0)
        
        if event_time < now:
            event_time += timedelta(days=1)
        
        delay = (event_time - now).total_seconds()
        
        if delay > 0:
            bot.loop.create_task(
                ping_event_participants(guild, thread, message_id, farm_type, delay)
            )
            logger.info(f"Запланирован пинг для фарма {farm_type} в {time_str} МСК (через {delay} секунд)")
    except Exception as e:
        logger.error(f"Ошибка планирования пинга: {e}")

async def ping_event_participants(guild, thread, message_id, farm_type, delay):
    try:
        await asyncio.sleep(delay)
        
        if message_id not in farm_messages:
            return
        
        event_data = farm_messages[message_id]['data']
        farm_config = FARM_TYPES[farm_type]
        
        all_participants = []
        for role_list in event_data.values():
            for entry in role_list:
                if entry['user'] not in all_participants:
                    all_participants.append(entry['user'])
        
        marvel_gif = random.choice(MARVEL_GIFS)
        
        if all_participants:
            mentions = " ".join([user.mention for user in all_participants])
            
            embed = discord.Embed(
                title="🔔 **ВРЕМЯ ФАРМА!**",
                description=f"Фарм начинается сейчас!\n\n**Участники:**\n{mentions}",
                color=0x00ff00,
                timestamp=datetime.now()
            )
            
            embed.add_field(
                name="⚔️ Тип фарма",
                value=farm_config['name'],
                inline=True
            )
            
            embed.add_field(
                name="📋 Состав",
                value=farm_config['composition'],
                inline=True
            )
            
            embed.set_image(url=marvel_gif)
            
            await thread.send(embed=embed)
            logger.info(f"Участники фарма {farm_type} упомянуты в треде {thread.id}")
        else:
            embed = discord.Embed(
                title="❌ Фарм отменен",
                description="На фарм никто не записался 😢",
                color=0xff0000,
                timestamp=datetime.now()
            )
            await thread.send(embed=embed)
            
    except Exception as e:
        logger.error(f"Ошибка при пинге участников: {e}")

async def create_farm_list_from_button(interaction: discord.Interaction, farm_type: str):
    await interaction.message.delete()
    
    farm_config = FARM_TYPES[farm_type]
    event_data = {}
    
    for role_key in farm_config['roles'].keys():
        event_data[role_key] = []
    
    embed = create_farm_embed(event_data, farm_type)
    
    if 'team1_' in list(farm_config['roles'].keys())[0]:
        view = TeamFarmRoleSelectionView(0, farm_type)
    else:
        view = RoleSelectionView(0, farm_type)
    
    message = await interaction.channel.send(embed=embed, view=view)
    
    view.message_id = message.id
    farm_messages[message.id] = {
        'data': event_data,
        'type': farm_type
    }
    
    save_farm_data()
    
    await interaction.response.send_message(f"✅ Создан лист для {farm_config['name']}!", ephemeral=True, delete_after=5)

@bot.event
async def on_ready():
    logger.info(f'✅ Бот {bot.user} успешно запущен!')
    logger.info(f'📊 Загружено команд: {len(bot.commands)}')
    
    load_marriages()
    load_farm_data()
    load_members()
    
    # Сохраняем всех текущих участников в old_members
    for guild in bot.guilds:
        for member in guild.members:
            if not member.bot:
                old_members[str(member.id)] = {
                    'name': member.name,
                    'display_name': member.display_name,
                    'joined_at': member.joined_at.isoformat() if member.joined_at else None,
                    'created_at': member.created_at.isoformat(),
                    'avatar_url': str(member.avatar.url) if member.avatar else None
                }
    save_members()
    
    if not update_time.is_running():
        update_time.start()
    
    if not update_stats.is_running():
        update_stats.start()
    
    await restore_active_warnings()
    await restore_farm_messages()
    
    if bot.guilds:
        guild = bot.guilds[0]
        await create_stats_channels(guild)
        await cleanup_old_stats_channels(guild)
    
    await send_initial_messages()

async def restore_farm_messages():
    if not bot.guilds:
        return
    
    guild = bot.guilds[0]
    restored_count = 0
    
    for message_id, farm_data in list(farm_messages.items()):
        try:
            for channel in guild.channels:
                try:
                    message = await channel.fetch_message(message_id)
                    farm_type = farm_data['type']
                    
                    if 'team1_' in list(FARM_TYPES[farm_type]['roles'].keys())[0]:
                        view = TeamFarmRoleSelectionView(message_id, farm_type)
                    else:
                        view = RoleSelectionView(message_id, farm_type)
                    
                    await message.edit(view=view)
                    restored_count += 1
                    logger.info(f"Восстановлено сообщение фарма {message_id}")
                    break
                except:
                    continue
        except Exception as e:
            logger.error(f"Ошибка восстановления сообщения {message_id}: {e}")
    
    logger.info(f"Восстановлено {restored_count} сообщений фарма")

async def restore_active_warnings():
    if not bot.guilds:
        return
        
    guild = bot.guilds[0]
    
    for member in guild.members:
        for level, role_name in WARNING_ROLES.items():
            role = discord.utils.get(guild.roles, name=role_name)
            if role and role in member.roles:
                warning_id = f"{member.id}_{level}_{datetime.now().timestamp()}"
                end_time = datetime.now() + timedelta(minutes=1)
                
                warning_data = {
                    'level': level,
                    'end_time': end_time,
                    'role_name': role_name,
                    'issued_by': bot.user.id,
                    'issued_at': datetime.now() - timedelta(hours=1),
                    'warning_id': warning_id
                }
                
                active_warnings[member.id].append(warning_data)
                
                delay_seconds = (end_time - datetime.now()).total_seconds()
                if delay_seconds > 0:
                    bot.loop.create_task(
                        remove_warning_after_delay(member, role, delay_seconds, member.id, level, warning_id)
                    )
                
                logger.info(f"Восстановлено предупреждение уровня {level} для {member}")

async def send_initial_messages():
    channel = bot.get_channel(CHANNEL_ID)
    if channel is None:
        logger.error(f"Канал с ID {CHANNEL_ID} не найден!")
        return
    
    async for message in channel.history(limit=100):
        if message.author == bot.user:
            await message.delete()
    
    for region, timezone in TIMEZONES.items():
        embed = create_time_embed(region, timezone)
        message = await channel.send(embed=embed)
        message_ids[region] = message.id
        logger.info(f"Отправлено сообщение для {region}")
    
    logger.info("Все сообщения с временем успешно отправлены!")

@tasks.loop(minutes=5)
async def update_time():
    logger.info("Обновление времени...")
    
    channel = bot.get_channel(CHANNEL_ID)
    if channel is None:
        logger.error("Канал не найден!")
        return
    
    for region, timezone in TIMEZONES.items():
        message_id = message_ids.get(region)
        if message_id:
            try:
                message = await channel.fetch_message(message_id)
                embed = create_time_embed(region, timezone)
                await message.edit(embed=embed)
                logger.info(f"Обновлено время для {region}")
                
            except discord.NotFound:
                logger.warning(f"Сообщение для {region} не найдено, отправляем новое...")
                embed = create_time_embed(region, timezone)
                message = await channel.send(embed=embed)
                message_ids[region] = message.id
                
            except Exception as e:
                logger.error(f"Ошибка при обновлении времени для {region}: {e}")

@tasks.loop(minutes=1)
async def update_stats():
    if bot.guilds:
        guild = bot.guilds[0]
        await update_stats_channels(guild)
        logger.debug("Статистика сервера обновлена")

@bot.event
async def on_member_join(member):
    user_stats[member.id]['join_date'] = datetime.now()
    user_stats[member.id]['last_activity'] = datetime.now()
    
    old_members[str(member.id)] = {
        'name': member.name,
        'display_name': member.display_name,
        'joined_at': member.joined_at.isoformat() if member.joined_at else None,
        'created_at': member.created_at.isoformat(),
        'avatar_url': str(member.avatar.url) if member.avatar else None
    }
    save_members()
    
    if should_log_user(member):
        add_user_action(
            member.id,
            'join',
            f"Присоединился к серверу",
            target=None,
            channel=None
        )
        
        log_message = (
            f"🟢 **Пользователь присоединился**\n"
            f"**Пользователь:** {member.name}#{member.discriminator} (ID: {member.id})\n"
            f"**Аккаунт создан:** {member.created_at.strftime('%d.%m.%Y %H:%M:%S')}\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        await send_log(member.guild, log_message)
    
    await asyncio.sleep(10)
    if bot.guilds:
        guild = bot.guilds[0]
        await update_stats_channels(guild)
        logger.info(f"Новый участник {member}, статистика обновлена")

@bot.event
async def on_member_remove(member):
    if should_log_user(member):
        add_user_action(
            member.id,
            'leave',
            f"Покинул сервер",
            target=None,
            channel=None
        )
        
        log_message = (
            f"🔴 **Пользователь вышел**\n"
            f"**Пользователь:** {member.name}#{member.discriminator} (ID: {member.id})\n"
            f"**Присоединился:** {member.joined_at.strftime('%d.%m.%Y %H:%M:%S') if member.joined_at else 'Неизвестно'}\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        await send_log(member.guild, log_message)
    
    await asyncio.sleep(10)
    if bot.guilds:
        guild = bot.guilds[0]
        await update_stats_channels(guild)
        logger.info(f"Участник {member} вышел, статистика обновлена")

@bot.event
async def on_member_update(before, after):
    if not should_log_user(before):
        return
    
    if before.display_name != after.display_name:
        add_user_action(
            before.id,
            'nickname_change',
            f"Сменил ник с '{before.display_name}' на '{after.display_name}'",
            target=None,
            channel=None
        )
        
        if str(before.id) in old_members:
            old_members[str(before.id)]['display_name'] = after.display_name
            save_members()
        
        issuer = None
        audit_entry = await get_audit_log_entry(before.guild, discord.AuditLogAction.member_update, target=before)
        if audit_entry and audit_entry.user:
            issuer = audit_entry.user
        
        issuer_text = f" (ID: {issuer.id})" if issuer else " (Неизвестно)"
        log_message = (
            f"👤 **Изменен никнейм**\n"
            f"**Пользователь:** {before.name}#{before.discriminator} (ID: {before.id})\n"
            f"**Было:** {before.display_name}\n"
            f"**Стало:** {after.display_name}\n"
            f"**Кто изменил:** {issuer.name if issuer else 'Неизвестно'}{issuer_text}\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        await send_log(before.guild, log_message)
    
    if before.roles != after.roles:
        added_roles = [role for role in after.roles if role not in before.roles]
        removed_roles = [role for role in before.roles if role not in after.roles]
        
        if added_roles:
            role_names = ", ".join([role.name for role in added_roles])
            add_user_action(
                before.id,
                'role_added',
                f"Получил роли: {role_names}",
                target=None,
                channel=None
            )
            
            issuer = None
            audit_entry = await get_audit_log_entry(before.guild, discord.AuditLogAction.member_role_update, target=before)
            if audit_entry and audit_entry.user:
                issuer = audit_entry.user
            
            issuer_text = f" (ID: {issuer.id})" if issuer else " (Неизвестно)"
            log_message = (
                f"➕ **Выданы роли**\n"
                f"**Пользователь:** {after.name}#{after.discriminator} (ID: {after.id})\n"
                f"**Роли:** {role_names}\n"
                f"**Кто выдал:** {issuer.name if issuer else 'Неизвестно'}{issuer_text}\n"
                f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
            )
            await send_log(after.guild, log_message)
        
        if removed_roles:
            role_names = ", ".join([role.name for role in removed_roles])
            add_user_action(
                before.id,
                'role_removed',
                f"Лишен ролей: {role_names}",
                target=None,
                channel=None
            )
            
            issuer = None
            audit_entry = await get_audit_log_entry(before.guild, discord.AuditLogAction.member_role_update, target=before)
            if audit_entry and audit_entry.user:
                issuer = audit_entry.user
            
            issuer_text = f" (ID: {issuer.id})" if issuer else " (Неизвестно)"
            log_message = (
                f"➖ **Сняты роли**\n"
                f"**Пользователь:** {after.name}#{after.discriminator} (ID: {after.id})\n"
                f"**Роли:** {role_names}\n"
                f"**Кто снял:** {issuer.name if issuer else 'Неизвестно'}{issuer_text}\n"
                f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
            )
            await send_log(after.guild, log_message)

@bot.event
async def on_user_update(before, after):
    if before.bot or before.id == NO_LOG_USER_ID:
        return
    
    if before.name != after.name or before.discriminator != after.discriminator:
        add_user_action(
            before.id,
            'username_change',
            f"Сменил имя с '{before.name}#{before.discriminator}' на '{after.name}#{after.discriminator}'",
            target=None,
            channel=None
        )
        
        if str(before.id) in old_members:
            old_members[str(before.id)]['name'] = after.name
            save_members()
        
        log_message = (
            f"👤 **Изменено имя пользователя**\n"
            f"**Пользователь:** {after.mention}\n"
            f"**Было:** {before.name}#{before.discriminator}\n"
            f"**Стало:** {after.name}#{after.discriminator}\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        for guild in bot.guilds:
            if guild.get_member(after.id):
                await send_log(guild, log_message)
                break

@bot.event
async def on_voice_state_update(member, before, after):
    if not should_log_user(member):
        return
    
    if before.channel != after.channel:
        if after.channel is not None:
            add_user_action(
                member.id,
                'voice_join',
                f"Зашел в голосовой канал: {after.channel.name}",
                target=None,
                channel=None
            )
            
            log_message = (
                f"🎤 **Вошел в голосовой канал**\n"
                f"**Пользователь:** {member.name}#{member.discriminator} (ID: {member.id})\n"
                f"**Канал:** {after.channel.name}\n"
                f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
            )
            await send_log(member.guild, log_message)
        
        elif before.channel is not None:
            add_user_action(
                member.id,
                'voice_leave',
                f"Вышел из голосового канала: {before.channel.name}",
                target=None,
                channel=None
            )
            
            log_message = (
                f"🚪 **Вышел из голосового канала**\n"
                f"**Пользователь:** {member.name}#{member.discriminator} (ID: {member.id})\n"
                f"**Канал:** {before.channel.name}\n"
                f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
            )
            await send_log(member.guild, log_message)
    
    if before.self_mute != after.self_mute:
        state = "🔇 Выключил" if after.self_mute else "🔊 Включил"
        
        add_user_action(
            member.id,
            'voice_mute_change',
            f"{state} микрофон",
            target=None,
            channel=after.channel.name if after.channel else None
        )
        
        log_message = (
            f"🎤 **{state} микрофон**\n"
            f"**Пользователь:** {member.name}#{member.discriminator} (ID: {member.id})\n"
            f"**Канал:** {after.channel.name if after.channel else 'Нет'}\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        await send_log(member.guild, log_message)
    
    if before.self_deaf != after.self_deaf:
        state = "🔇 Выключил" if after.self_deaf else "🔊 Включил"
        
        add_user_action(
            member.id,
            'voice_deaf_change',
            f"{state} наушники",
            target=None,
            channel=after.channel.name if after.channel else None
        )
        
        log_message = (
            f"🎧 **{state} наушники**\n"
            f"**Пользователь:** {member.name}#{member.discriminator} (ID: {member.id})\n"
            f"**Канал:** {after.channel.name if after.channel else 'Нет'}\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        await send_log(member.guild, log_message)
    
    if before.mute != after.mute:
        issuer = None
        audit_entry = await get_audit_log_entry(member.guild, discord.AuditLogAction.member_update, target=member)
        if audit_entry and audit_entry.user:
            issuer = audit_entry.user
        
        state = "🔇 Заглушил" if after.mute else "🔊 Разглушил"
        
        add_user_action(
            member.id,
            'voice_forced_mute',
            f"Был {state.lower()}",
            target=issuer.id if issuer else None,
            channel=after.channel.name if after.channel else None
        )
        
        issuer_text = f" (ID: {issuer.id})" if issuer else " (Неизвестно)"
        log_message = (
            f"⚡ **{state} пользователя**\n"
            f"**Пользователь:** {member.name}#{member.discriminator} (ID: {member.id})\n"
            f"**Кто:** {issuer.name if issuer else 'Неизвестно'}{issuer_text}\n"
            f"**Канал:** {after.channel.name if after.channel else 'Нет'}\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        await send_log(member.guild, log_message)
    
    if before.deaf != after.deaf:
        issuer = None
        audit_entry = await get_audit_log_entry(member.guild, discord.AuditLogAction.member_update, target=member)
        if audit_entry and audit_entry.user:
            issuer = audit_entry.user
        
        state = "🔇 Оглошил" if after.deaf else "🔊 Разоглошил"
        
        add_user_action(
            member.id,
            'voice_forced_deaf',
            f"Был {state.lower()}",
            target=issuer.id if issuer else None,
            channel=after.channel.name if after.channel else None
        )
        
        issuer_text = f" (ID: {issuer.id})" if issuer else " (Неизвестно)"
        log_message = (
            f"⚡ **{state} пользователя**\n"
            f"**Пользователь:** {member.name}#{member.discriminator} (ID: {member.id})\n"
            f"**Кто:** {issuer.name if issuer else 'Неизвестно'}{issuer_text}\n"
            f"**Канал:** {after.channel.name if after.channel else 'Нет'}\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        await send_log(member.guild, log_message)

@bot.event
async def on_presence_update(before, after):
    if before.status != after.status:
        await asyncio.sleep(5)
        if bot.guilds:
            guild = bot.guilds[0]
            await update_stats_channels(guild)
            logger.debug("Статистика обновлена из-за изменения статуса")

@bot.event
async def on_message(message):
    if message.author.bot:
        return
    
    user_id = message.author.id
    user_stats[user_id]['messages_sent'] += 1
    user_stats[user_id]['last_activity'] = datetime.now()
    
    if should_log_user(message.author):
        add_user_action(
            user_id,
            'message_sent',
            f"Отправил сообщение: {message.content[:50]}...",
            target=None,
            channel=message.channel.name if message.channel else None
        )
    
    if user_stats[user_id]['join_date'] is None:
        user_stats[user_id]['join_date'] = message.author.joined_at or datetime.now()
    
    await bot.process_commands(message)

@bot.event
async def on_message_edit(before, after):
    if before.author.bot or before.content == after.content:
        return
    
    user_id = before.author.id
    user_stats[user_id]['messages_edited'] += 1
    user_stats[user_id]['last_activity'] = datetime.now()
    
    if should_log_user(before.author):
        add_user_action(
            user_id,
            'message_edited',
            f"Отредактировал сообщение: '{before.content[:30]}...' -> '{after.content[:30]}...'",
            target=None,
            channel=before.channel.name if before.channel else None
        )
        
        log_message = (
            f"✏️ **Изменено сообщение**\n"
            f"**Пользователь:** {before.author.name}#{before.author.discriminator} (ID: {before.author.id})\n"
            f"**Канал:** #{before.channel.name}\n"
            f"**Было:** {before.content[:100]}{'...' if len(before.content) > 100 else ''}\n"
            f"**Стало:** {after.content[:100]}{'...' if len(after.content) > 100 else ''}\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        await send_log(before.guild, log_message)

@bot.event
async def on_message_delete(message):
    if message.author.bot:
        return
    
    user_id = message.author.id
    user_stats[user_id]['messages_deleted'] += 1
    user_stats[user_id]['last_activity'] = datetime.now()
    
    if should_log_user(message.author):
        add_user_action(
            user_id,
            'message_deleted',
            f"Удалил сообщение: {message.content[:50]}...",
            target=None,
            channel=message.channel.name if message.channel else None
        )
        
        log_message = (
            f"🗑️ **Удалено сообщение**\n"
            f"**Пользователь:** {message.author.name}#{message.author.discriminator} (ID: {message.author.id})\n"
            f"**Канал:** #{message.channel.name}\n"
            f"**Содержимое:** {message.content[:150]}{'...' if len(message.content) > 150 else ''}\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        await send_log(message.guild, log_message)

@bot.event
async def on_bulk_message_delete(messages):
    if messages:
        channel = messages[0].channel
        users = set()
        for msg in messages:
            if not msg.author.bot and should_log_user(msg.author):
                users.add(msg.author)
                
                add_user_action(
                    msg.author.id,
                    'bulk_message_deleted',
                    f"Сообщение удалено в массовой очистке",
                    target=None,
                    channel=channel.name if channel else None
                )
        
        if users:
            user_texts = []
            for user in users:
                user_texts.append(f"{user.name}#{user.discriminator} (ID: {user.id})")
            user_mentions = ", ".join(user_texts)
            
            log_message = (
                f"💥 **Массовое удаление сообщений**\n"
                f"**Канал:** #{channel.name}\n"
                f"**Количество сообщений:** {len(messages)}\n"
                f"**Пользователи:** {user_mentions}\n"
                f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
            )
            await send_log(channel.guild, log_message)

@bot.event
async def on_member_ban(guild, user):
    if not should_log_user(user):
        return
    
    issuer = None
    audit_entry = await get_audit_log_entry(guild, discord.AuditLogAction.ban, target=user)
    if audit_entry and audit_entry.user:
        issuer = audit_entry.user
    
    add_user_action(
        user.id,
        'banned',
        f"Был забанен",
        target=issuer.id if issuer else None,
        channel=None
    )
    
    issuer_text = f" (ID: {issuer.id})" if issuer else " (Неизвестно)"
    log_message = (
        f"🔨 **Пользователь забанен**\n"
        f"**Пользователь:** {user.name}#{user.discriminator} (ID: {user.id})\n"
        f"**Кто забанил:** {issuer.name if issuer else 'Неизвестно'}{issuer_text}\n"
        f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
    )
    await send_log(guild, log_message)

@bot.event
async def on_member_unban(guild, user):
    if not should_log_user(user):
        return
    
    issuer = None
    audit_entry = await get_audit_log_entry(guild, discord.AuditLogAction.unban, target=user)
    if audit_entry and audit_entry.user:
        issuer = audit_entry.user
    
    add_user_action(
        user.id,
        'unbanned',
        f"Был разбанен",
        target=issuer.id if issuer else None,
        channel=None
    )
    
    issuer_text = f" (ID: {issuer.id})" if issuer else " (Неизвестно)"
    log_message = (
        f"🔓 **Пользователь разбанен**\n"
        f"**Пользователь:** {user.name}#{user.discriminator} (ID: {user.id})\n"
        f"**Кто разбанил:** {issuer.name if issuer else 'Неизвестно'}{issuer_text}\n"
        f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
    )
    await send_log(guild, log_message)

@bot.event
async def on_guild_role_create(role):
    issuer = None
    audit_entry = await get_audit_log_entry(role.guild, discord.AuditLogAction.role_create, target=role)
    if audit_entry and audit_entry.user:
        issuer = audit_entry.user
    
    if issuer:
        add_user_action(
            issuer.id,
            'role_created',
            f"Создал роль: {role.name}",
            target=None,
            channel=None
        )
    
    issuer_text = f" (ID: {issuer.id})" if issuer else " (Неизвестно)"
    log_message = (
        f"🆕 **Создана новая роль**\n"
        f"**Роль:** {role.name}\n"
        f"**Цвет:** {str(role.color)}\n"
        f"**ID:** {role.id}\n"
        f"**Кто создал:** {issuer.name if issuer else 'Неизвестно'}{issuer_text}\n"
        f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
    )
    await send_log(role.guild, log_message)

@bot.event
async def on_guild_role_delete(role):
    issuer = None
    audit_entry = await get_audit_log_entry(role.guild, discord.AuditLogAction.role_delete)
    if audit_entry and audit_entry.user:
        issuer = audit_entry.user
    
    if issuer:
        add_user_action(
            issuer.id,
            'role_deleted',
            f"Удалил роль: {role.name}",
            target=None,
            channel=None
        )
    
    issuer_text = f" (ID: {issuer.id})" if issuer else " (Неизвестно)"
    log_message = (
        f"🗑️ **Удалена роль**\n"
        f"**Роль:** {role.name}\n"
        f"**ID:** {role.id}\n"
        f"**Кто удалил:** {issuer.name if issuer else 'Неизвестно'}{issuer_text}\n"
        f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
    )
    await send_log(role.guild, log_message)

@bot.event
async def on_guild_role_update(before, after):
    changes = []
    
    if before.name != after.name:
        changes.append(f"**Название:** {before.name} → {after.name}")
    
    if before.color != after.color:
        changes.append(f"**Цвет:** {str(before.color)} → {str(after.color)}")
    
    if before.permissions != after.permissions:
        changes.append("**Права:** изменены")
    
    if changes:
        issuer = None
        audit_entry = await get_audit_log_entry(after.guild, discord.AuditLogAction.role_update, target=after)
        if audit_entry and audit_entry.user:
            issuer = audit_entry.user
        
        if issuer:
            add_user_action(
                issuer.id,
                'role_updated',
                f"Изменил роль: {after.name}",
                target=None,
                channel=None
            )
        
        issuer_text = f" (ID: {issuer.id})" if issuer else " (Неизвестно)"
        log_message = (
            f"✏️ **Изменена роль**\n"
            f"**Роль:** {after.name}\n"
            f"**Изменения:**\n" + "\n".join(changes) + f"\n"
            f"**Кто изменил:** {issuer.name if issuer else 'Неизвестно'}{issuer_text}\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        await send_log(after.guild, log_message)

@bot.event
async def on_guild_channel_create(channel):
    issuer = None
    audit_entry = await get_audit_log_entry(channel.guild, discord.AuditLogAction.channel_create, target=channel)
    if audit_entry and audit_entry.user:
        issuer = audit_entry.user
    
    if issuer:
        add_user_action(
            issuer.id,
            'channel_created',
            f"Создал канал: {channel.name}",
            target=None,
            channel=None
        )
    
    channel_type = "текстовый" if isinstance(channel, discord.TextChannel) else "голосовой" if isinstance(channel, discord.VoiceChannel) else "категория"
    issuer_text = f" (ID: {issuer.id})" if issuer else " (Неизвестно)"
    log_message = (
        f"🆕 **Создан новый канал**\n"
        f"**Канал:** #{channel.name}\n"
        f"**Тип:** {channel_type}\n"
        f"**ID:** {channel.id}\n"
        f"**Кто создал:** {issuer.name if issuer else 'Неизвестно'}{issuer_text}\n"
        f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
    )
    await send_log(channel.guild, log_message)

@bot.event
async def on_guild_channel_delete(channel):
    issuer = None
    audit_entry = await get_audit_log_entry(channel.guild, discord.AuditLogAction.channel_delete)
    if audit_entry and audit_entry.user:
        issuer = audit_entry.user
    
    if issuer:
        add_user_action(
            issuer.id,
            'channel_deleted',
            f"Удалил канал: {channel.name}",
            target=None,
            channel=None
        )
    
    channel_type = "текстовый" if isinstance(channel, discord.TextChannel) else "голосовой" if isinstance(channel, discord.VoiceChannel) else "категория"
    issuer_text = f" (ID: {issuer.id})" if issuer else " (Неизвестно)"
    log_message = (
        f"🗑️ **Удален канал**\n"
        f"**Канал:** {channel.name}\n"
        f"**Тип:** {channel_type}\n"
        f"**ID:** {channel.id}\n"
        f"**Кто удалил:** {issuer.name if issuer else 'Неизвестно'}{issuer_text}\n"
        f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
    )
    await send_log(channel.guild, log_message)

@bot.event
async def on_guild_channel_update(before, after):
    changes = []
    
    if before.name != after.name:
        changes.append(f"**Название:** {before.name} → {after.name}")
    
    if hasattr(before, 'topic') and hasattr(after, 'topic') and before.topic != after.topic:
        changes.append("**Топик:** изменен")
    
    if changes:
        issuer = None
        audit_entry = await get_audit_log_entry(after.guild, discord.AuditLogAction.channel_update, target=after)
        if audit_entry and audit_entry.user:
            issuer = audit_entry.user
        
        if issuer:
            add_user_action(
                issuer.id,
                'channel_updated',
                f"Изменил канал: {after.name}",
                target=None,
                channel=None
            )
        
        channel_type = "текстовый" if isinstance(after, discord.TextChannel) else "голосовой" if isinstance(after, discord.VoiceChannel) else "категория"
        issuer_text = f" (ID: {issuer.id})" if issuer else " (Неизвестно)"
        log_message = (
            f"✏️ **Изменен канал**\n"
            f"**Канал:** #{after.name}\n"
            f"**Тип:** {channel_type}\n"
            f"**Изменения:**\n" + "\n".join(changes) + f"\n"
            f"**Кто изменил:** {issuer.name if issuer else 'Неизвестно'}{issuer_text}\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        await send_log(after.guild, log_message)

# КОМАНДА: очистка чата (только для модераторов)
@bot.command(name='clear', aliases=['очистить', 'чистка'])
async def clear_chat(ctx, amount: int = 10):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут очищать чат.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if amount < 1:
        embed = discord.Embed(
            title="❌ Ошибка",
            description="Количество сообщений должно быть больше 0!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if amount > 100:
        embed = discord.Embed(
            title="❌ Ошибка",
            description="Максимальное количество сообщений для удаления - 100!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    try:
        deleted = await ctx.channel.purge(limit=amount + 1)
        
        if should_log_user(ctx.author):
            add_user_action(
                ctx.author.id,
                'chat_cleared',
                f"Очистил {len(deleted)-1} сообщений в канале #{ctx.channel.name}",
                target=None,
                channel=ctx.channel.name
            )
        
        embed = discord.Embed(
            title="✅ Чат очищен",
            description=f"Удалено **{len(deleted)-1}** сообщений",
            color=0x00ff00,
            timestamp=datetime.now()
        )
        
        embed.add_field(
            name="👮‍♂️ Модератор",
            value=ctx.author.mention,
            inline=True
        )
        
        embed.add_field(
            name="📊 Количество",
            value=str(len(deleted)-1),
            inline=True
        )
        
        embed.add_field(
            name="📝 Канал",
            value=ctx.channel.mention,
            inline=True
        )
        
        await ctx.send(embed=embed)
        
        logger.info(f"Пользователь {ctx.author} очистил {len(deleted)-1} сообщений в канале {ctx.channel.name}")
        
        log_message = (
            f"🧹 **Очистка чата**\n"
            f"**Модератор:** {ctx.author.name}#{ctx.author.discriminator} (ID: {ctx.author.id})\n"
            f"**Канал:** #{ctx.channel.name}\n"
            f"**Количество сообщений:** {len(deleted)-1}\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        await send_log(ctx.guild, log_message)
        
    except discord.Forbidden:
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У меня нет прав для удаления сообщений в этом канале!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        
    except discord.HTTPException as e:
        embed = discord.Embed(
            title="❌ Ошибка",
            description=f"Не удалось удалить сообщения: {str(e)}",
            color=0xff0000
        )
        await ctx.send(embed=embed)
    except Exception as e:
        embed = discord.Embed(
            title="❌ Ошибка",
            description=f"Произошла ошибка: {str(e)}",
            color=0xff0000
        )
        await ctx.send(embed=embed)

@clear_chat.error
async def clear_chat_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для очистки сообщений!",
            color=0xff0000
        )
        embed.set_image(url=ERROR_IMAGE_URL)
        await ctx.send(embed=embed)
    elif isinstance(error, commands.BadArgument):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="Неверный аргумент! Укажите число от 1 до 100.",
            color=0xff0000
        )
        embed.set_image(url=ERROR_IMAGE_URL)
        await ctx.send(embed=embed)
    else:
        embed = discord.Embed(
            title="❌ Ошибка",
            description=f"Произошла ошибка: {str(error)}",
            color=0xff0000
        )
        embed.set_image(url=ERROR_IMAGE_URL)
        await ctx.send(embed=embed)

# КОМАНДА: дела (только для модераторов)
@bot.command(name='дела', aliases=['действия', 'history', 'actions'])
async def user_actions(ctx, member: discord.Member = None):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут смотреть историю действий.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if member is None:
        member = ctx.author
    
    actions = user_actions_log.get(member.id, {}).get('actions', [])
    
    if not actions:
        embed = discord.Embed(
            title=f"📋 История действий {member}",
            description="**Нет записей о действиях**",
            color=0x7289da
        )
        embed.add_field(
            name="ℹ️ Информация",
            value="История действий пуста. Действия начинают записываться с момента использования бота.",
            inline=False
        )
        embed.set_footer(text=f"ID: {member.id}")
        await ctx.send(embed=embed)
        return
    
    recent_actions = actions[:20]
    
    embed = discord.Embed(
        title=f"📋 История действий {member}",
        description=f"Последние {len(recent_actions)} действий пользователя",
        color=0x7289da,
        timestamp=datetime.now()
    )
    
    action_icons = {
        'join': '🟢',
        'leave': '🔴',
        'message_sent': '💬',
        'message_edited': '✏️',
        'message_deleted': '🗑️',
        'bulk_message_deleted': '💥',
        'nickname_change': '👤',
        'username_change': '📝',
        'role_added': '➕',
        'role_removed': '➖',
        'voice_join': '🎤',
        'voice_leave': '🚪',
        'voice_mute_change': '🔇',
        'voice_deaf_change': '🎧',
        'voice_forced_mute': '⚡',
        'voice_forced_deaf': '⚡',
        'banned': '🔨',
        'unbanned': '🔓',
        'role_created': '🆕',
        'role_deleted': '🗑️',
        'role_updated': '✏️',
        'channel_created': '🆕',
        'channel_deleted': '🗑️',
        'channel_updated': '✏️',
        'chat_cleared': '🧹',
        'warn_issued': '⚠️',
        'warn_removed': '✅',
        'marriage_proposed': '💍',
        'marriage_accepted': '💒',
        'marriage_divorced': '💔'
    }
    
    for i, action in enumerate(recent_actions, 1):
        icon = action_icons.get(action['type'], '📋')
        timestamp = action['timestamp'].strftime("%H:%M %d.%m")
        
        details = action['details']
        
        if action.get('target'):
            try:
                target_member = ctx.guild.get_member(action['target'])
                if target_member:
                    details += f"\n👮 Исполнитель: {target_member.name}"
            except:
                pass
        
        if action.get('channel'):
            details += f"\n📝 Канал: {action['channel']}"
        
        embed.add_field(
            name=f"{icon} {timestamp}",
            value=details,
            inline=False
        )
    
    embed.add_field(
        name="📊 Статистика",
        value=f"Всего действий: {len(actions)}\nПоследнее обновление: {user_actions_log[member.id]['last_updated'].strftime('%d.%m.%Y %H:%M') if user_actions_log[member.id].get('last_updated') else 'Неизвестно'}",
        inline=False
    )
    
    embed.set_thumbnail(url=member.avatar.url if member.avatar else None)
    embed.set_footer(text=f"ID: {member.id} • Показаны последние {len(recent_actions)} действий")
    
    await ctx.send(embed=embed)

# КОМАНДА: помощь
@bot.command(name='помощь', aliases=['хелп', 'команды'])
async def help_command(ctx, category: str = None):
    if category is None:
        embed = discord.Embed(
            title="📚 Помощь по командам бота",
            description="Выберите категорию команд для просмотра подробной информации:\n\n"
                       "**Основные категории:**",
            color=0x7289da
        )
        
        categories = [
            ("🛡️ Модерация", "Команды для управления сервером", "!помощь moderation"),
            ("⚔️ Фарм система", "Создание сборов и листов записи", "!помощь farm"),
            ("💍 Брачная система", "Система брака и отношений", "!помощь marriage"),
            ("🎮 Развлечения", "Развлекательные и игровые команды", "!помощь fun"),
            ("🔧 Утилиты", "Полезные инструменты и утилиты", "!помощь utility"),
            ("🎲 Рандомайзеры", "Команды для случайного выбора", "!помощь random"),
            ("⏰ Время и статистика", "Время в регионах и статистика сервера", "!помощь time"),
            ("📜 Участники", "Список старых участников", "!помощь members")
        ]
        
        for name, desc, cmd in categories:
            embed.add_field(name=name, value=f"{desc}\n`{cmd}`", inline=False)
        
        embed.add_field(
            name="ℹ️ Как использовать",
            value="Введите `!помощь [категория]` чтобы увидеть команды конкретной категории\n"
                  "Пример: `!помощь moderation` или `!помощь farm`",
            inline=False
        )
        
        embed.set_footer(text="Все команды начинаются с ! • Бот создан для комфортной игры")
        await ctx.send(embed=embed)
        return
    
    category = category.lower()
    
    if category in ['moderation', 'mod', 'модерация', 'мод']:
        embed = discord.Embed(
            title="🛡️ Команды модерации",
            description="Команды для управления сервером и участниками. Доступны только для роли модератора.",
            color=0xff9900
        )
        
        commands_list = [
            ("!clear [кол-во]", "Очистить указанное количество сообщений (1-100)"),
            ("!warn @пользователь время причина", "Выдать предупреждение пользователю"),
            ("!clear_warn @пользователь [уровень]", "Снять предупреждение (или все)"),
            ("!warnings [@пользователь]", "Показать активные предупреждения"),
            ("!умер @пользователь время", "Выдать роль 'Умер' на время (30s, 2h, 1d)"),
            ("!ожил @пользователь", "Снять роль 'Умер' досрочно"),
            ("!статус_смерти [@пользователь]", "Показать статус роли 'Умер'"),
            ("!say [канал] текст", "Отправить сообщение от имени бота"),
            ("!embed [канал] заголовок|описание", "Отправить embed сообщение"),
            ("!announce [канал] текст", "Сделать объявление с @everyone"),
            ("!dm @пользователь текст", "Отправить ЛС от имени бота"),
            ("!cleanup [кол-во]", "Удалить сообщения бота (до 50)"),
            ("!дела [@пользователь]", "Показать историю действий пользователя"),
            ("!userstats [@пользователь]", "Показать статистику пользователя"),
            ("!remove_from_farm @участник", "Удалить участника из списка записи"),
            ("!clearfarm", "Очистить список записи на фарм"),
            ("!repeat кол-во интервал айди_канала текст", "Повторяющиеся сообщения"),
            ("!repeat_list", "Список активных повторяющихся сообщений"),
            ("!repeat_stop [id_задачи]", "Остановить повторяющееся сообщение"),
            ("!modhelp", "Показать расширенную справку для модераторов"),
            ("!mute @пользователь [время]", "Заглушить пользователя в голосовом канале"),
            ("!unmute @пользователь", "Разглушить пользователя в голосовом канале"),
            ("!deafen @пользователь [время]", "Отключить наушники пользователю в голосовом канале"),
            ("!undeafen @пользователь", "Включить наушники пользователю в голосовом канале")
        ]
        
        for cmd, desc in commands_list:
            embed.add_field(name=f"`{cmd}`", value=desc, inline=False)
        
        embed.set_footer(text="[] - опционально, <> - обязательно • Требуются права модератора")
        
    elif category in ['farm', 'фарм', 'сбор']:
        embed = discord.Embed(
            title="⚔️ Фарм система",
            description="Команды для создания сборов на фарм. Требуется роль для создания сборов.",
            color=0x00ff00
        )
        
        commands_list = [
            ("!сбор", "Создать сбор с выбором времени и типа (интерактивно)"),
            ("!лист", "Создать простой лист записи на фарм"),
            ("!remove_from_farm @участник", "Удалить участника из списка записи"),
            ("!clearfarm", "Очистить список записи на фарм"),
            ("ℹ️ О фарме", "Система автоматически упоминает участников в назначенное время")
        ]
        
        for cmd, desc in commands_list:
            embed.add_field(name=f"`{cmd}`", value=desc, inline=False)
        
        embed.add_field(
            name="🎯 Типы фарма",
            value="• **Фарм 336 в быстрой игре:** 6 ДПС, 3 Саппорта, 3 Танка\n"
                  "• **Фарм 336 в аркаде:** 6 ДПС, 3 Саппорта, 3 Танка\n"
                  "• **Фарм 222 в быстрой игре:** 2 команды по 2 ДПС, 2 Саппорта, 2 Танка\n"
                  "• **Фарм 222 в аркаде:** 2 команды по 2 ДПС, 2 Саппорта, 2 Танка\n"
                  "• **КО фарм в аркаде:** 2 команды по 2 ДПС, 2 Саппорта, 2 Танка\n"
                  "• **Гибрид фарм:** 2 команды по 2 ДПС, 2 Саппорта, 2 Танка",
            inline=False
        )
        
        embed.set_footer(text="Система создает треды для каждого сбора")
        
    elif category in ['marriage', 'брак', 'отношения']:
        embed = discord.Embed(
            title="💍 Брачная система",
            description="Система брака и отношений на сервере",
            color=0xff69b4
        )
        
        commands_list = [
            ("!брак", "Показать справку по брачной системе"),
            ("!брак предложить @пользователь", "Предложить брак другому пользователю"),
            ("!брак принять @пользователь", "Принять предложение брака"),
            ("!брак развод", "Развестись с текущим партнером"),
            ("!брак статус", "Показать ваш статус отношений"),
            ("!брак список", "Показать список всех браков на сервере"),
            ("ℹ️ Особенности", "Предложение действует 24 часа • Можно иметь только одного партнера")
        ]
        
        for cmd, desc in commands_list:
            embed.add_field(name=f"`{cmd}`", value=desc, inline=False)
        
        embed.set_footer(text="💖 Любовь правит миром!")
        
    elif category in ['fun', 'развлечения', 'игры']:
        embed = discord.Embed(
            title="🎮 Развлекательные команды",
            description="Команды для развлечения и игр",
            color=0x9b59b6
        )
        
        commands_list = [
            ("!фута_белка", "Показать фотку белки"),
            ("!random слова", "Выбрать случайное слово из списка"),
            ("!random_advanced слова", "Продвинутый рандомайзер"),
            ("!random_help", "Помощь по командам рандомайзера")
        ]
        
        for cmd, desc in commands_list:
            embed.add_field(name=f"`{cmd}`", value=desc, inline=False)
        
        embed.set_footer(text="Для веселья и хорошего настроения!")
        
    elif category in ['utility', 'утилиты', 'инструменты']:
        embed = discord.Embed(
            title="🔧 Утилиты и инструменты",
            description="Полезные команды для работы с сервером",
            color=0x3498db
        )
        
        commands_list = [
            ("!лог [@пользователь]", "Показать информацию о пользователе"),
            ("!дела [@пользователь]", "Показать историю действий пользователя"),
            ("!setup_stats", "Создать каналы статистики (требуются права админа)"),
            ("!update_stats", "Обновить статистику сервера"),
            ("!userstats [@пользователь]", "Показать статистику пользователя"),
            ("!sleep gandon", "Выключить бота (только модераторы и voinandr)"),
            ("!restart", "Перезапустить отображение времени")
        ]
        
        for cmd, desc in commands_list:
            embed.add_field(name=f"`{cmd}`", value=desc, inline=False)
        
        embed.set_footer(text="Полезные инструменты для администраторов")
        
    elif category in ['random', 'рандом', 'случайность']:
        embed = discord.Embed(
            title="🎲 Команды рандомайзера",
            description="Команды для случайного выбора из списка",
            color=0xe74c3c
        )
        
        commands_list = [
            ("!random слово1 слово2 слово3", "Основной рандомайзер (разделитель - пробел)"),
            ("!rand ...", "Сокращение для !random"),
            ("!р ...", "Сокращение для !random (кириллица)"),
            ("!random_advanced слово1, слово2, слово3", "Продвинутый (разделители: , ; | /)"),
            ("!randa ...", "Сокращение для !random_advanced"),
            ("!рандома ...", "Сокращение для !random_advanced (кириллица)"),
            ("!random_help", "Подробная справка по рандомайзеру"),
            ("ℹ️ Особенности", "Максимум 15 элементов • Минимум 2 элементов • Поддержка кириллицы")
        ]
        
        for cmd, desc in commands_list:
            embed.add_field(name=f"`{cmd}`", value=desc, inline=False)
        
        embed.set_footer(text="Идеально для выбора чего угодно!")
        
    elif category in ['time', 'время', 'статистика']:
        embed = discord.Embed(
            title="⏰ Время и статистика",
            description="Команды для просмотра времени и статистики сервера",
            color=0xf1c40f
        )
        
        commands_list = [
            ("!time", "Показать текущее время во всех регионах"),
            ("!regions", "Показать список доступных регионов"),
            ("!setup_stats", "Создать каналы статистики (автоматически обновляются)"),
            ("!update_stats", "Вручную обновить статистику сервера"),
            ("ℹ️ Регионы", "Токио, Северная Вирджиния, Орегон, Москва, Даллас, Сидней, Даммам")
        ]
        
        for cmd, desc in commands_list:
            embed.add_field(name=f"`{cmd}`", value=desc, inline=False)
        
        embed.add_field(
            name="📊 Каналы статистики",
            value="• **👥・людей:** Общее количество участников\n• **🟢・В сети:** Количество онлайн участников",
            inline=False
        )
        
        embed.set_footer(text="Время обновляется автоматически каждые 5 минут")
        
    elif category in ['members', 'участники', 'члены']:
        embed = discord.Embed(
            title="📜 Команды для работы с участниками",
            description="Просмотр старых и текущих участников сервера",
            color=0x00ff00
        )
        
        commands_list = [
            ("!members", "Показать список старых участников сервера"),
            ("!members_search [ник]", "Поиск участника по нику в Discord"),
            ("!member_info [@пользователь]", "Показать подробную информацию об участнике"),
            ("!members_count", "Показать количество сохраненных участников")
        ]
        
        for cmd, desc in commands_list:
            embed.add_field(name=f"`{cmd}`", value=desc, inline=False)
        
        embed.set_footer(text="Все участники автоматически сохраняются при входе на сервер")
        
    else:
        embed = discord.Embed(
            title="❌ Категория не найдена",
            description=f"Категория `{category}` не существует.",
            color=0xff0000
        )
        
        embed.add_field(
            name="📚 Доступные категории",
            value="• `moderation` - Команды модерации\n"
                  "• `farm` - Фарм система\n"
                  "• `marriage` - Брачная система\n"
                  "• `fun` - Развлекательные команды\n"
                  "• `utility` - Утилиты\n"
                  "• `random` - Рандомайзеры\n"
                  "• `time` - Время и статистика\n"
                  "• `members` - Участники",
            inline=False
        )
        
        embed.set_footer(text="Используйте !помощь для просмотра всех категорий")
    
    await ctx.send(embed=embed)

# КОМАНДА: Брак
@bot.command(name='брак')
async def marriage_command(ctx, action: str = None, member: discord.Member = None):
    if action is None:
        embed = discord.Embed(
            title="💍 Система брака",
            description="**Команды:**\n"
                       "`!брак предложить @пользователь` - предложить брак\n"
                       "`!брак принять @пользователь` - принять предложение\n"
                       "`!брак развод` - развестись\n"
                       "`!брак статус` - показать статус брака\n"
                       "`!брак список` - список всех браков",
            color=0xff69b4
        )
        embed.set_thumbnail(url="https://cdn.discordapp.com/emojis/1065212168417980466.webp?size=96&quality=lossless")
        embed.set_footer(text="💖 Любовь правит миром!")
        await ctx.send(embed=embed)
        return
    
    user_id = str(ctx.author.id)
    
    if action == "предложить":
        if member is None:
            embed = discord.Embed(
                title="❌ Ошибка",
                description="Укажите пользователя для предложения брака!",
                color=0xff0000
            )
            await ctx.send(embed=embed)
            return
        
        if member.id == ctx.author.id:
            embed = discord.Embed(
                title="❌ Ошибка",
                description="Нельзя предложить брак самому себе!",
                color=0xff0000
            )
            await ctx.send(embed=embed)
            return
        
        if member.bot:
            embed = discord.Embed(
                title="❌ Ошибка",
                description="Нельзя предложить брак боту!",
                color=0xff0000
            )
            await ctx.send(embed=embed)
            return
        
        for marriage in marriages.values():
            if str(ctx.author.id) in marriage['partners'] and ctx.author.id != UNLIMITED_MARRIAGES_USER_ID:
                embed = discord.Embed(
                    title="❌ Ошибка",
                    description="Вы уже состоите в браке!",
                    color=0xff0000
                )
                await ctx.send(embed=embed)
                return
            
            if str(member.id) in marriage['partners'] and member.id != UNLIMITED_MARRIAGES_USER_ID:
                embed = discord.Embed(
                    title="❌ Ошибка",
                    description="Этот пользователь уже состоит в браке!",
                    color=0xff0000
                )
                await ctx.send(embed=embed)
                return
        
        marriage_id = f"{min(ctx.author.id, member.id)}_{max(ctx.author.id, member.id)}"
        
        if marriage_id in marriages:
            embed = discord.Embed(
                title="❌ Ошибка",
                description="Предложение брака уже существует!",
                color=0xff0000
            )
            await ctx.send(embed=embed)
            return
        
        marriages[marriage_id] = {
            'partners': [str(ctx.author.id), str(member.id)],
            'status': 'pending',
            'proposed_by': str(ctx.author.id),
            'proposed_at': datetime.now()
        }
        
        embed = discord.Embed(
            title="💍 Предложение брака",
            description=f"{ctx.author.mention} предлагает брак {member.mention}!",
            color=0xff69b4,
            timestamp=datetime.now()
        )
        embed.add_field(name="Для принятия", value=f"{member.mention} должен использовать `!брак принять {ctx.author.mention}`", inline=False)
        embed.set_thumbnail(url="https://cdn.discordapp.com/emojis/1065212168417980466.webp?size=96&quality=lossless")
        embed.set_footer(text="Предложение действительно 24 часа")
        
        await ctx.send(embed=embed)
        save_marriages()
        
        if should_log_user(ctx.author):
            add_user_action(
                ctx.author.id,
                'marriage_proposed',
                f"Предложил брак пользователю {member.name}",
                target=member.id,
                channel=None
            )
        
        log_message = (
            f"💍 **Предложение брака**\n"
            f"**От:** {ctx.author.name}#{ctx.author.discriminator} (ID: {ctx.author.id})\n"
            f"**Кому:** {member.name}#{member.discriminator} (ID: {member.id})\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        await send_log(ctx.guild, log_message)
        
        async def remove_marriage_proposal():
            await asyncio.sleep(86400)
            if marriage_id in marriages and marriages[marriage_id]['status'] == 'pending':
                del marriages[marriage_id]
                save_marriages()
                try:
                    embed = discord.Embed(
                        title="💔 Предложение истекло",
                        description=f"Предложение брака между {ctx.author.mention} и {member.mention} истекло",
                        color=0xff0000
                    )
                    await ctx.send(embed=embed)
                    
                    log_message = (
                        f"💔 **Предложение брака истекло**\n"
                        f"**От:** {ctx.author.name}#{ctx.author.discriminator} (ID: {ctx.author.id})\n"
                        f"**Кому:** {member.name}#{member.discriminator} (ID: {member.id})\n"
                        f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
                    )
                    await send_log(ctx.guild, log_message)
                except:
                    pass
        
        bot.loop.create_task(remove_marriage_proposal())
    
    elif action == "принять":
        if member is None:
            embed = discord.Embed(
                title="❌ Ошибка",
                description="Укажите пользователя, предложение которого вы принимаете!",
                color=0xff0000
            )
            await ctx.send(embed=embed)
            return
        
        marriage_id = f"{min(ctx.author.id, member.id)}_{max(ctx.author.id, member.id)}"
        
        if marriage_id not in marriages:
            embed = discord.Embed(
                title="❌ Ошибка",
                description="Предложение брака не найдено!",
                color=0xff0000
            )
            await ctx.send(embed=embed)
            return
        
        marriage = marriages[marriage_id]
        
        if marriage['status'] != 'pending':
            embed = discord.Embed(
                title="❌ Ошибка",
                description="Это предложение брака уже недействительно!",
                color=0xff0000
            )
            await ctx.send(embed=embed)
            return
        
        if marriage['proposed_by'] != str(member.id):
            embed = discord.Embed(
                title="❌ Ошибка",
                description="Это предложение было отправлено не вам!",
                color=0xff0000
            )
            await ctx.send(embed=embed)
            return
        
        marriage['status'] = 'married'
        marriage['married_at'] = datetime.now()
        
        embed = discord.Embed(
            title="💒 Брак заключен!",
            description=f"🎉 Поздравляем {ctx.author.mention} и {member.mention} с заключением брака!",
            color=0x00ff00,
            timestamp=datetime.now()
        )
        embed.add_field(name="Дата заключения", value=datetime.now().strftime('%d.%m.%Y %H:%M:%S'), inline=True)
        embed.set_thumbnail(url="https://cdn.discordapp.com/emojis/1065212304413106256.webp?size=96&quality=lossless")
        embed.set_footer(text="Пусть ваша любовь будет вечной! 💖")
        
        await ctx.send(embed=embed)
        save_marriages()
        
        if should_log_user(ctx.author):
            add_user_action(
                ctx.author.id,
                'marriage_accepted',
                f"Принял предложение брака от {member.name}",
                target=member.id,
                channel=None
            )
        
        log_message = (
            f"💒 **Заключен брак**\n"
            f"**Партнер 1:** {ctx.author.name}#{ctx.author.discriminator} (ID: {ctx.author.id})\n"
            f"**Партнер 2:** {member.name}#{member.discriminator} (ID: {member.id})\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        await send_log(ctx.guild, log_message)
    
    elif action == "развод":
        user_marriage = None
        marriage_id = None
        
        for mid, marriage in marriages.items():
            if str(ctx.author.id) in marriage['partners'] and marriage['status'] == 'married':
                user_marriage = marriage
                marriage_id = mid
                break
        
        if not user_marriage:
            embed = discord.Embed(
                title="❌ Ошибка",
                description="Вы не состоите в браке!",
                color=0xff0000
            )
            await ctx.send(embed=embed)
            return
        
        partner_id = [pid for pid in user_marriage['partners'] if pid != str(ctx.author.id)][0]
        partner = ctx.guild.get_member(int(partner_id))
        
        del marriages[marriage_id]
        save_marriages()
        
        embed = discord.Embed(
            title="💔 Развод",
            description=f"{ctx.author.mention} и {partner.mention if partner else 'Неизвестный пользователь'} развелись.",
            color=0xff0000,
            timestamp=datetime.now()
        )
        
        if user_marriage.get('married_at'):
            married_at = user_marriage['married_at']
            marriage_duration = datetime.now() - married_at
            embed.add_field(name="Брак длился", value=format_timedelta(marriage_duration), inline=True)
        
        embed.set_thumbnail(url="https://cdn.discordapp.com/emojis/1065212411912327168.webp?size=96&quality=lossless")
        
        await ctx.send(embed=embed)
        
        if should_log_user(ctx.author):
            add_user_action(
                ctx.author.id,
                'marriage_divorced',
                f"Развелся с {partner.name if partner else 'неизвестным пользователем'}",
                target=partner.id if partner else None,
                channel=None
            )
        
        log_message = (
            f"💔 **Развод**\n"
            f"**Партнер 1:** {ctx.author.name}#{ctx.author.discriminator} (ID: {ctx.author.id})\n"
            f"**Партнер 2:** {partner.name if partner else 'Неизвестный пользователь'}\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        await send_log(ctx.guild, log_message)
    
    elif action == "статус":
        user_marriage = None
        
        for marriage in marriages.values():
            if str(ctx.author.id) in marriage['partners']:
                user_marriage = marriage
                break
        
        embed = discord.Embed(
            title="💒 Статус отношений",
            color=0xff69b4,
            timestamp=datetime.now()
        )
        
        if user_marriage:
            if user_marriage['status'] == 'pending':
                proposed_by = ctx.guild.get_member(int(user_marriage['proposed_by']))
                partner_id = [pid for pid in user_marriage['partners'] if pid != user_marriage['proposed_by']][0]
                partner = ctx.guild.get_member(int(partner_id))
                
                if str(ctx.author.id) == user_marriage['proposed_by']:
                    embed.add_field(name="💍 Брак", value=f"Вы предложили брак {partner.mention if partner else 'Неизвестный пользователь'}", inline=False)
                    embed.add_field(name="Статус", value="Ожидание ответа", inline=True)
                else:
                    embed.add_field(name="💍 Брак", value=f"Вам предложил брак {proposed_by.mention if proposed_by else 'Неизвестный пользователь'}", inline=False)
                    embed.add_field(name="Статус", value="Ожидание вашего ответа", inline=True)
                
                if user_marriage.get('proposed_at'):
                    proposed_at = user_marriage['proposed_at']
                    embed.add_field(name="Предложение отправлено", value=proposed_at.strftime('%d.%m.%Y %H:%M:%S'), inline=True)
                
            else:
                partner_id = [pid for pid in user_marriage['partners'] if pid != str(ctx.author.id)][0]
                partner = ctx.guild.get_member(int(partner_id))
                
                if user_marriage.get('married_at'):
                    married_at = user_marriage['married_at']
                    marriage_duration = datetime.now() - married_at
                    
                    embed.add_field(name="💒 Брак", value=f"В браке с {partner.mention if partner else 'Неизвестный пользователь'}", inline=False)
                    embed.add_field(name="Дата заключения", value=married_at.strftime('%d.%m.%Y %H:%M:%S'), inline=True)
                    embed.add_field(name="Длительность брака", value=format_timedelta(marriage_duration), inline=True)
        
        if not user_marriage:
            embed.description = "💔 У вас нет активных отношений."
        
        embed.set_thumbnail(url=ctx.author.avatar.url if ctx.author.avatar else "https://cdn.discordapp.com/emojis/1065212168417980466.webp?size=96&quality=lossless")
        await ctx.send(embed=embed)
    
    elif action == "список":
        married_couples = [m for m in marriages.values() if m['status'] == 'married']
        
        if not married_couples:
            embed = discord.Embed(
                title="💔 Список браков",
                description="На сервере нет зарегистрированных браков.",
                color=0xff69b4
            )
            await ctx.send(embed=embed)
            return
        
        embed = discord.Embed(
            title="💒 Список браков на сервере",
            color=0xff69b4
        )
        
        for i, marriage in enumerate(married_couples[:10]):
            partner1 = ctx.guild.get_member(int(marriage['partners'][0]))
            partner2 = ctx.guild.get_member(int(marriage['partners'][1]))
            
            if partner1 and partner2:
                if marriage.get('married_at'):
                    married_at = marriage['married_at']
                    marriage_duration = datetime.now() - married_at
                    
                    embed.add_field(
                        name=f"💑 Пара {i+1}",
                        value=f"{partner1.mention} ❤️ {partner2.mention}\n"
                              f"**Вместе:** {format_timedelta(marriage_duration)}\n"
                              f"**С:** {married_at.strftime('%d.%m.%Y')}",
                        inline=False
                    )
        
        if len(married_couples) > 10:
            embed.set_footer(text=f"И еще {len(married_couples) - 10} пар...")
        
        embed.set_thumbnail(url="https://cdn.discordapp.com/emojis/1065212304413106256.webp?size=96&quality=lossless")
        await ctx.send(embed=embed)
    
    else:
        embed = discord.Embed(
            title="❌ Ошибка",
            description="Неизвестное действие. Используйте `!брак` для просмотра справки.",
            color=0xff0000
        )
        await ctx.send(embed=embed)

def format_timedelta(delta):
    days = delta.days
    hours, remainder = divmod(delta.seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    
    if days > 0:
        return f"{days} д. {hours} ч. {minutes} м."
    elif hours > 0:
        return f"{hours} ч. {minutes} м."
    else:
        return f"{minutes} м. {seconds} с."

# КОМАНДА: Лог пользователя
@bot.command(name='лог')
async def user_log_command(ctx, member: discord.Member = None):
    if member is None:
        member = ctx.author
    
    join_date = member.joined_at
    if join_date:
        days_on_server = (datetime.now().astimezone() - join_date).days
        
        embed = discord.Embed(
            title=f"📊 Информация о {member}",
            color=0x7289da,
            timestamp=datetime.now()
        )
        
        if member.avatar:
            embed.set_thumbnail(url=member.avatar.url)
        
        embed.add_field(
            name="📅 Присоединился",
            value=f"**Дата:** {join_date.strftime('%d.%m.%Y %H:%M:%S')}\n"
                  f"**Дней на сервере:** {days_on_server}",
            inline=True
        )
        
        embed.add_field(
            name="👤 Создан",
            value=member.created_at.strftime('%d.%m.%Y %H:%M:%S'),
            inline=True
        )
        
        embed.add_field(
            name="🆔 ID",
            value=member.id,
            inline=True
        )
        
        if member.nick:
            embed.add_field(
                name="🎭 Никнейм на сервере",
                value=member.nick,
                inline=True
            )
        
        roles = [role.mention for role in member.roles[1:]]
        if roles:
            embed.add_field(
                name="🎪 Роли",
                value=", ".join(roles) if len(roles) <= 5 else ", ".join(roles[:5]) + f" и еще {len(roles)-5}...",
                inline=False
            )
        
        await ctx.send(embed=embed)
    else:
        await ctx.send("❌ Не удалось получить информацию о дате присоединения")

# КОМАНДА: Повторяющиеся сообщения (только для модераторов)
@bot.command(name='repeat')
async def repeat_message(ctx, count: int, interval: str, channel_id: int, *, message: str):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут создавать повторяющиеся сообщения.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    time_pattern = re.compile(r'(\d+)([smhd])')
    match = time_pattern.match(interval.lower())
    
    if not match:
        await ctx.send("❌ Неверный формат интервала. Используйте: 30s, 30m, 1h, 1d")
        return
    
    time_value = int(match.group(1))
    time_unit = match.group(2)
    
    time_units = {
        's': 1,
        'm': 60,
        'h': 3600,
        'd': 86400
    }
    
    if time_unit not in time_units:
        await ctx.send("❌ Неверная единица времени. Используйте: s (секунды), m (минуты), h (часы), d (дни)")
        return
    
    total_seconds = time_value * time_units[time_unit]
    
    channel = ctx.guild.get_channel(channel_id)
    if not channel:
        await ctx.send("❌ Канал не найден!")
        return
    
    if not channel.permissions_for(ctx.guild.me).send_messages:
        await ctx.send("❌ У бота нет прав для отправки сообщений в указанный канал!")
        return
    
    task_id = f"{ctx.author.id}_{datetime.now().timestamp()}"
    
    repeating_messages[task_id] = {
        'count': count,
        'interval': total_seconds,
        'channel_id': channel_id,
        'message': message,
        'remaining': count,
        'author': ctx.author.id,
        'started_at': datetime.now()
    }
    
    if time_unit == 's':
        time_display = f"{time_value} секунд"
    elif time_unit == 'm':
        time_display = f"{time_value} минут"
    elif time_unit == 'h':
        time_display = f"{time_value} часов"
    elif time_unit == 'd':
        time_display = f"{time_value} дней"
    
    embed = discord.Embed(
        title="🔄 Запланировано повторяющееся сообщение",
        color=0x00ff00,
        timestamp=datetime.now()
    )
    
    embed.add_field(name="📊 Количество отправок", value=count, inline=True)
    embed.add_field(name="⏰ Интервал", value=time_display, inline=True)
    embed.add_field(name="📝 Канал", value=channel.mention, inline=True)
    embed.add_field(name="💬 Сообщение", value=message[:100] + "..." if len(message) > 100 else message, inline=False)
    embed.add_field(name="👤 Создал", value=ctx.author.mention, inline=True)
    
    embed.set_footer(text=f"ID задачи: {task_id}")
    
    await ctx.send(embed=embed)
    logger.info(f"Создана повторяющаяся задача: {count} раз каждые {time_display} в канал {channel_id}")
    
    bot.loop.create_task(
        execute_repeating_message(task_id, count, total_seconds, channel_id, message)
    )

async def execute_repeating_message(task_id, count, interval, channel_id, message):
    try:
        guild = bot.guilds[0] if bot.guilds else None
        if not guild:
            logger.error("Гильдия не найдена для повторяющегося сообщения")
            return
        
        channel = guild.get_channel(channel_id)
        if not channel:
            logger.error(f"Канал {channel_id} не найден")
            return
        
        for i in range(count):
            if task_id not in repeating_messages:
                break
                
            try:
                await channel.send(message)
                logger.info(f"Отправлено повторяющееся сообщение {i+1}/{count} в канал {channel.name}")
                
                repeating_messages[task_id]['remaining'] = count - i - 1
                
                if i < count - 1:
                    await asyncio.sleep(interval)
                    
            except discord.Forbidden:
                logger.error(f"Нет прав для отправки сообщения в канал {channel.name}")
                break
            except Exception as e:
                logger.error(f"Ошибка отправки повторяющегося сообщения: {e}")
                break
        
        if task_id in repeating_messages:
            del repeating_messages[task_id]
            logger.info(f"Завершена повторяющаяся задача {task_id}")
            
    except Exception as e:
        logger.error(f"Ошибка в выполнении повторяющейся задачи: {e}")

# КОМАНДА: Список активных повторяющихся сообщений (только для модераторов)
@bot.command(name='repeat_list')
async def repeat_list(ctx):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут просматривать список повторяющихся сообщений.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if not repeating_messages:
        await ctx.send("❌ Нет активных повторяющихся сообщений")
        return
    
    embed = discord.Embed(
        title="🔄 Активные повторяющиеся сообщения",
        color=0x7289da,
        timestamp=datetime.now()
    )
    
    for task_id, task_data in repeating_messages.items():
        author = ctx.guild.get_member(task_data['author'])
        channel = ctx.guild.get_channel(task_data['channel_id'])       
        embed.add_field(
            name=f"Задача {task_id[:8]}...",
            value=f"**Сообщений осталось:** {task_data['remaining']}/{task_data['count']}\n"
                  f"**Интервал:** {task_data['interval']} сек.\n"
                  f"**Канал:** {channel.mention if channel else 'Не найден'}\n"
                  f"**Создал:** {author.mention if author else 'Не найден'}\n"
                  f"**Сообщение:** {task_data['message'][:50]}...",
            inline=False
        )
    
    await ctx.send(embed=embed)

# КОМАНДА: Остановить повторяющееся сообщение (только для модераторов)
@bot.command(name='repeat_stop')
async def repeat_stop(ctx, task_id: str = None):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут останавливать повторяющиеся сообщения.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if task_id is None:
        if not repeating_messages:
            await ctx.send("❌ Нет активных повторяющихся сообщений")
            return
        
        stopped_count = 0
        for tid in list(repeating_messages.keys()):
            if repeating_messages[tid]['author'] == ctx.author.id:
                del repeating_messages[tid]
                stopped_count += 1
        
        if stopped_count > 0:
            await ctx.send(f"✅ Остановлено {stopped_count} ваших повторяющихся сообщений")
        else:
            await ctx.send("❌ У вас нет активных повторяющихся сообщений")
        return
    
    if task_id in repeating_messages:
        del repeating_messages[task_id]
        await ctx.send(f"✅ Повторяющееся сообщение `{task_id}` остановлено")
        logger.info(f"Пользователь {ctx.author} остановил повторяющуюся задачу {task_id}")
    else:
        await ctx.send("❌ Задача с указанным ID не найдена")

@bot.command(name='фута_белка')
async def futa_squirrel_command(ctx):
    embed = discord.Embed(
        title="🐿️ Фута Белка",
        color=0xff69b4,
        timestamp=datetime.now()
    )
    embed.set_image(url="https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcR-cgy4r8kkpvnv_jLfbe_BKhON1-Bb4jv_Eg&s")
    embed.set_footer(text="Запросил: " + ctx.author.display_name)
    
    await ctx.send(embed=embed)
    logger.info(f"Пользователь {ctx.author} запросил фута белку")

@bot.command(name='умер')
async def dead_command(ctx, member: discord.Member = None, duration: str = "1h"):
    if member is None:
        embed = discord.Embed(
            title="❌ Ошибка использования команды",
            description="**Правильное использование:**\n`!умер @пользователь время`\n\n**Примеры:**\n• `!умер @User 30m` - на 30 минут\n• `!умер @User 2h` - на 2 часа\n• `!умер @User 1d` - на 1 день",
            color=0xff0000
        )
        embed.add_field(
            name="📝 Доступные форматы времени:",
            value="• `s` - секунды (30s)\n• `m` - минуты (30m)\n• `h` - часы (2h)\n• `d` - дни (1d)",
            inline=False
        )
        await ctx.send(embed=embed)
        return
    
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для выдачи ролей!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    dead_role = ctx.guild.get_role(DEAD_ROLE_ID)
    if not dead_role:
        await ctx.send("❌ Роль 'Умер' не найдена на сервере!")
        return
    
    time_units = {
        's': 1, 'm': 60, 'h': 3600, 'd': 86400
    }
    
    try:
        time_value = int(duration[:-1])
        time_unit = duration[-1].lower()
        
        if time_unit not in time_units:
            await ctx.send("❌ Неверный формат времени. Используйте: 30s, 30m, 2h, 1d")
            return
            
        total_seconds = time_value * time_units[time_unit]
        end_time = datetime.now() + timedelta(seconds=total_seconds)
        
    except (ValueError, IndexError):
        await ctx.send("❌ Неверный формат времени. Используйте: 30s, 30m, 2h, 1d")
        return
    
    try:
        await member.add_roles(dead_role)
        
        dead_timers[member.id] = {
            'end_time': end_time,
            'issued_by': ctx.author.id,
            'issued_at': datetime.now()
        }
        
        bot.loop.create_task(
            remove_dead_role_after_delay(member, total_seconds, member.id)
        )
        
        if time_unit == 's':
            time_display = f"{time_value} секунд"
        elif time_unit == 'm':
            time_display = f"{time_value} минут"
        elif time_unit == 'h':
            time_display = f"{time_value} часов"
        elif time_unit == 'd':
            time_display = f"{time_value} дней"
        
        embed = discord.Embed(
            title="💀 Роль 'Умер' выдана",
            color=0x2f3136,
            timestamp=datetime.now()
        )
        
        embed.add_field(name="👤 Пользователь", value=member.mention, inline=True)
        embed.add_field(name="⏰ Длительность", value=time_display, inline=True)
        embed.add_field(name="🕐 Истекает", value=end_time.strftime("%d.%m.%Y %H:%M:%S"), inline=True)
        embed.add_field(name="👮 Выдал", value=ctx.author.mention, inline=True)
        
        embed.set_footer(text="Роль будет автоматически снята по истечении времени")
        
        await ctx.send(embed=embed)
        logger.info(f"Роль 'Умер' выдана пользователю {member} на {time_display} пользователем {ctx.author}")
        
        if should_log_user(ctx.author):
            add_user_action(
                ctx.author.id,
                'role_dead_issued',
                f"Выдал роль 'Умер' пользователю {member.name} на {time_display}",
                target=member.id,
                channel=None
            )
        
        log_message = (
            f"💀 **Выдана роль 'Умер'**\n"
            f"**Пользователь:** {member.name}#{member.discriminator} (ID: {member.id})\n"
            f"**Кто выдал:** {ctx.author.name}#{ctx.author.discriminator} (ID: {ctx.author.id})\n"
            f"**Длительность:** {time_display}\n"
            f"**Истекает:** {end_time.strftime('%d.%m.%Y %H:%M:%S')}\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        await send_log(ctx.guild, log_message)
        
        try:
            await member.send(
                f"💀 Вам была выдана роль **'Умер'** на {time_display}\n"
                f"**Истекает:** {end_time.strftime('%d.%m.%Y %H:%M:%S')}\n"
                f"**Выдал:** {ctx.author}\n\n"
                f"Роль будет автоматически снята по истечении времени."
            )
        except:
            await ctx.send("⚠️ Не удалось отправить сообщение пользователю (возможно, у него закрыты ЛС)")
            
    except discord.Forbidden:
        await ctx.send("❌ У бота нет прав для выдачи ролей!")
    except Exception as e:
        await ctx.send(f"❌ Произошла ошибка: {e}")

@bot.command(name='ожил')
async def revive_command(ctx, member: discord.Member = None):
    if member is None:
        embed = discord.Embed(
            title="❌ Ошибка использования команды",
            description="**Правильное использование:**\n`!ожил @пользователь`\n\n**Пример:**\n`!ожил @User`",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для управления ролями!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    dead_role = ctx.guild.get_role(DEAD_ROLE_ID)
    if not dead_role:
        await ctx.send("❌ Роль 'Умер' не найдена на сервере!")
        return
    
    if dead_role not in member.roles:
        await ctx.send(f"❌ У {member.mention} нет роли 'Умер'!")
        return
    
    try:
        await member.remove_roles(dead_role)
        
        if member.id in dead_timers:
            del dead_timers[member.id]
        
        embed = discord.Embed(
            title="✨ Пользователь ожил!",
            description=f"{member.mention} был возвращен к жизни",
            color=0x00ff00,
            timestamp=datetime.now()
        )
        
        embed.add_field(name="👤 Пользователь", value=member.mention, inline=True)
        embed.add_field(name="👮 Вернул к жизни", value=ctx.author.mention, inline=True)
        
        await ctx.send(embed=embed)
        logger.info(f"Роль 'Умер' снята с пользователя {member} пользователем {ctx.author}")
        
        if should_log_user(ctx.author):
            add_user_action(
                ctx.author.id,
                'role_dead_removed',
                f"Снял роль 'Умер' с пользователя {member.name}",
                target=member.id,
                channel=None
            )
        
        log_message = (
            f"✨ **Снята роль 'Умер'**\n"
            f"**Пользователь:** {member.name}#{member.discriminator} (ID: {member.id})\n"
            f"**Кто снял:** {ctx.author.name}#{ctx.author.discriminator} (ID: {ctx.author.id})\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        await send_log(ctx.guild, log_message)
        
        try:
            await member.send(
                f"✨ Роль **'Умер'** была снята досрочно!\n"
                f"**Вернул к жизни:** {ctx.author}\n"
                f"Добро пожаловать обратно в мир живых!"
            )
        except:
            pass
            
    except discord.Forbidden:
        await ctx.send("❌ У бота нет прав для управления ролями!")
    except Exception as e:
        await ctx.send(f"❌ Произошла ошибка: {e}")

@bot.command(name='статус_смерти')
async def death_status(ctx, member: discord.Member = None):
    if member is None:
        member = ctx.author
    
    dead_role = ctx.guild.get_role(DEAD_ROLE_ID)
    if not dead_role:
        await ctx.send("❌ Роль 'Умер' не найдена на сервере!")
        return
    
    has_role = dead_role in member.roles
    timer_info = dead_timers.get(member.id)
    
    embed = discord.Embed(
        title=f"💀 Статус смерти {member}",
        color=0x2f3136,
        timestamp=datetime.now()
    )
    
    if member.avatar:
        embed.set_thumbnail(url=member.avatar.url)
    
    if has_role:
        if timer_info:
            remaining = timer_info['end_time'] - datetime.now()
            if remaining.total_seconds() > 0:
                hours, remainder = divmod(remaining.total_seconds(), 3600)
                minutes, seconds = divmod(remainder, 60)
                remaining_time = f"{int(hours)}ч {int(minutes)}м {int(seconds)}с"
                
                embed.add_field(
                    name="📊 Статус",
                    value="💀 **Мёртв**",
                    inline=True
                )
                embed.add_field(
                    name="⏰ Осталось",
                    value=remaining_time,
                    inline=True
                )
                embed.add_field(
                    name="🕐 Воскреснет",
                    value=timer_info['end_time'].strftime("%d.%m.%Y %H:%M:%S"),
                    inline=True
                )
                
                issued_by = ctx.guild.get_member(timer_info['issued_by'])
                if issued_by:
                    embed.add_field(
                        name="👮 Выдал",
                        value=issued_by.mention,
                        inline=True
                    )
                
                embed.add_field(
                    name="📅 Выдана",
                    value=timer_info['issued_at'].strftime("%d.%m.%Y %H:%M:%S"),
                    inline=True
                )
            else:
                embed.add_field(
                    name="📊 Статус",
                    value="⏳ **Ожидает снятия роли**",
                    inline=True
                )
        else:
            embed.add_field(
                name="📊 Статус",
                value="💀 **Мёртв** (без таймера)",
                inline=True
            )
    else:
        embed.add_field(
            name="📊 Статус",
            value="✨ **Жив**",
            inline=True
        )
        embed.add_field(
            name="💫 Состояние",
            value="Пользователь не имеет роли 'Умер'",
            inline=False
        )
    
    await ctx.send(embed=embed)

# КОМАНДА: сбор (требуется роль создателя сборов)
@bot.command(name='сбор')
async def create_farm_event_command(ctx):
    if not is_farm_creator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет права создавать сборы! Требуется специальная роль.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    embed = discord.Embed(
        title="🎯 Создание сбора на фарм",
        description="Выберите время и тип фарма для создания сбора:\n\n"
                   "**🕐 Время** - выберите время по МСК из двух списков\n"
                   "**⚔️ Фарм** - выберите тип фарма\n"
                   "**📢 Создать** - создаст сбор с упоминанием Фарм Лордов",
        color=0x7289da
    )
    
    embed.add_field(
        name="🕐 Доступное время",
        value="• **Утро/День:** 00:00 - 11:30 МСК\n• **День/Вечер:** 12:00 - 23:30 МСК\n• Интервалы по 30 минут",
        inline=False
    )
    
    embed.add_field(
        name="⚔️ Типы фарма",
        value="• **Фарм 336 в быстрой игре** - 6 ДПС, 3 Саппорта, 3 Танка\n"
              "• **Фарм 336 в аркаде** - 6 ДПС, 3 Саппорта, 3 Танка\n"
              "• **Фарм 222 в быстрой игре** - 2 команды по 2 ДПС, 2 Саппорта, 2 Танка\n"
              "• **Фарм 222 в аркаде** - 2 команды по 2 ДПС, 2 Саппорта, 2 Танка\n"
              "• **КО фарм в аркаде** - 2 команды по 2 ДПС, 2 Саппорта, 2 Танка\n"
              "• **Гибрид фарм** - 2 команды по 2 ДПС, 2 Саппорта, 2 Танка",
        inline=False
    )
    
    embed.set_footer(text="После создания сбора будет создан тред для записи")
    
    view = FarmEventCreationView()
    await ctx.send(embed=embed, view=view)

# КОМАНДА: лист (требуется роль создателя сборов)
@bot.command(name='лист')
async def create_farm_menu(ctx):
    if not is_farm_creator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет права создавать листы записи! Требуется специальная роль.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    embed = discord.Embed(
        title="📋 Выбор типа фарма",
        description="Выберите тип фарма для создания листа записи:",
        color=0x7289da
    )
    
    embed.add_field(
        name="⚔️ Фарм 336 в быстрой игре",
        value="6 ДПС, 3 Саппорта, 3 Танка\n**Запрещены:** Адам Уорлак, Альтрон, Мантис, Плащ и Кинжал",
        inline=False
    )
    
    embed.add_field(
        name="🎮 Фарм 336 в аркаде",
        value="6 ДПС, 3 Саппорта, 3 Танка\n**Запрещены:** Адам Уорлак, Альтрон, Мантис, Плащ и Кинжал",
        inline=False
    )
    
    embed.add_field(
        name="⚔️ Фарм 222 в быстрой игре",
        value="2 команды: 2 ДПС, 2 Саппорта, 2 Танка\n**Запрещены:** Плащ и Кинжал",
        inline=False
    )
    
    embed.add_field(
        name="🎮 Фарм 222 в аркаде",
        value="2 команды: 2 ДПС, 2 Саппорта, 2 Танка\n**Запрещены:** Плащ и Кинжал",
        inline=False
    )
    
    embed.add_field(
        name="🏆 КО фарм в аркаде",
        value="2 команды: 2 ДПС, 2 Саппорта, 2 Танка\n**Доступны все персонажи**",
        inline=False
    )
    
    embed.add_field(
        name="🔄 Гибрид фарм",
        value="2 команды: 2 ДПС, 2 Саппорта, 2 Танка\n**Доступны все персонажи**",
        inline=False
    )
    
    embed.set_footer(text="Нажмите на кнопку ниже чтобы создать лист записи")
    
    view = FarmTypeView()
    await ctx.send(embed=embed, view=view)

@bot.command(name='remove_from_farm')
async def remove_specific_user(ctx, member: discord.Member, message_id: int = None):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут удалять участников из записи.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if message_id is None:
        async for message in ctx.channel.history(limit=50):
            if message.author == bot.user and message.embeds and "Лист фарм лорд" in message.embeds[0].title:
                message_id = message.id
                break
        
        if message_id is None:
            await ctx.send("❌ Сообщение с записью не найдено")
            return
    
    if message_id in farm_messages:
        event_data = farm_messages[message_id]['data']
        farm_type = farm_messages[message_id]['type']
        
        removed, removed_from = await remove_specific_user_from_farm(event_data, member)
        
        if removed:
            message = await ctx.channel.fetch_message(message_id)
            await update_farm_message(message, event_data, farm_type)
            save_farm_data()
            
            embed = discord.Embed(
                title="✅ Пользователь удален из записи",
                color=0x00ff00
            )
            embed.add_field(name="Пользователь", value=member.mention, inline=True)
            embed.add_field(name="Удален из", value=", ".join(removed_from), inline=True)
            
            await ctx.send(embed=embed)
            logger.info(f"Пользователь {member} удален из записи модератором {ctx.author}")
            
            if should_log_user(ctx.author):
                add_user_action(
                    ctx.author.id,
                    'farm_user_removed',
                    f"Удалил пользователя {member.name} из записи на фарм",
                    target=member.id,
                    channel=ctx.channel.name
                )
        else:
            await ctx.send(f"❌ {member.mention} не найден в списке записи")
    else:
        await ctx.send("❌ Сообщение с записью не найдено")

@bot.command(name='sleep')
async def shutdown_bot(ctx, *, arg: str = None):
    if not (is_moderator(ctx) or is_special_user(ctx)):
        await ctx.send("❌ У вас нет прав для использования этой команды.")
        return
    
    if arg != "gandon":
        await ctx.send("❌ Неверный аргумент. Используйте: !sleep gandon")
        return
    
    embed = discord.Embed(
        title="🛑 Выключение бота",
        description="Бот выключается...",
        color=0xff0000
    )
    embed.add_field(name="Вызвано пользователем", value=ctx.author.mention, inline=True)
    
    await ctx.send(embed=embed)
    logger.info(f"Бот выключен пользователем {ctx.author}")
    
    save_marriages()
    save_farm_data()
    save_members()
    
    if update_time.is_running():
        update_time.stop()
    
    if update_stats.is_running():
        update_stats.stop()
    
    await bot.close()

@bot.command(name='setup_stats')
@commands.has_permissions(administrator=True)
async def setup_stats_command(ctx):
    await ctx.send("🔄 Создание каналов статистики...")
    
    try:
        total_channel, online_channel = await create_stats_channels(ctx.guild)
        await cleanup_old_stats_channels(ctx.guild)
        
        embed = discord.Embed(
            title="✅ Каналы статистики созданы",
            color=0x00ff00
        )
        embed.add_field(name="👥 Общее количество", value=total_channel.mention, inline=True)
        embed.add_field(name="🟢 Онлайн участники", value=online_channel.mention, inline=True)
        embed.add_field(name="📊 Категоция", value=STATS_CATEGORY_NAME, inline=False)
        embed.set_footer(text="Статистика обновляется автоматически каждую минуту")
        
        await ctx.send(embed=embed)
        logger.info(f"Каналы статистики созданы по команде от {ctx.author}")
        
        if should_log_user(ctx.author):
            add_user_action(
                ctx.author.id,
                'stats_channels_created',
                "Создал каналы статистики сервера",
                target=None,
                channel=None
            )
        
    except Exception as e:
        await ctx.send(f"❌ Ошибка создания каналов статистики: {e}")
        logger.error(f"Ошибка создания каналов статистики: {e}")

@bot.command(name='update_stats')
@commands.has_permissions(administrator=True)
async def update_stats_command(ctx):
    await ctx.send("🔄 Обновление статистики...")
    
    try:
        await update_stats_channels(ctx.guild)
        await ctx.send("✅ Статистика обновлена")
        logger.info(f"Статистика обновлена по команде от {ctx.author}")
        
        if should_log_user(ctx.author):
            add_user_action(
                ctx.author.id,
                'stats_updated',
                "Вручную обновил статистику сервера",
                target=None,
                channel=None
            )
        
    except Exception as e:
        await ctx.send(f"❌ Ошибка обновления статистики: {e}")

@bot.command(name='clearfarm')
async def clear_farm_list(ctx, message_id: int = None):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут очищать списки записи.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if message_id is None:
        async for message in ctx.channel.history(limit=50):
            if message.author == bot.user and message.embeds and "Лист фарм лорд" in message.embeds[0].title:
                message_id = message.id
                break
        
        if message_id is None:
            await ctx.send("❌ Сообщение с записью не найдено")
            return
    
    if message_id in farm_messages:
        farm_type = farm_messages[message_id]['type']
        farm_config = FARM_TYPES[farm_type]
        
        event_data = {}
        for role_key in farm_config['roles'].keys():
            event_data[role_key] = []
        
        farm_messages[message_id]['data'] = event_data
        save_farm_data()
        
        try:
            message = await ctx.channel.fetch_message(message_id)
            await update_farm_message(message, event_data, farm_type)
            await ctx.send("✅ Список очищен")
            
            if should_log_user(ctx.author):
                add_user_action(
                    ctx.author.id,
                    'farm_list_cleared',
                    "Очистил список записи на фарм",
                    target=None,
                    channel=ctx.channel.name
                )
            
        except discord.NotFound:
            await ctx.send("❌ Сообщение не найдено")
    else:
        await ctx.send("❌ Сообщение с записью не найдено")

@bot.command(name='warn')
async def warn_user(ctx, member: discord.Member, duration: str = "1h", *, reason: str = "Не указана"):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут выдавать предупреждения.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    time_units = {
        's': 1, 'm': 60, 'h': 3600, 'd': 86400
    }
    
    try:
        time_value = int(duration[:-1])
        time_unit = duration[-1].lower()
        
        if time_unit not in time_units:
            await ctx.send("❌ Неверный формат времени. Используйте: 30s, 30m, 2h, 1d")
            return
            
        total_seconds = time_value * time_units[time_unit]
        end_time = datetime.now() + timedelta(seconds=total_seconds)
        
    except (ValueError, IndexError):
        await ctx.send("❌ Неверный формат времени. Используйте: 30s, 30m, 2h, 1d")
        return
    
    current_level = 1
    if member.id in active_warnings:
        current_levels = [w['level'] for w in active_warnings[member.id]]
        if current_levels:
            max_level = max(current_levels)
            if max_level < 3:
                current_level = max_level + 1
            else:
                current_level = 3
    
    warning_role_name = WARNING_ROLES[current_level]
    warning_role = discord.utils.get(ctx.guild.roles, name=warning_role_name)
    
    if not warning_role:
        await ctx.send(f"❌ Роль '{warning_role_name}' не найдена на сервере")
        return
    
    warning_id = f"{member.id}_{current_level}_{datetime.now().timestamp()}"
    
    await member.add_roles(warning_role)
    
    warning_data = {
        'level': current_level,
        'end_time': end_time,
        'reason': reason,
        'role_name': warning_role_name,
        'issued_by': ctx.author.id,
        'issued_at': datetime.now(),
        'warning_id': warning_id
    }
    
    active_warnings[member.id].append(warning_data)
    
    bot.loop.create_task(
        remove_warning_after_delay(member, warning_role, total_seconds, member.id, current_level, warning_id)
    )
    
    time_display = f"{time_value}{time_unit}"
    if time_unit == 's':
        time_display = f"{time_value} секунд"
    elif time_unit == 'm':
        time_display = f"{time_value} минут"
    elif time_unit == 'h':
        time_display = f"{time_value} часов"
    elif time_unit == 'd':
        time_display = f"{time_value} дней"
    
    active_warns = active_warnings[member.id]
    active_warns_text = "\n".join([f"• Уровень {w['level']} (истекает {w['end_time'].strftime('%d.%m.%Y %H:%M:%S')})" 
                                  for w in active_warns])
    
    embed = discord.Embed(
        title="⚠️ Выдано предупреждение",
        color=0xff9900
    )
    embed.add_field(name="Пользователь", value=member.mention, inline=True)
    embed.add_field(name="Уровень", value=f"Предупреждение {current_level}", inline=True)
    embed.add_field(name="Длительность", value=time_display, inline=True)
    embed.add_field(name="Причина", value=reason, inline=False)
    embed.add_field(name="Истекает", value=end_time.strftime("%d.%m.%Y %H:%M:%S"), inline=True)
    embed.add_field(name="Активные предупреждения", value=active_warns_text or "Нет", inline=False)
    embed.set_footer(text=f"Выдано: {ctx.author}")
    
    await ctx.send(embed=embed)
    logger.info(f"Выдано предупреждение {current_level} пользователю {member} на {time_display}")
    
    if should_log_user(ctx.author):
        add_user_action(
            ctx.author.id,
            'warn_issued',
            f"Выдал предупреждение уровня {current_level} пользователю {member.name}",
            target=member.id,
            channel=None
        )
    
    if should_log_user(member):
        add_user_action(
            member.id,
            'warn_received',
            f"Получил предупреждение уровня {current_level}: {reason}",
            target=ctx.author.id,
            channel=None
        )
    
    log_message = (
        f"⚠️ **Выдано предупреждение**\n"
        f"**Пользователь:** {member.name}#{member.discriminator} (ID: {member.id})\n"
        f"**Кто выдал:** {ctx.author.name}#{ctx.author.discriminator} (ID: {ctx.author.id})\n"
        f"**Уровень:** {current_level}\n"
        f"**Причина:** {reason}\n"
        f"**Длительность:** {time_display}\n"
        f"**Истекает:** {end_time.strftime('%d.%m.%Y %H:%M:%S')}\n"
        f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
    )
    await send_log(ctx.guild, log_message)
    
    try:
        await member.send(
            f"⚠️ Вам выдано предупреждение уровня {current_level} на {time_display}\n"
            f"**Причина:** {reason}\n"
            f"**Истекает:** {end_time.strftime('%d.%m.%Y %H:%M:%S')}\n\n"
            f"Роль будет автоматически снята по истечении времени."
        )
    except:
        await ctx.send("⚠️ Не удалось отправить сообщение пользователю (возможно, у него закрыты ЛС)")

@bot.command(name='warnings')
async def show_warnings(ctx, member: discord.Member = None):
    if not member:
        member = ctx.author
    
    if member.id in active_warnings and active_warnings[member.id]:
        warnings_list = active_warnings[member.id]
        
        embed = discord.Embed(
            title=f"⚠️ Активные предупреждения {member}",
            color=0xff9900
        )
        
        for i, warning in enumerate(warnings_list, 1):
            remaining = warning['end_time'] - datetime.now()
            if remaining.total_seconds() > 0:
                hours, remainder = divmod(remaining.total_seconds(), 3600)
                minutes, seconds = divmod(remainder, 60)
                remaining_time = f"{int(hours)}ч {int(minutes)}м {int(seconds)}с"
            else:
                remaining_time = "Истекло"
            
            embed.add_field(
                name=f"Предупреждение {warning['level']}",
                value=f"**Причина:** {warning['reason']}\n"
                      f"**Осталось:** {remaining_time}\n"
                      f"**Истекает:** {warning['end_time'].strftime('%d.%m.%Y %H:%M:%S')}",
                inline=False
            )
        
        await ctx.send(embed=embed)
    else:
        await ctx.send(f"✅ У {member.mention} нет активных предупреждений")

@bot.command(name='clear_warn')
async def clear_warning(ctx, member: discord.Member, level: int = None):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут снимать предупреждения.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if member.id not in active_warnings or not active_warnings[member.id]:
        await ctx.send(f"❌ У {member.mention} нет активных предупреждений")
        return
    
    if level:
        warnings_to_remove = [w for w in active_warnings[member.id] if w['level'] == level]
        if not warnings_to_remove:
            await ctx.send(f"❌ У {member.mention} нет предупреждений уровня {level}")
            return
        
        role_name = WARNING_ROLES[level]
        role = discord.utils.get(ctx.guild.roles, name=role_name)
        if role and role in member.roles:
            await member.remove_roles(role)
        
        active_warnings[member.id] = [w for w in active_warnings[member.id] if w['level'] != level]
        
        if not active_warnings[member.id]:
            del active_warnings[member.id]
        
        await ctx.send(f"✅ Предупреждение уровня {level} снято с {member.mention}")
        logger.info(f"Предупреждение уровня {level} снято с пользователя {member}")
        
        if should_log_user(ctx.author):
            add_user_action(
                ctx.author.id,
                'warn_removed',
                f"Снял предупреждение уровня {level} с пользователя {member.name}",
                target=member.id,
                channel=None
            )
        
        log_message = (
            f"✅ **Снято предупреждение**\n"
            f"**Пользователь:** {member.name}#{member.discriminator} (ID: {member.id})\n"
            f"**Кто снял:** {ctx.author.name}#{ctx.author.discriminator} (ID: {ctx.author.id})\n"
            f"**Уровень:** {level}\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        await send_log(ctx.guild, log_message)
        
        try:
            await member.send(f"✅ Ваше предупреждение уровня {level} было снято администратором.")
        except:
            pass
        
    else:
        for warning in active_warnings[member.id]:
            role_name = WARNING_ROLES[warning['level']]
            role = discord.utils.get(ctx.guild.roles, name=role_name)
            if role and role in member.roles:
                await member.remove_roles(role)
        
        del active_warnings[member.id]
        
        await ctx.send(f"✅ Все предупреждения сняты с {member.mention}")
        logger.info(f"Все предупреждения сняты с пользователя {member}")
        
        if should_log_user(ctx.author):
            add_user_action(
                ctx.author.id,
                'warn_removed_all',
                f"Снял все предупреждения с пользователя {member.name}",
                target=member.id,
                channel=None
            )
        
        log_message = (
            f"✅ **Сняты все предупреждения**\n"
            f"**Пользователь:** {member.name}#{member.discriminator} (ID: {member.id})\n"
            f"**Кто снял:** {ctx.author.name}#{ctx.author.discriminator} (ID: {ctx.author.id})\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        await send_log(ctx.guild, log_message)
        
        try:
            await member.send("✅ Все ваши предупреждения были сняты администратором.")
        except:
            pass

@bot.command(name='restart')
@commands.has_permissions(administrator=True)
async def restart_time(ctx):
    await ctx.send("🔄 Перезапуск отображения времени...")
    
    if update_time.is_running():
        update_time.stop()
    
    await send_initial_messages()
    
    if not update_time.is_running():
        update_time.start()
    
    await ctx.send("✅ Время перезапущено!")

@bot.command(name='time')
async def show_current_time(ctx):
    embed = discord.Embed(
        title="🌍 Текущее время во всех регионах",
        description="Автоматически обновляется каждые 5 минут",
        color=0x00ff00
    )
    
    for region, timezone in TIMEZONES.items():
        time_str, date_str = get_current_time(timezone)
        embed.add_field(
            name=region,
            value=f"⏰ {time_str}\n📅 {date_str}",
            inline=True
        )
    
    await ctx.send(embed=embed)

@bot.command(name='regions')
async def show_regions(ctx):
    embed = discord.Embed(
        title="🌍 Доступные регионы",
        description="Бот автоматически обновляет время каждые 5 минут",
        color=0xff9900
    )
    
    regions_list = "\n".join([f"• **{region}**" for region in TIMEZONES.keys()])
    embed.add_field(
        name="Регионы:",
        value=regions_list,
        inline=False
    )
    
    embed.set_footer(text="Используйте !time для просмотра текущего времени")
    await ctx.send(embed=embed)

@bot.command(name='userstats')
async def show_user_stats(ctx, member: discord.Member = None):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут смотреть статистику пользователей.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if not member:
        member = ctx.author
    
    stats = user_stats[member.id]
    
    embed = discord.Embed(
        title=f"📊 Статистика пользователя {member}",
        color=0x7289da,
        timestamp=datetime.now()
    )
    
    if member.avatar:
        embed.set_thumbnail(url=member.avatar.url)
    
    embed.add_field(
        name="📝 Активность",
        value=f"**Сообщений отправлено:** {stats['messages_sent']}\n"
              f"**Сообщений отредактировано:** {stats['messages_edited']}\n"
              f"**Сообщений удалено:** {stats['messages_deleted']}",
        inline=False
    )
    
    if stats['join_date']:
        join_delta = datetime.now() - stats['join_date']
        join_days = join_delta.days
        embed.add_field(
            name="📅 На сервере",
            value=f"**Дата присоединения:** {stats['join_date'].strftime('%d.%m.%Y %H:%M')}\n"
                  f"**Дней на сервере:** {join_days}",
            inline=True
        )
    
    if stats['last_activity']:
        last_activity_delta = datetime.now() - stats['last_activity']
        if last_activity_delta.days > 0:
            last_active = f"{last_activity_delta.days} д. назад"
        elif last_activity_delta.seconds > 3600:
            last_active = f"{last_activity_delta.seconds // 3600} ч. назад"
        elif last_activity_delta.seconds > 60:
            last_active = f"{last_activity_delta.seconds // 60} мин. назад"
        else:
            last_active = "только что"
        
        embed.add_field(
            name="🕐 Последняя активность",
            value=f"**Время:** {stats['last_activity'].strftime('%d.%m.%Y %H:%M')}\n"
                  f"**Относительно:** {last_active}",
            inline=True
        )
    
    if member.id in active_warnings and active_warnings[member.id]:
        warnings_count = len(active_warnings[member.id])
        max_level = max([w['level'] for w in active_warnings[member.id]])
        embed.add_field(
            name="⚠️ Предупреждения",
            value=f"**Активные:** {warnings_count}\n"
                  f"**Макс. уровень:** {max_level}",
            inline=True
        )
    else:
        embed.add_field(
            name="✅ Предупреждения",
            value="Активных предупреждений нет",
            inline=True
        )
    
    embed.set_footer(text=f"ID: {member.id}")
    await ctx.send(embed=embed)

@bot.command(name='say')
async def say_message(ctx, channel: discord.TextChannel = None, *, message: str):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут отправлять сообщения от имени бота.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if channel is None:
        channel = ctx.channel
    
    try:
        await channel.send(message)
        await ctx.message.add_reaction('✅')
        logger.info(f"Модератор {ctx.author} отправил сообщение от имени бота: {message}")
        
        if should_log_user(ctx.author):
            add_user_action(
                ctx.author.id,
                'bot_say',
                f"Отправил сообщение от имени бота: {message[:50]}...",
                target=None,
                channel=channel.name
            )
        
    except Exception as e:
        await ctx.send(f"❌ Ошибка отправки сообщения: {e}")

@bot.command(name='embed')
async def send_embed(ctx, channel: discord.TextChannel = None, *, content: str):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут отправлять embed сообщения от имени бота.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if channel is None:
        channel = ctx.channel
    
    try:
        parts = content.split('|', 1)
        title = parts[0].strip()
        description = parts[1].strip() if len(parts) > 1 else ""
        
        embed = discord.Embed(
            title=title,
            description=description,
            color=0x7289da,
            timestamp=datetime.now()
        )
        
        await channel.send(embed=embed)
        await ctx.message.add_reaction('✅')
        logger.info(f"Модератор {ctx.author} отправил embed от имени бота")
        
        if should_log_user(ctx.author):
            add_user_action(
                ctx.author.id,
                'bot_embed',
                f"Отправил embed сообщение: {title}",
                target=None,
                channel=channel.name
            )
        
    except Exception as e:
        await ctx.send(f"❌ Ошибка создания embed: {e}")

@bot.command(name='announce')
async def make_announcement(ctx, channel: discord.TextChannel = None, *, message: str):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут делать объявления.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if channel is None:
        channel = ctx.channel
    
    try:
        announcement = f"@everyone\n\n{message}"
        await channel.send(announcement)
        await ctx.message.add_reaction('✅')
        logger.info(f"Модератор {ctx.author} сделал объявление от имени бота")
        
        if should_log_user(ctx.author):
            add_user_action(
                ctx.author.id,
                'bot_announce',
                f"Сделал объявление: {message[:50]}...",
                target=None,
                channel=channel.name
            )
        
    except Exception as e:
        await ctx.send(f"❌ Ошибка отправки объявления: {e}")

@bot.command(name='dm')
async def send_dm(ctx, member: discord.Member, *, message: str):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут отправлять ЛС от имени бота.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    try:
        embed = discord.Embed(
            title="📢 Сообщение от модерации",
            description=message,
            color=0xff9900,
            timestamp=datetime.now()
        )
        embed.set_footer(text=f"Отправлено модератором: {ctx.author}")
        
        await member.send(embed=embed)
        await ctx.send(f"✅ Сообщение отправлено пользователю {member.mention}")
        logger.info(f"Модератор {ctx.author} отправил ЛС пользователю {member}")
        
        if should_log_user(ctx.author):
            add_user_action(
                ctx.author.id,
                'bot_dm',
                f"Отправил ЛС пользователю {member.name}: {message[:50]}...",
                target=member.id,
                channel=None
            )
        
    except Exception as e:
        await ctx.send(f"❌ Не удалось отправить сообщение: {e}")

@bot.command(name='cleanup')
async def cleanup_messages(ctx, limit: int = 10):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут удалять сообщения бота.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if limit > 50:
        await ctx.send("❌ Максимальное количество сообщений для удаления - 50")
        return
    
    try:
        deleted = 0
        async for message in ctx.channel.history(limit=limit):
            if message.author == bot.user:
                await message.delete()
                deleted += 1
                await asyncio.sleep(0.5)
        
        await ctx.send(f"✅ Удалено {deleted} сообщений бота", delete_after=5)
        logger.info(f"Модератор {ctx.author} удалил {deleted} сообщений бота")
        
        if should_log_user(ctx.author):
            add_user_action(
                ctx.author.id,
                'bot_cleanup',
                f"Удалил {deleted} сообщений бота",
                target=None,
                channel=ctx.channel.name
            )
        
    except Exception as e:
        await ctx.send(f"❌ Ошибка удаления сообщений: {e}")

@bot.command(name='random', aliases=['rand', 'рандом', 'р'])
async def random_choice(ctx, *, items: str = None):
    if not items:
        embed = discord.Embed(
            title="🎲 Рандомайзер",
            description="**Использование:**\n`!random слово1 слово2 слово3`\n`!random яблоко апельсин банан`\n\n**Максимум 15 позиций**",
            color=0x7289da
        )
        embed.add_field(
            name="Примеры",
            value="• `!random пицца суши бургер`\n• `!random красный синий зеленый`\n• `!random кошки собаки хомяки`",
            inline=False
        )
        embed.set_footer(text="Разделяйте слова пробелами")
        await ctx.send(embed=embed)
        return
    
    item_list = items.split()
    
    if len(item_list) > 15:
        item_list = item_list[:15]
        await ctx.send(f"⚠️ Слишком много элементов! Будут использованы первые 15: `{' '.join(item_list)}`", delete_after=5)
    
    if len(item_list) < 2:
        await ctx.send("❌ Нужно указать как минимум 2 варианта для выбора!")
        return
    
    chosen_item = random.choice(item_list)
    
    embed = discord.Embed(
        title="🎲 Результат рандомайзера",
        color=0x00ff00,
        timestamp=datetime.now()
    )
    
    embed.add_field(
        name="📋 Варианты",
        value="\n".join([f"• {item}" for item in item_list]),
        inline=True
    )
    
    embed.add_field(
        name="🎯 Выбранный вариант",
        value=f"**{chosen_item}**",
        inline=True
    )
    
    embed.add_field(
        name="📊 Статистика",
        value=f"Всего вариантов: {len(item_list)}\nШанс каждого: {round(100/len(item_list), 1)}%",
        inline=False
    )
    
    embed.set_footer(text=f"Рандомайзер • Запросил: {ctx.author}")
    
    await ctx.send(embed=embed)
    logger.info(f"Пользователь {ctx.author} использовал рандомайзер: выбрано '{chosen_item}' из {len(item_list)} вариантов")

@bot.command(name='random_advanced', aliases=['randa', 'рандома'])
async def random_advanced(ctx, *, items: str = None):
    if not items:
        embed = discord.Embed(
            title="🎲 Продвинутый рандомайзер",
            description="**Разделители:**\n• Пробелы: `слово1 слово2`\n• Запятые: `слово1, слово2`\n• Точки с запятой: `слово1; слово2`",
            color=0x7289da
        )
        embed.add_field(
            name="Примеры",
            value="• `!random_advanced пицца, суши, бургер`\n• `!randa красный; синий; зеленый`\n• `!рандома кошки, собаки, хомяки`",
            inline=False
        )
        embed.set_footer(text="Максимум 15 позиций")
        await ctx.send(embed=embed)
        return
    
    separators = [',', ';', '|', '/']
    item_list = None
    
    for separator in separators:
        if separator in items:
            item_list = [item.strip() for item in items.split(separator) if item.strip()]
            break
    
    if item_list is None:
        item_list = items.split()
    
    if len(item_list) > 15:
        item_list = item_list[:15]
        await ctx.send(f"⚠️ Слишком много элементов! Будут использованы первые 15.", delete_after=5)
    
    if len(item_list) < 2:
        await ctx.send("❌ Нужно указать как минимум 2 варианта для выбора!")
        return
    
    chosen_item = random.choice(item_list)
    
    embed = discord.Embed(
        title="🎲 Результат продвинутого рандомайзера",
        color=0x00ff00,
        timestamp=datetime.now()
    )
    
    embed.add_field(
        name="📋 Варианты",
        value="\n".join([f"• {item}" for item in item_list]),
        inline=True
    )
    
    embed.add_field(
        name="🎯 Выбранный вариант",
        value=f"**{chosen_item}**",
        inline=True
    )
    
    embed.add_field(
        name="📊 Статистика",
        value=f"Всего вариантов: {len(item_list)}\nШанс каждого: {round(100/len(item_list), 1)}%",
        inline=False
    )
    
    embed.set_footer(text=f"Продвинутый рандомайзер • Запросил: {ctx.author}")
    
    await ctx.send(embed=embed)
    logger.info(f"Пользователь {ctx.author} использовал продвинутый рандомайзер: выбрано '{chosen_item}' из {len(item_list)} вариантов")

@bot.command(name='random_help', aliases=['rh', 'рандом_помощь'])
async def random_help(ctx):
    embed = discord.Embed(
        title="🎲 Помощь по рандомайзеру",
        description="Команды для случайного выбора из списка",
        color=0x7289da
    )
    
    embed.add_field(
        name="🎯 Основной рандомайзер",
        value="`!random слово1 слово2 слово3`\n`!rand ...`\n`!р ...`\n**Разделитель:** пробелы\n**Лимит:** 15 позиций",
        inline=False
    )
    
    embed.add_field(
        name="🔧 Продвинутый рандомайзер",
        value="`!random_advanced слово1, слово2, слово3`\n`!randa ...`\n`!рандома ...`\n**Разделители:** запятые, точки с запятой\n**Лимит:** 15 позиций", 
        inline=False
    )
    
    embed.add_field(
        name="📝 Примеры использования",
        value="• `!random пицца суши бургер`\n• `!randa красный, синий, зеленый`\n• `!р кошки собаки хомяки`\n• `!рандома завтрак, обед, ужин`",
        inline=False
    )
    
    embed.add_field(
        name="🎰 Дополнительно",
        value="• Все команды поддерживают кириллицу\n• Максимум 15 элементов в списке\n• Минимум 2 элемента для выбора\n• Автоматическая обрезка длинных списков",
        inline=False
    )
    
    await ctx.send(embed=embed)

# КОМАНДА: Члены сервера (старые участники) с пагинацией и поиском
@bot.command(name='members')
async def show_members(ctx, page: int = 1):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут просматривать список участников.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if not old_members:
        await ctx.send("❌ Нет сохраненных участников")
        return
    
    members_per_page = 10
    members_list = list(old_members.items())
    total_pages = (len(members_list) + members_per_page - 1) // members_per_page
    
    if page < 1 or page > total_pages:
        await ctx.send(f"❌ Страница должна быть от 1 до {total_pages}")
        return
    
    start_idx = (page - 1) * members_per_page
    end_idx = start_idx + members_per_page
    page_members = members_list[start_idx:end_idx]
    
    embed = discord.Embed(
        title=f"📜 Список участников сервера (Страница {page}/{total_pages})",
        description=f"Всего сохранено: {len(members_list)} участников",
        color=0x00ff00,
        timestamp=datetime.now()
    )
    
    for member_id, member_data in page_members:
        member_name = member_data.get('display_name') or member_data.get('name', 'Неизвестно')
        joined_date = member_data.get('joined_at', 'Неизвестно')
        member_mention = f"<@{member_id}>"
        
        if joined_date != 'Неизвестно':
            try:
                joined_dt = datetime.fromisoformat(joined_date)
                joined_date = joined_dt.strftime('%d.%m.%Y')
            except:
                pass
        
        embed.add_field(
            name=f"👤 {member_name}",
            value=f"**ID:** {member_id}\n**На сервере с:** {joined_date}\n**Упоминание:** {member_mention}",
            inline=False
        )
    
    view = MembersPaginationView(members_list, page, total_pages, members_per_page)
    await ctx.send(embed=embed, view=view)

@bot.command(name='members_search')
async def search_member(ctx, *, search_query: str = None):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут искать участников.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if not search_query:
        await ctx.send("❌ Укажите ник для поиска. Пример: `!members_search Алексей`")
        return
    
    found_members = []
    search_lower = search_query.lower()
    
    for member_id, member_data in old_members.items():
        name = member_data.get('name', '').lower()
        display_name = member_data.get('display_name', '').lower()
        
        if search_lower in name or search_lower in display_name:
            found_members.append((member_id, member_data))
    
    if not found_members:
        await ctx.send(f"❌ Участники с ником '{search_query}' не найдены")
        return
    
    embed = discord.Embed(
        title=f"🔍 Результаты поиска: '{search_query}'",
        description=f"Найдено: {len(found_members)} участников",
        color=0x00ff00,
        timestamp=datetime.now()
    )
    
    for member_id, member_data in found_members[:20]:
        member_name = member_data.get('display_name') or member_data.get('name', 'Неизвестно')
        joined_date = member_data.get('joined_at', 'Неизвестно')
        member_mention = f"<@{member_id}>"
        
        if joined_date != 'Неизвестно':
            try:
                joined_dt = datetime.fromisoformat(joined_date)
                joined_date = joined_dt.strftime('%d.%m.%Y')
            except:
                pass
        
        embed.add_field(
            name=f"👤 {member_name}",
            value=f"**ID:** {member_id}\n**На сервере с:** {joined_date}\n**Упоминание:** {member_mention}",
            inline=False
        )
    
    if len(found_members) > 20:
        embed.set_footer(text=f"Показано 20 из {len(found_members)} участников")
    
    view = discord.ui.View()
    close_button = discord.ui.Button(label="🚪 Закрыть", style=discord.ButtonStyle.danger)
    async def close_callback(interaction_close):
        await interaction_close.message.delete()
    close_button.callback = close_callback
    view.add_item(close_button)
    
    await ctx.send(embed=embed, view=view)

@bot.command(name='member_info')
async def member_info(ctx, member: discord.Member = None):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут просматривать информацию об участниках.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if member is None:
        member = ctx.author
    
    saved_data = old_members.get(str(member.id))
    
    embed = discord.Embed(
        title=f"📋 Информация об участнике {member}",
        color=0x7289da,
        timestamp=datetime.now()
    )
    
    if member.avatar:
        embed.set_thumbnail(url=member.avatar.url)
    
    embed.add_field(
        name="📝 Основная информация",
        value=f"**Имя:** {member.name}\n**Ник на сервере:** {member.display_name}\n**ID:** {member.id}\n**Упоминание:** {member.mention}",
        inline=False
    )
    
    embed.add_field(
        name="📅 Даты",
        value=f"**Аккаунт создан:** {member.created_at.strftime('%d.%m.%Y %H:%M')}\n**Присоединился:** {member.joined_at.strftime('%d.%m.%Y %H:%M') if member.joined_at else 'Неизвестно'}",
        inline=False
    )
    
    if saved_data and saved_data.get('joined_at'):
        embed.add_field(
            name="📜 Сохраненные данные",
            value=f"**Сохранен с:** {saved_data.get('joined_at', 'Неизвестно')[:10] if saved_data.get('joined_at') else 'Неизвестно'}",
            inline=False
        )
    
    roles = [role.mention for role in member.roles[1:]]
    if roles:
        embed.add_field(
            name="🎪 Роли",
            value=", ".join(roles) if len(roles) <= 5 else ", ".join(roles[:5]) + f" и еще {len(roles)-5}...",
            inline=False
        )
    
    embed.set_footer(text=f"ID: {member.id}")
    await ctx.send(embed=embed)

@bot.command(name='members_count')
async def members_count(ctx):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут просматривать статистику.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    current_members = len([m for m in ctx.guild.members if not m.bot])
    saved_members = len(old_members)
    
    embed = discord.Embed(
        title="📊 Статистика участников",
        color=0x00ff00,
        timestamp=datetime.now()
    )
    
    embed.add_field(name="👥 Текущих участников", value=f"{current_members}", inline=True)
    embed.add_field(name="💾 Сохранено в базе", value=f"{saved_members}", inline=True)
    embed.add_field(name="📈 Разница", value=f"{saved_members - current_members}", inline=True)
    
    embed.set_footer(text="Сохранены все участники, которые когда-либо заходили на сервер")
    await ctx.send(embed=embed)

# КОМАНДА: Заглушить в голосовом канале
@bot.command(name='mute')
async def voice_mute(ctx, member: discord.Member, duration: str = None):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут заглушать пользователей.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if not member.voice or not member.voice.channel:
        await ctx.send(f"❌ {member.mention} не находится в голосовом канале")
        return
    
    try:
        await member.edit(mute=True)
        
        embed = discord.Embed(
            title="🔇 Пользователь заглушен",
            color=0xff9900,
            timestamp=datetime.now()
        )
        embed.add_field(name="Пользователь", value=member.mention, inline=True)
        embed.add_field(name="Канал", value=member.voice.channel.name, inline=True)
        embed.add_field(name="Модератор", value=ctx.author.mention, inline=True)
        
        if duration:
            embed.add_field(name="Длительность", value=duration, inline=True)
        
        await ctx.send(embed=embed)
        logger.info(f"Пользователь {member} заглушен в голосовом канале модератором {ctx.author}")
        
        if should_log_user(ctx.author):
            add_user_action(
                ctx.author.id,
                'voice_mute_issued',
                f"Заглушил пользователя {member.name} в голосовом канале",
                target=member.id,
                channel=member.voice.channel.name
            )
        
        log_message = (
            f"🔇 **Заглушен пользователь**\n"
            f"**Пользователь:** {member.name}#{member.discriminator} (ID: {member.id})\n"
            f"**Канал:** {member.voice.channel.name}\n"
            f"**Кто заглушил:** {ctx.author.name}#{ctx.author.discriminator} (ID: {ctx.author.id})\n"
            f"**Длительность:** {duration if duration else 'Навсегда'}\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        await send_log(ctx.guild, log_message)
        
        if duration:
            time_pattern = re.compile(r'(\d+)([smhd])')
            match = time_pattern.match(duration.lower())
            if match:
                time_value = int(match.group(1))
                time_unit = match.group(2)
                time_units = {'s': 1, 'm': 60, 'h': 3600, 'd': 86400}
                if time_unit in time_units:
                    total_seconds = time_value * time_units[time_unit]
                    
                    async def auto_unmute():
                        await asyncio.sleep(total_seconds)
                        try:
                            await member.edit(mute=False)
                            await ctx.send(f"🔊 {member.mention} автоматически разглушен по истечении времени")
                        except:
                            pass
                    
                    bot.loop.create_task(auto_unmute())
        
    except discord.Forbidden:
        await ctx.send("❌ У бота нет прав для управления голосовыми настройками пользователя")
    except Exception as e:
        await ctx.send(f"❌ Ошибка: {e}")

@bot.command(name='unmute')
async def voice_unmute(ctx, member: discord.Member):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут разглушать пользователей.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    try:
        await member.edit(mute=False)
        
        embed = discord.Embed(
            title="🔊 Пользователь разглушен",
            color=0x00ff00,
            timestamp=datetime.now()
        )
        embed.add_field(name="Пользователь", value=member.mention, inline=True)
        embed.add_field(name="Модератор", value=ctx.author.mention, inline=True)
        
        await ctx.send(embed=embed)
        logger.info(f"Пользователь {member} разглушен в голосовом канале модератором {ctx.author}")
        
        if should_log_user(ctx.author):
            add_user_action(
                ctx.author.id,
                'voice_unmute_issued',
                f"Разглушил пользователя {member.name} в голосовом канале",
                target=member.id,
                channel=None
            )
        
        log_message = (
            f"🔊 **Разглушен пользователь**\n"
            f"**Пользователь:** {member.name}#{member.discriminator} (ID: {member.id})\n"
            f"**Кто разглушил:** {ctx.author.name}#{ctx.author.discriminator} (ID: {ctx.author.id})\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        await send_log(ctx.guild, log_message)
        
    except discord.Forbidden:
        await ctx.send("❌ У бота нет прав для управления голосовыми настройками пользователя")
    except Exception as e:
        await ctx.send(f"❌ Ошибка: {e}")

@bot.command(name='deafen')
async def voice_deafen(ctx, member: discord.Member, duration: str = None):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут отключать наушники пользователям.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if not member.voice or not member.voice.channel:
        await ctx.send(f"❌ {member.mention} не находится в голосовом канале")
        return
    
    try:
        await member.edit(deafen=True)
        
        embed = discord.Embed(
            title="🎧 Пользователю отключены наушники",
            color=0xff9900,
            timestamp=datetime.now()
        )
        embed.add_field(name="Пользователь", value=member.mention, inline=True)
        embed.add_field(name="Канал", value=member.voice.channel.name, inline=True)
        embed.add_field(name="Модератор", value=ctx.author.mention, inline=True)
        
        if duration:
            embed.add_field(name="Длительность", value=duration, inline=True)
        
        await ctx.send(embed=embed)
        logger.info(f"Пользователю {member} отключены наушники в голосовом канале модератором {ctx.author}")
        
        if should_log_user(ctx.author):
            add_user_action(
                ctx.author.id,
                'voice_deafen_issued',
                f"Отключил наушники пользователю {member.name} в голосовом канале",
                target=member.id,
                channel=member.voice.channel.name
            )
        
        log_message = (
            f"🎧 **Отключены наушники**\n"
            f"**Пользователь:** {member.name}#{member.discriminator} (ID: {member.id})\n"
            f"**Канал:** {member.voice.channel.name}\n"
            f"**Кто отключил:** {ctx.author.name}#{ctx.author.discriminator} (ID: {ctx.author.id})\n"
            f"**Длительность:** {duration if duration else 'Навсегда'}\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        await send_log(ctx.guild, log_message)
        
        if duration:
            time_pattern = re.compile(r'(\d+)([smhd])')
            match = time_pattern.match(duration.lower())
            if match:
                time_value = int(match.group(1))
                time_unit = match.group(2)
                time_units = {'s': 1, 'm': 60, 'h': 3600, 'd': 86400}
                if time_unit in time_units:
                    total_seconds = time_value * time_units[time_unit]
                    
                    async def auto_undeafen():
                        await asyncio.sleep(total_seconds)
                        try:
                            await member.edit(deafen=False)
                            await ctx.send(f"🔊 {member.mention} автоматически включены наушники по истечении времени")
                        except:
                            pass
                    
                    bot.loop.create_task(auto_undeafen())
        
    except discord.Forbidden:
        await ctx.send("❌ У бота нет прав для управления голосовыми настройками пользователя")
    except Exception as e:
        await ctx.send(f"❌ Ошибка: {e}")

@bot.command(name='undeafen')
async def voice_undeafen(ctx, member: discord.Member):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут включать наушники пользователям.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    try:
        await member.edit(deafen=False)
        
        embed = discord.Embed(
            title="🔊 Пользователю включены наушники",
            color=0x00ff00,
            timestamp=datetime.now()
        )
        embed.add_field(name="Пользователь", value=member.mention, inline=True)
        embed.add_field(name="Модератор", value=ctx.author.mention, inline=True)
        
        await ctx.send(embed=embed)
        logger.info(f"Пользователю {member} включены наушники в голосовом канале модератором {ctx.author}")
        
        if should_log_user(ctx.author):
            add_user_action(
                ctx.author.id,
                'voice_undeafen_issued',
                f"Включил наушники пользователю {member.name} в голосовом канале",
                target=member.id,
                channel=None
            )
        
        log_message = (
            f"🔊 **Включены наушники**\n"
            f"**Пользователь:** {member.name}#{member.discriminator} (ID: {member.id})\n"
            f"**Кто включил:** {ctx.author.name}#{ctx.author.discriminator} (ID: {ctx.author.id})\n"
            f"**Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        )
        await send_log(ctx.guild, log_message)
        
    except discord.Forbidden:
        await ctx.send("❌ У бота нет прав для управления голосовыми настройками пользователя")
    except Exception as e:
        await ctx.send(f"❌ Ошибка: {e}")

@bot.command(name='modhelp')
async def mod_help(ctx):
    if not is_moderator(ctx):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для использования этой команды! Только модераторы могут просматривать справку.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    embed = discord.Embed(
        title="🛡️ Команды модерации",
        description="Команды для работы от имени бота. Доступны только для роли модератора.",
        color=0x7289da
    )
    
    commands_list = [
        ("!сбор", "Создать сбор на фарм с выбором времени и типа (требуется роль создателя)"),
        ("!лист", "Создать простой лист записи на фарм (требуется роль создателя)"),
        ("!умер @пользователь время", "Выдать роль 'Умер' на время"),
        ("!ожил @пользователь", "Снять роль 'Умер' досрочно"),
        ("!статус_смерти [@пользователь]", "Показать статус роли 'Умер'"),
        ("!брак", "Система брака - предложить/принять/развод/статус"),
        ("!брак список", "Список всех браков"),
        ("!say [канал] <текст>", "Отправить сообщение от имени бота"),
        ("!embed [канал] <заголовок|описание>", "Отправить embed сообщение"),
        ("!announce [канал] <текст>", "Сделать объявление с @everyone"),
        ("!dm @пользователь <текст>", "Отправить ЛС от имени бота"),
        ("!cleanup [количество]", "Удалить сообщения бота"),
        ("!setup_stats", "Создать каналы статистики"),
        ("!update_stats", "Обновить статистику"),
        ("!userstats [@пользователь]", "Показать статистику пользователя"),
        ("!remove_from_farm @участник", "Удалить участника из списка записи"),
        ("!clearfarm", "Очистить список записи"),
        ("!warn @пользователь время причина", "Выдать предупреждение"),
        ("!warnings [@пользователь]", "Показать предупреждения"),
        ("!clear_warn @пользователь [уровень]", "Снять предупреждения"),
        ("!sleep gandon", "Выключить бота (только модераторы и voinandr)"),
        ("!random слова", "Рандомный выбор из списка слов"),
        ("!random_advanced слова", "Продвинутый рандомайзер с разными разделителями"),
        ("!random_help", "Помощь по командам рандомайзера"),
        ("!фута_белка", "Отправить фотку белки"),
        ("!лог [@пользователь]", "Показать информацию о пользователе"),
        ("!repeat количество интервал айди_канала сообщение", "Повторяющиеся сообщения"),
        ("!repeat_list", "Список активных повторяющихся сообщений"),
        ("!repeat_stop [id_задачи]", "Остановить повторяющееся сообщение"),
        ("!clear [кол-во]", "Очистить чат (удалить сообщения)"),
        ("!дела [@пользователь]", "Показать историю действий пользователя"),
        ("!members", "Показать список старых участников"),
        ("!members_search [ник]", "Поиск участника по нику"),
        ("!member_info [@пользователь]", "Информация об участнике"),
        ("!members_count", "Количество сохраненных участников"),
        ("!mute @пользователь [время]", "Заглушить в голосовом канале"),
        ("!unmute @пользователь", "Разглушить в голосовом канале"),
        ("!deafen @пользователь [время]", "Отключить наушники"),
        ("!undeafen @пользователь", "Включить наушники"),
        ("!modhelp", "Показать эту справку")
    ]
    
    for cmd, desc in commands_list:
        embed.add_field(name=cmd, value=desc, inline=False)
    
    embed.set_footer(text="[] - опционально, <> - обязательно • Требуются права модератора")
    await ctx.send(embed=embed)

@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="У вас нет прав для выполнения этой команды.",
            color=0xff0000
        )
        embed.set_image(url=ERROR_IMAGE_URL)
        await ctx.send(embed=embed)
    elif isinstance(error, commands.MemberNotFound):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="Пользователь не найден.",
            color=0xff0000
        )
        embed.set_image(url=ERROR_IMAGE_URL)
        await ctx.send(embed=embed)
    elif isinstance(error, commands.ChannelNotFound):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="Канал не найден.",
            color=0xff0000
        )
        embed.set_image(url=ERROR_IMAGE_URL)
        await ctx.send(embed=embed)
    elif isinstance(error, commands.BadArgument):
        embed = discord.Embed(
            title="❌ Ошибка",
            description="Неверный аргумент команды.",
            color=0xff0000
        )
        embed.set_image(url=ERROR_IMAGE_URL)
        await ctx.send(embed=embed)
    elif isinstance(error, commands.CommandNotFound):
        pass
    else:
        embed = discord.Embed(
            title="❌ Ошибка",
            description=f"Произошла ошибка: {error}",
            color=0xff0000
        )
        embed.set_image(url=ERROR_IMAGE_URL)
        await ctx.send(embed=embed)
    logger.error(f"Ошибка команды: {error}")

# Запуск бота
if __name__ == "__main__":
    try:
        logger.info("🚀 Запуск бота...")
        logger.info(f"📋 Настройки загружены из .env файла")
        bot.run(BOT_TOKEN)
    except Exception as e:
        logger.error(f"❌ Ошибка запуска бота: {e}")    