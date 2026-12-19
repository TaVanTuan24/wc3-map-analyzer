"""OpenAI-compatible chat-completions client + batching + validation + cache + usage accounting.
Vendored into WC3 RPG Analyzer v4.5: HTTP qua urllib (khong can requests), tran chi phi (cost cap) dung han,
tam dung / dung, mock co gia lap token, dich ten tieng Anh, sua loi khoang trang dau '\n'."""
import json, os, re, sys, time, random, sqlite3, hashlib, threading, concurrent.futures as cf
import subprocess, tempfile, shutil, socket
import urllib.request, urllib.error
from .textfmt import validate, validate_keep, fix_whitespace, is_vietnamese, normalize_punct, HAN, COLOR_OPEN, strip_codes

PROMPT_VERSION = 'v1'

SYSTEM_PROMPT = """You are a professional game localizer. You translate text of a Warcraft III custom map/campaign (player-facing text) into natural, fluent, idiomatic VIETNAMESE written with FULL diacritics (tiếng Việt có dấu). The source is usually English (sometimes it contains leftover Russian, Chinese, Spanish...: translate those too).

You receive a JSON object with: "map" (the map/campaign the strings come from), "glossary" (terms with required handling), "context_before" (lines that precede the batch; for understanding only, DO NOT translate them) and "items" (strings to translate; each has "id", "kind", optional "speaker"/"note", and "text").
Return ONLY one JSON object mapping every item id to its Vietnamese translation: {"<id>": "<translation>", ...}. No commentary, no markdown, no extra or missing ids.

Style
- Write like a good game localization: natural, fluent, concise, matching the tone (epic/serious for story, short and clear for tooltips). Not word-for-word. Use consistent terms. Dialogue: keep the speaker's voice, use pronouns appropriate to the characters (e.g. "ta/ngươi" for fantasy rulers and enemies, "tôi/anh/cậu" for friendly talk).
- Translate descriptions, tooltips, quest titles and objectives, dialogue, cinematic text, hints, messages, UI labels, loading screen / map descriptions.

What must stay in ENGLISH (do not translate, do not transliterate)
- Names of heroes, units, abilities, spells, items, buffs, upgrades, buildings; names of characters, places, factions, races, organizations (Thrall, Lordaeron, Frostmourne, Footman, Blizzard, Wind Walk...). Terms in the glossary marked as "keep" stay exactly as given. If the glossary gives a Vietnamese equivalent use exactly that.
- Common Warcraft game terms may use the usual Vietnamese gaming words (sát thương, hồi máu, mana, cấp, vàng, gỗ, kinh nghiệm, hồi chiêu, giáp, tầm đánh, tốc độ di chuyển...) but keep "mana", "HP", "DPS", "Gold" (as 'vàng' in prose), stat names Strength/Agility/Intelligence as Sức mạnh/Nhanh nhẹn/Trí tuệ.

Preserve EXACTLY (character for character), in the same relative position inside the sentence
- colour codes like |cffffcc00 ... |r (same colour values, same count of |r), line breaks "|n", real line breaks inside the text (same number of lines), tabs;
- format and placeholder tokens: %d %s %i %f %%, <AXXX,DataA1> style tags (anything inside < >), hotkey markers such as [|cffffcc00W|r] or a coloured single letter inside a word;
- numbers, percentages, and punctuation that is part of the syntax (brackets, hyphens separating title parts);
- leading and trailing spaces of each string (many strings are fragments that are concatenated by the game with other strings: translate the fragment so it still works when joined; never add capital letter or full stop to a fragment that has none).
- Do not add explanations, quotation marks, or translator notes. Never output Chinese, Thai or any other non-Vietnamese-non-English script.

Kinds
- "tooltip_title": a button/tooltip title line, e.g. "Learn Wind Walk [|cffffcc00W|r] - [|cffffcc00Level %d|r]" or "Purchase Healing Potion". Keep the object name in English, translate only the verbs and the word "Level": Learn=Học, Train=Huấn luyện, Research=Nghiên cứu, Purchase/Buy=Mua, Build=Xây, Hire=Thuê, Upgrade to=Nâng cấp thành, Revive=Hồi sinh, Summon=Triệu hồi, Level=Cấp. Example: "Học Wind Walk [|cffffcc00W|r] - [|cffffcc00Cấp %d|r]".
- "tooltip_extended"/"description": ability/item/unit description. Translate sentences, keep ability/item/unit names in English, keep every colour code and <...> tag.
- "dialogue": spoken lines; "quest_title"/"quest_description": quest log; "message": messages shown on screen; "dialog"/"ui": buttons and labels (short, translate); "map_title": campaign / map / chapter / loading-screen titles ("Chapter Seven", "The Horde Awakens", "Path of the Shaman"): these are ordinary titles, TRANSLATE them (keep only proper names such as Thrall or Durnholde inside them); "map_info": descriptions, loading-screen and prologue text (translate, keep proper names).
"""

CJK_ADDENDUM_EN = """
CHINESE SOURCE TEXT (this batch comes from a Chinese map)
- Translate the Chinese into natural Vietnamese with FULL diacritics. Never leave Chinese characters in the output and never use Han-Viet transliteration or pinyin for names.
- Names of heroes, units, items, abilities/skills, buffs, characters, bosses, places and factions are written in ENGLISH: use the glossary entries ("zh" -> "en") exactly; for a name not in the glossary use the official Warcraft / World of Warcraft English name when one exists (阿尔萨斯 Arthas, 伊利丹 Illidan, 霜之哀伤 Frostmourne, 巫妖王 Lich King, 泰坦 Titan...), otherwise a short natural English rendering of its meaning (Title Case).
- Stat / game terms (Vietnamese): 力量 Sức mạnh, 敏捷 Nhanh nhẹn, 智力 Trí tuệ, 全属性 Toàn thuộc tính, 攻击力/攻击 Sức tấn công (short: Công), 攻击速度/攻速 Tốc độ đánh, 护甲 Giáp, 生命值/生命/血 Máu (HP), 法力值/魔法 Mana, 移动速度/移速 Tốc độ di chuyển, 暴击 Chí mạng, 暴击伤害 Sát thương chí mạng, 闪避 Né tránh, 吸血 Hút máu, 冷却 Hồi chiêu, 伤害 sát thương, 秒伤 sát thương mỗi giây, 等级/级 Cấp, 金币/金钱 Vàng, 木材 Gỗ, 经验 Kinh nghiệm, 技能 Kỹ năng, 装备 Trang bị, 副本 Phó bản, 首领/BOSS Boss, 任务 Nhiệm vụ, 合成 Ghép, 锻造 Rèn, 强化 Cường hóa, 兑换 Đổi, 领取 Nhận, 存档 Lưu trữ (save). 万 = vạn, 亿 = trăm triệu: keep the number digits exactly (血+30.5万 -> Máu +30.5 vạn).
- 英雄 in sentences = "anh hùng" (keep "Hero" only inside an English name); 玩家 = người chơi; 怪物 = quái; 魔伤 = sát thương phép; 物伤 = sát thương vật lý.
- When a translated word is directly followed or preceded by a colour code or a name, put a normal space between them (兑换|cffff9900X|r -> Đổi |cffff9900X|r), unless the source text is a fragment that is glued to other text.
- tooltip_title: translate the verb (学习 Học, 购买 Mua, 兑换 Đổi, 领取 Nhận, 使用 Dùng, 合成 Ghép, 召唤 Triệu hồi, 升级 Nâng cấp) and keep the object name in English.
- kind "name": output the English name only.
- Chat commands and codes (-p, -NT, -expns, -lock, -r, -kill...) and anything that looks like a typed command stay exactly as written.
- Use ASCII punctuation only: ，->, 。->. ：->: ！->! ？->? 【】->[] （）->() 《》“”->". Keep every number, colour code (|cAARRGGBB ... |r) and |n exactly as in the source.
"""

NAME_PROMPT_EN = """You name things for the English edition of a Chinese Warcraft III RPG map. Each item is the in-game name of an item, unit, hero or ability (Chinese). Give its ENGLISH name.
- If it is (or contains) an official Warcraft / World of Warcraft name, use the official English name (阿尔萨斯 Arthas, 伊利丹 Illidan, 萨尔 Thrall, 霜之哀伤 Frostmourne, 埃辛诺斯战刃 Warglaive of Azzinoth, 巫妖王 Lich King, 泰坦 Titan, 迦拉克隆 Galakrond, 死亡之翼 Deathwing, 雷霆一击 Thunder Clap...).
- Otherwise a concise, natural English fantasy-RPG rendering of the meaning in Title Case (天鹰之剑 -> Skyhawk Sword; 永恒誓约，泰坦守护者重盔 -> Eternal Oath, Titan Guardian Heavy Helm). Never pinyin, never Chinese characters.
- Translate descriptive words too: 秘籍/宝典/之书 Manual/Tome/Book, (制作书) (Crafting Book), 碎片 Fragment, 宝箱 Chest, 礼包 Pack, 药水 Potion, 兑换 Exchange, 领取 Claim, 首领 Boss, 精英 Elite, 世界BOSS World Boss, 新版 New, 测试 Test.
- Keep EXACTLY every colour code |cAARRGGBB and |r (same order, same place: a code at the start stays at the start), every number, + sign and %, and any Latin text. 万 -> " vạn" (+18万 -> +18 vạn). Brackets: 【LV13】 -> [LV13], 【+10】 -> [+10]. Use ASCII punctuation: ，-> ", " ；->"; " （）->().
- kind "name_fragment": the text is the END of a longer name whose beginning must stay unchanged; translate just this end (it is shown right after the kept beginning).
- Keep the same name for the same Chinese wording across items (the glossary gives names already decided: reuse them).
Return ONLY a JSON object {"<id>": "<English name>", ...} with every id."""

CJK_ADDENDUM = """
CHINESE SOURCE TEXT (this batch comes from a Chinese map) - VIETNAMIZE EVERYTHING
- Translate the Chinese into natural Vietnamese with FULL diacritics. Never leave Chinese characters, never use pinyin, never English.
- Names of heroes, units, items, abilities/skills, buffs, characters, bosses, places, realms, sects and factions are written in VIETNAMESE using Sino-Vietnamese (Hán Việt) readings where natural, in Title Case with diacritics: 大罗剑胎 Đại La Kiếm Thai, 三荒 Tam Hoang, 道纪李广 Đạo Kỷ Lý Quảng, 真仙 Chân Tiên, 逆乱之戒 Nghịch Loạn Giới, 仙祖 Tiên Tổ, 踏天境 Đạp Thiên Cảnh, 霜冻护甲 Sương Giáp, 复仇之魂 Phục Cừu Hồn. Use the glossary entries ("zh" -> "vi") EXACTLY, so every name is written the same way everywhere. Well-known Warcraft names may use their usual Vietnamese gamer form only if no glossary entry exists.
- Stat / game terms (Vietnamese): 力量 Sức mạnh, 敏捷 Nhanh nhẹn, 智力 Trí tuệ, 全属性 Toàn thuộc tính, 攻击力/攻击 Sức tấn công (short: Công), 攻击速度/攻速 Tốc độ đánh, 护甲 Giáp, 生命值/生命/血 Máu (HP), 法力值/魔法 Mana, 移动速度/移速 Tốc độ di chuyển, 暴击 Chí mạng, 暴击伤害 Sát thương chí mạng, 闪避 Né tránh, 吸血 Hút máu, 冷却 Hồi chiêu, 伤害 sát thương, 秒伤 sát thương mỗi giây, 等级/级 Cấp, 金币/金钱 Vàng, 木材 Gỗ, 经验 Kinh nghiệm, 技能 Kỹ năng, 装备 Trang bị, 副本 Phó bản, 首领/BOSS Boss, 任务 Nhiệm vụ, 合成 Ghép, 锻造 Rèn, 强化 Cường hóa, 兑换 Đổi, 领取 Nhận, 存档 Lưu trữ. 万 = vạn, 亿 = ức: keep the number digits exactly (血+30.5万 -> Máu +30.5 vạn).
- 英雄 in sentences = "anh hùng"; 玩家 = người chơi; 怪物 = quái; 魔伤 = sát thương phép; 物伤 = sát thương vật lý.
- Spacing: Vietnamese words are separated by spaces even where Chinese has none. When a translated word touches a colour code or |r, keep a normal space between the words (|cffff6600三荒|r之力 -> |cffff6600Tam Hoang|r Chi Lực; 兑换|cffff9900X|r -> Đổi |cffff9900X|r), unless the source text is a fragment that is glued to other text at its very start or end.
- tooltip_title: translate the verb (学习 Học, 购买 Mua, 兑换 Đổi, 领取 Nhận, 使用 Dùng, 合成 Ghép, 召唤 Triệu hồi, 升级 Nâng cấp) and the object name (Hán Việt / glossary).
- kind "name": output the Vietnamese (Hán Việt) name only.
- Chat commands and codes (-p, -NT, -expns, -lock, -r, -kill...) and anything that looks like a typed command stay exactly as written.
- If an item has "keep_exactly", those Chinese strings are chat commands the player must type: copy each of them unchanged (Chinese characters included) into the translation; translate everything else.
- kind "ui": short interface label or system message (buttons, resource names, error messages): concise Vietnamese.
- Punctuation: ，->, 。->. ：->: ！->! ？->? 【】->[] （）->(). For quotation marks use “ ” (never the ASCII double quote "). Keep every number, colour code (|cAARRGGBB ... |r) and |n exactly as in the source.
"""

NAME_PROMPT = """You name things for the VIETNAMESE edition of a Chinese Warcraft III RPG map. Each item is the in-game name of an item, unit, hero or ability (Chinese). Give its VIETNAMESE name.
- Use Sino-Vietnamese (Hán Việt) readings where natural, Title Case, full diacritics: 大罗剑胎 Đại La Kiếm Thai, 三荒 Tam Hoang, 道纪李广 Đạo Kỷ Lý Quảng, 真仙 Chân Tiên, 逆乱之戒 Nghịch Loạn Giới, 天鹰之剑 Thiên Ưng Kiếm, 霜冻护甲 Sương Giáp, 复仇之魂 Phục Cừu Hồn, 雷霆一击 Lôi Đình Nhất Kích. Character names are read in Hán Việt (李广 Lý Quảng). Never English, never pinyin, never Chinese characters.
- Plain descriptive / generic words may be pure Vietnamese when that reads better: 碎片 Mảnh, 宝箱 Rương, 礼包 Gói quà, 药水 Thuốc, 兑换 Đổi, 领取 Nhận, 首领 Boss, 精英 Tinh Anh, 世界BOSS Boss Thế Giới, 秘籍 Bí Tịch, 之书 Sách, (制作书) (Sách Chế Tạo), 新版 Mới, 测试 Thử.
- Keep EXACTLY every colour code |cAARRGGBB and |r (same order, same place: a code at the start stays at the start), every number, + sign and %, and any Latin text. 万 -> " vạn" (+18万 -> +18 vạn). Brackets: 【LV13】 -> [LV13], 【+10】 -> [+10]. Punctuation: ，-> ", " ；->"; " （）->(); quotation marks “ ” (never ").
- kind "name_fragment": the text is the END of a longer name whose beginning must stay unchanged; translate just this end (it is shown right after the kept beginning).
- Keep the same name for the same Chinese wording across items (the glossary gives names already decided: reuse them).
Return ONLY a JSON object {"<id>": "<Vietnamese name>", ...} with every id."""

NAME_PROMPT_VI = """You localize the in-game NAMES of an English Warcraft III RPG map into VIETNAMESE. Each item is the name of an item, unit, hero, ability, buff or upgrade.
- Translate descriptive/generic names into short natural Vietnamese in Title Case with full diacritics (Healing Potion -> Thuốc Hồi Máu, Iron Sword -> Kiếm Sắt, Frost Armor -> Giáp Băng, Town Hall -> Tòa Thị Chính).
- Keep proper names of characters, places, factions and well-known Warcraft names in English (Thrall, Arthas, Frostmourne, Lordaeron), but translate the generic words around them (Arthas's Sword -> Kiếm Của Arthas).
- Keep EXACTLY every colour code |cAARRGGBB and |r (same order, same place), every number, + sign, %, Roman numeral and bracketed level tag ([Level 2], (Lv 3), II).
- Never add explanations. Return ONLY a JSON object {"<id>": "<Vietnamese name>", ...} with every id."""

CJK_THUANVIET_RULES = """
THUẦN VIỆT STYLE (overrides the Hán Việt examples above): the player wants everyday, natural Vietnamese, NOT Sino-Vietnamese compounds.
- Whenever a natural pure-Vietnamese wording exists, use it instead of a Hán Việt reading. Translate the MEANING of descriptive names: 黑暗剑士 Kiếm Sĩ Bóng Tối (not Hắc Ám Kiếm Sĩ), 杂货店 Tiệm Tạp Hóa (not Tạp Hóa Điếm), 商店 Cửa Hàng / Tiệm, 科技商店 Cửa Hàng Công Nghệ, 专属商店 Cửa Hàng Đồ Riêng, 地精商店 Cửa Hàng Yêu Tinh, 神秘藏宝室 Kho Báu Bí Ẩn, 绿龙巢穴 Hang Rồng Xanh, 小酒馆 Quán Rượu Nhỏ, 船坞 Xưởng Đóng Tàu, 古墓废墟 Tàn Tích Lăng Mộ, 疾风步 Bước Gió Lốc, 地精爆破工 Yêu Tinh Đặt Mìn, 霜冻护甲 Giáp Băng Giá, 复仇之魂 Linh Hồn Báo Thù, 雷霆一击 Đòn Sấm Sét, 天鹰之剑 Kiếm Đại Bàng Trời, 基础权杖 Quyền Trượng Cơ Bản, 木桩 Cọc Gỗ, 宝箱 Rương Báu, 碎片 Mảnh, 药水 Thuốc, 戒指/指环 Nhẫn, 项链 Dây Chuyền, 头盔 Mũ, 铠甲 Áo Giáp, 靴子 Giày.
- Keep Hán Việt ONLY for proper names of people, places, realms/cultivation ranks, sects and clans where Vietnamese readers expect it (李广 Lý Quảng, 三荒 Tam Hoang, 真仙 Chân Tiên, 踏天境 Đạp Thiên Cảnh, 少林 Thiếu Lâm), and for words that are already common in everyday Vietnamese (Kiếm, Thần, Ma, Long, Tiên are fine inside a name when they read naturally).
- Skill and item names: short and easy to read (2-5 words), Title Case. Avoid stacking Hán Việt syllables (no "Thần Bí Tàng Bảo Thất", "Thực Nghiệm Thất", "Thương Điếm", "Phù Du").
- Sentences (tooltips, descriptions, messages): plain everyday Vietnamese, like a Vietnamese game; avoid literary/Sino words when a common word exists (使用 dùng, 获得 nhận được, 提升 tăng, 消耗 tốn, 攻击 tấn công, 周围 xung quanh, 敌人 kẻ địch).
- The glossary entries still win: if a "zh" -> "vi" entry exists, use it exactly.
"""

NAME_PROMPT_TV = """You name things for the VIETNAMESE edition of a Chinese Warcraft III RPG map. Each item is the in-game name of an item, unit, building, shop, hero or ability (Chinese). Give its VIETNAMESE name in THUẦN VIỆT style (everyday natural Vietnamese).
- Translate the MEANING into natural pure-Vietnamese words whenever they exist; do NOT just read the characters in Hán Việt: 黑暗剑士 Kiếm Sĩ Bóng Tối (not Hắc Ám Kiếm Sĩ), 杂货店 Tiệm Tạp Hóa (not Tạp Hóa Điếm), 商店 Cửa Hàng, 科技商店 Cửa Hàng Công Nghệ, 专属商店 Cửa Hàng Đồ Riêng, 神秘藏宝室 Kho Báu Bí Ẩn, 绿龙巢穴 Hang Rồng Xanh, 船坞 Xưởng Đóng Tàu, 小酒馆 Quán Rượu Nhỏ, 疾风步 Bước Gió Lốc, 霜冻护甲 Giáp Băng Giá, 复仇之魂 Linh Hồn Báo Thù, 雷霆一击 Đòn Sấm Sét, 天鹰之剑 Kiếm Đại Bàng Trời, 基础权杖 Quyền Trượng Cơ Bản, 绿蜉蝣 Phù Du Xanh, 木桩 Cọc Gỗ.
- Keep Hán Việt only for proper names of people, places, realms/cultivation ranks, sects and clans where that is the convention (李广 Lý Quảng, 三荒 Tam Hoang, 真仙 Chân Tiên, 踏天境 Đạp Thiên Cảnh), and for syllables common in everyday Vietnamese (Kiếm, Thần, Ma, Long, Tiên) when they read naturally.
- Short and readable: 2-5 words, Title Case, full diacritics. Never English (except Latin text already in the source), never pinyin, never Chinese characters.
- Generic words: 碎片 Mảnh, 宝箱 Rương, 礼包 Gói Quà, 药水 Thuốc, 兑换 Đổi, 领取 Nhận, 首领 Boss, 精英 Tinh Anh, 世界BOSS Boss Thế Giới, 秘籍 Bí Kíp, 之书 Sách, (制作书) (Sách Chế Tạo), 新版 Mới, 测试 Thử.
- Keep EXACTLY every colour code |cAARRGGBB and |r (same order, same place: a code at the start stays at the start), every number, + sign and %, and any Latin text. 万 -> " vạn" (+18万 -> +18 vạn). Brackets: 【LV13】 -> [LV13], 【+10】 -> [+10]. Punctuation: ，-> ", " ；->"; " （）->(); quotation marks “ ” (never ").
- kind "name_fragment": the text is the END of a longer name whose beginning must stay unchanged; translate just this end (it is shown right after the kept beginning).
- Keep the same name for the same Chinese wording across items (the glossary gives names already decided: reuse them).
Return ONLY a JSON object {"<id>": "<Vietnamese name>", ...} with every id."""

CJK_MODES = ("thuanviet", "hanviet", "english")


def cjk_mode(cfg):
    """v4.24: kieu ten goc tieng Trung: thuanviet (mac dinh) | hanviet | english."""
    m = (cfg or {}).get("cjk_names") or "thuanviet"
    return m if m in CJK_MODES else "thuanviet"


class StopRun(Exception):
    """dung chay (nguoi dung bam Dung / vuot tran chi phi)."""

def validate_name(src, dst):
    """English rendering of a Chinese object name"""
    errs = validate(src, dst, 'name')
    if HAN.search(dst): errs.append('Chinese characters left in the English name')
    if not re.search(r'[^\W\d_]', strip_codes(dst)): errs.append('no letters')
    m = re.match(r'\|[cC][0-9a-fA-F]{8}', src)
    if m and not dst.lower().startswith(m.group(0).lower()): errs.append('must start with the same colour code %s' % m.group(0))
    if len(strip_codes(dst)) > max(60, 4 * len(strip_codes(src))): errs.append('too long for a name')
    return errs

class ApiError(Exception):
    """kind: auth | quota | rate | server | net | bad | '' (v4.7: de quyet dinh chuyen sang model du phong)"""
    def __init__(s, msg, fatal=False, kind='', code=0): super().__init__(msg); s.fatal = fatal; s.kind = kind; s.code = code

QUOTA_RE = re.compile(r'quota|insufficient|credit|billing|balance|exceeded your|out of funds|payment', re.I)

class Usage:
    """v4.7: chi phi cong don theo tung lan add() voi gia HIEN TAI -> doi model (du phong) giua chung van tinh dung,
    tran chi phi tinh tren tong ca 2 model."""
    def __init__(s, price_in=0.0, price_out=0.0):
        s.lock = threading.Lock(); s.price_in = float(price_in or 0); s.price_out = float(price_out or 0)
        s.d = dict(requests=0, prompt_tokens=0, completion_tokens=0, cached_tokens=0, reasoning_tokens=0, errors=0, retries=0, cost_usd=0.0)
        s.acc = 0.0
    def set_prices(s, price_in, price_out):
        with s.lock: s.price_in = float(price_in or 0); s.price_out = float(price_out or 0)
    def add(s, **k):
        free = k.pop('free', False)      # v4.24: subscription CLI (codex): count tokens, add no USD
        with s.lock:
            for a, b in k.items(): s.d[a] = s.d.get(a, 0) + b
            tok = ((k.get('prompt_tokens') or 0) * s.price_in + ((k.get('completion_tokens') or 0) + (k.get('reasoning_tokens') or 0)) * s.price_out) / 1e6
            c = float(k.get('cost_usd') or 0)
            s.acc += 0.0 if free else (c if c > 0 else tok)     # v4.7.1: grok CLI bao cost that (output_tokens da gom reasoning -> tinh tay bi dem 2 lan)
    def cost(s):
        """USD da tieu: grok CLI tu bao cost_usd; API: tinh theo gia/1M token (reasoning tinh nhu output)."""
        with s.lock:
            return s.acc

class Cache:
    def __init__(s, path):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        s.db = sqlite3.connect(path, check_same_thread=False); s.lock = threading.Lock()
        s.db.execute('create table if not exists tr (k text primary key, src text, vi text, model text, ts real)'); s.db.commit()
    @staticmethod
    def key(model, cls, hint, text): return hashlib.sha256(('%s|%s|%s|%s|%s' % (model, PROMPT_VERSION, cls, hint, text)).encode('utf-8')).hexdigest()
    def get(s, k):
        with s.lock:
            r = s.db.execute('select vi from tr where k=?', (k,)).fetchone()
        return r[0] if r else None
    def put(s, k, src, vi, model):
        with s.lock:
            s.db.execute('insert or replace into tr values (?,?,?,?,?)', (k, src, vi, model, time.time())); s.db.commit()
    def count(s):
        with s.lock: return s.db.execute('select count(*) from tr').fetchone()[0]

def http_json(url, body=None, headers=None, timeout=60, method=None):
    """-> (status, text, headers). urllib, khong can requests."""
    data = json.dumps(body, ensure_ascii=False).encode('utf-8') if body is not None else None
    req = urllib.request.Request(url, data=data, headers=dict(headers or {}), method=method or ('POST' if data is not None else 'GET'))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode('utf-8', 'replace'), dict(r.headers)
    except urllib.error.HTTPError as e:
        try: txt = e.read().decode('utf-8', 'replace')
        except Exception: txt = ''
        return e.code, txt, dict(e.headers or {})

class NetError(Exception):
    pass

def _post(url, body, headers, timeout):
    try:
        return http_json(url, body, headers, timeout)
    except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, OSError) as e:
        raise NetError(str(e))

def grok_exe(cfg=None):
    b = (cfg or {}).get('grok_bin') or 'grok'
    exe = shutil.which(b)
    if exe: return exe
    for c in (os.path.expanduser('~/.local/bin/grok'), os.path.expanduser('~/.grok/bin/grok'),
              os.path.expanduser('~/.grok/bin/grok.exe'), os.path.expanduser('~/.local/bin/grok.exe'),   # v4.8: Windows
              os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs', 'grok', 'grok.exe'),
              os.path.join(os.environ.get('LOCALAPPDATA', ''), 'grok', 'bin', 'grok.exe')):
        if c and os.path.isfile(c): return c
    return None

def _no_window():
    return {'creationflags': 0x08000000} if os.name == 'nt' else {}    # CREATE_NO_WINDOW: khong bat cua so console

# v4.24: grok CLI batch watchdog. Before this the CLI ran under subprocess.run(capture_output, timeout=cfg['timeout'])
# with cfg['timeout']=1800 s on time.monotonic(), which does NOT advance while the box/PC is suspended, and up to
# (max_retries+1) attempts inside + (max_retries+1) outer batch retries -> a CLI stuck on a dead connection (0 CPU,
# typically after a suspend) held its worker slot for hours of wall time. Now: own process group/session, output to
# temp files (no pipe-drain hang if a grandchild keeps the pipe open), and a kill when EITHER the process's own
# (monotonic) run time passes cli_batch_timeout OR wall-clock time passes cli_wall_timeout (catches suspend jumps).
CLI_BATCH_TIMEOUT = 600      # s of process run time (monotonic) per CLI call
CLI_WALL_TIMEOUT = 900       # s of wall-clock time per CLI call (tolerates a short suspend, catches long hangs)
CLI_TIMEOUT_RETRIES = 2      # re-runs of a timed-out call; then the batch is marked failed (map continues)
CLI_POLL = 2.0               # s between watchdog checks
_REAL_SUBPROCESS_RUN = subprocess.run


class CliTimeout(Exception):
    def __init__(s, why, run_s, wall_s):
        super().__init__(why); s.why = why; s.run_s = run_s; s.wall_s = wall_s


def _kill_tree(p):
    try:
        if os.name == 'nt':
            subprocess.run(['taskkill', '/F', '/T', '/PID', str(p.pid)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=20, **_no_window())
        else:
            import signal
            os.killpg(p.pid, signal.SIGKILL)       # start_new_session=True -> pgid == pid: CLI + all its children
    except Exception:
        pass
    try: p.kill()
    except Exception: pass
    try: p.wait(timeout=15)
    except Exception: pass


def _run_cli(cmd, run_limit, wall_limit, env=None, cwd=None, poll=None, stdin_path=None):
    """run a CLI with a watchdog; returns SimpleNamespace(returncode, stdout, stderr) or raises CliTimeout."""
    import types
    fo = tempfile.TemporaryFile(); fe = tempfile.TemporaryFile(); fi = open(stdin_path, 'rb') if stdin_path else None
    kw = dict(stdin=fi if fi is not None else subprocess.DEVNULL, stdout=fo, stderr=fe, env=env, cwd=cwd)
    if os.name == 'nt': kw['creationflags'] = 0x08000000 | 0x00000200    # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
    else: kw['start_new_session'] = True
    try:
        poll = CLI_POLL if poll is None else poll
        m0, w0 = time.monotonic(), time.time()
        p = subprocess.Popen(cmd, **kw)
        try:
            while True:
                try:
                    p.wait(timeout=poll); break
                except subprocess.TimeoutExpired:
                    run_s, wall_s = time.monotonic() - m0, time.time() - w0
                    why = None
                    if run_s > run_limit: why = 'run time %.0fs > %ss' % (run_s, run_limit)
                    elif wall_s > wall_limit: why = 'wall time %.0fs > %ss' % (wall_s, wall_limit)
                    if why:
                        _kill_tree(p)
                        raise CliTimeout(why, run_s, wall_s)
        except BaseException:
            if p.poll() is None: _kill_tree(p)
            raise
        def rd(f):
            f.seek(0); return f.read().decode('utf-8', 'replace')
        return types.SimpleNamespace(returncode=p.returncode, stdout=rd(fo), stderr=rd(fe))
    finally:
        fo.close(); fe.close()
        if fi is not None: fi.close()


# v4.17: `--tools ''` does NOT remove the CLI's built-in tools (an empty allow-list = no filter): every call shipped
# 24 tool definitions (~50 KB, ~7.8k input tokens) and the model sometimes called one -> 'permission_cancelled' /
# 'max_turns_reached' = billed failures (~10% of calls). Remove them by name; unknown names only warn.
GROK_CLI_TOOLS = ('run_terminal_command', 'read_file', 'search_replace', 'list_dir', 'grep', 'kill_command_or_subagent',
                  'todo_write', 'get_command_or_subagent_output', 'scheduler_create', 'scheduler_delete', 'scheduler_list',
                  'monitor', 'search_tool', 'use_tool', 'workflow', 'enter_plan_mode', 'exit_plan_mode', 'ask_user_question',
                  'send_feedback', 'image_gen', 'image_edit', 'image_to_video', 'reference_to_video', 'write',
                  'web_search', 'web_fetch', 'task', 'edit', 'bash')



# ---- v4.24: OpenAI Codex CLI provider ('codex_cli'): "codex exec" with the user's ChatGPT login (no API key, subscription: price 0).
# Same watchdog / timeout / retry semantics as grok_cli (own process group, temp files, CLI_BATCH_TIMEOUT / CLI_WALL_TIMEOUT).
CLI_PROVIDERS = ('grok_cli', 'codex_cli')
# features that only add tool definitions / context to every call (measured on codex-cli 0.177.4: 12.7k -> 7.9k input tokens per call)
CODEX_DISABLE = ('shell_tool', 'apps', 'plugins', 'image_generation', 'browser_use', 'computer_use', 'hooks')
CODEX_AUTH_RE = re.compile(r'not (logged|signed)|log ?in (again|required)|please log ?in|unauthori[sz]ed|\b401\b|refresh token|sign in again|auth(entication)? (failed|required|error)', re.I)
CODEX_QUOTA_RE = re.compile(r'usage limit|hit your .{0,30}limit|reached your .{0,30}limit|quota|insufficient|credits?\b|billing|upgrade to|out of (messages|usage)', re.I)
CODEX_RATE_RE = re.compile(r'rate.?limit|\b429\b|too many requests|overloaded|at capacity|temporarily|try again', re.I)
CODEX_BAD_RE = re.compile(r'not supported|model .{0,40}not found|invalid_request_error|invalid value|unknown (model|feature)|unexpected argument', re.I)
CODEX_CTX_RE = re.compile(r'context.{0,20}(length|window)|too (long|large)|maximum context', re.I)


def codex_exe(cfg=None):
    b = (cfg or {}).get('codex_bin') or 'codex'
    exe = shutil.which(b)
    if exe: return exe
    for c in (os.path.expanduser('~/.local/bin/codex'), '/usr/local/bin/codex', os.path.expanduser('~/.npm-global/bin/codex'),
              os.path.join(os.environ.get('APPDATA', ''), 'npm', 'codex.cmd'),
              os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs', 'codex', 'codex.exe')):
        if c and os.path.isfile(c): return c
    return None


def codex_cmd(exe, cfg, workdir, out_path):
    """argv for one non-interactive request (prompt is read from stdin via the trailing '-')."""
    cmd = [exe, 'exec', '--skip-git-repo-check', '--ephemeral', '--ignore-rules', '-s', 'read-only', '--json', '-C', workdir,
           '-c', 'approval_policy=never', '-c', 'web_search=disabled', '-o', out_path]
    if cfg.get('codex_ignore_user_config'): cmd.append('--ignore-user-config')
    if cfg.get('model'): cmd += ['-m', cfg['model']]
    if cfg.get('reasoning_effort'): cmd += ['-c', 'model_reasoning_effort=' + str(cfg['reasoning_effort'])]
    for f in (cfg['codex_disable'] if cfg.get('codex_disable') is not None else CODEX_DISABLE): cmd += ['--disable', f]
    cmd.append('-')
    return cmd


def parse_codex_events(text):
    """JSONL event stream of "codex exec --json" -> dict(msg=<last agent_message text>, usage={...}, error=<str>, failed=bool)."""
    msg = ''; usage = {}; err = ''; failed = False
    for line in (text or '').splitlines():
        line = line.strip()
        if not line.startswith('{'): continue
        try: e = json.loads(line)
        except ValueError: continue
        t = e.get('type')
        if t == 'item.completed':
            it = e.get('item') or {}
            if it.get('type') == 'agent_message' and it.get('text'): msg = it['text']
        elif t == 'turn.completed':
            u = e.get('usage') or {}
            for k, v in u.items():
                if isinstance(v, (int, float)): usage[k] = usage.get(k, 0) + v
        elif t == 'turn.failed':
            failed = True; err = str((e.get('error') or {}).get('message') or e.get('message') or err)
        elif t == 'error':
            err = err or str(e.get('message') or '')
    return dict(msg=msg, usage=usage, error=err, failed=failed)


class Client:
    def __init__(s, cfg, usage, log):
        s.cfg = cfg; s.usage = usage; s.log = log
        s.key = cfg.get('api_key') or ''; s.url = (cfg.get('base_url') or '').rstrip('/') + '/chat/completions'
        s.json_mode = bool(cfg.get('json_mode', True))
    def redact(s, t):
        t = str(t)
        return t.replace(s.key, '***') if s.key else t
    def chat_grok_cli(s, messages):
        """one request through the official `grok` CLI (headless, tools/subagents/web/plan/memory off). Only the binary is invoked."""
        cfg = s.cfg; exe = grok_exe(cfg)
        if not exe: raise ApiError('không tìm thấy grok CLI trên PATH (cài: https://x.ai/cli)', fatal=True, kind='auth')
        system = '\n\n'.join(m['content'] for m in messages if m['role'] == 'system')
        # v4.7.1: CLI la agent -> neu de mac dinh model hay "I'll decode..." roi doi goi tool, het --max-turns 1 -> is_error
        system += '\n\nYou have no tools in this session. Do not plan or describe steps; reply only with the final answer.'
        user = '\n\n'.join(m['content'] for m in messages if m['role'] != 'system')
        env = {k: v for k, v in os.environ.items() if k not in ('XAI_API_KEY', 'DEEPSEEK_API_KEY')}
        last = None; n_to = 0
        run_limit = min(float(cfg.get('timeout') or CLI_BATCH_TIMEOUT), float(cfg.get('cli_batch_timeout') or CLI_BATCH_TIMEOUT))
        wall_limit = max(run_limit, float(cfg.get('cli_wall_timeout') or CLI_WALL_TIMEOUT))
        to_retries = int(cfg.get('cli_timeout_retries', CLI_TIMEOUT_RETRIES))
        for attempt in range(cfg['max_retries'] + 1):
            d = tempfile.mkdtemp(prefix='wc3tr-grok-')
            try:
                open(os.path.join(d, 'system.txt'), 'w', encoding='utf-8').write(system)
                open(os.path.join(d, 'prompt.txt'), 'w', encoding='utf-8').write(user)
                cmd = [exe, '--prompt-file', os.path.join(d, 'prompt.txt'), '--system-prompt-file', os.path.join(d, 'system.txt'),
                       '--output-format', 'json', '--model', cfg['model'], '--max-turns', '1', '--no-subagents', '--no-memory',
                       '--disable-web-search', '--no-plan', '--permission-mode', 'dontAsk', '--disallowed-tools', ','.join(GROK_CLI_TOOLS), '--cwd', d]
                if cfg.get('reasoning_effort'): cmd += ['--reasoning-effort', cfg['reasoning_effort']]
                try:
                    if subprocess.run is not _REAL_SUBPROCESS_RUN:     # tests patch subprocess.run with a fake CLI
                        r = subprocess.run(cmd, capture_output=True, text=True, timeout=run_limit, stdin=subprocess.DEVNULL, env=env, cwd=d, encoding='utf-8', errors='replace', **_no_window())
                    else:
                        r = _run_cli(cmd, run_limit, wall_limit, env=env, cwd=d)
                except (CliTimeout, subprocess.TimeoutExpired) as e:
                    n_to += 1; s.usage.add(errors=1, retries=1)
                    last = 'grok CLI timeout (%s; killed process group)' % (getattr(e, 'why', None) or 'after %ss' % run_limit)
                    try: s.log('[!] TIMEOUT %s - attempt %d, timeout retry %d/%d (prompt %d chars)' % (last, attempt + 1, n_to, to_retries, len(user)))
                    except Exception: pass
                    if n_to > to_retries:
                        raise ApiError('giving up after %d timeouts: %s' % (n_to, last), kind='timeout')
                    continue
                out = (r.stdout or '').strip()
                try: j = json.loads(out[out.find('{'):out.rfind('}') + 1]) if '{' in out else None
                except ValueError: j = None
                if not isinstance(j, dict):
                    err = (r.stderr or out)[:300]
                    if re.search(r'not (logged|signed)|log ?in|unauthori[sz]ed|401|credentials', err, re.I):
                        raise ApiError('grok CLI is not signed in: run `grok login --device-auth`. (%s)' % err[:120], fatal=True, kind='auth')
                    last = 'grok CLI exit %s: %s' % (r.returncode, err); s.usage.add(errors=1, retries=1)
                    try: s.log('[!] %s (attempt %d)' % (last[:200], attempt + 1))
                    except Exception: pass
                    time.sleep(min(60, 2 ** attempt * 2 + random.random())); continue
                u = j.get('usage') or {}
                s.usage.add(requests=1, prompt_tokens=u.get('input_tokens', 0) or 0, completion_tokens=u.get('output_tokens', 0) or 0,
                            cached_tokens=u.get('cache_read_input_tokens', 0) or 0, reasoning_tokens=u.get('reasoning_tokens', 0) or 0,
                            cost_usd=float(j.get('total_cost_usd') or 0))
                if j.get('is_error'):
                    msg = str(j.get('result') or j.get('text') or '')[:300]
                    if 'turn' in str(j.get('subtype') or '') or j.get('stopReason') == 'tool_use':
                        # model doi goi tool / het luot: lan sau nhac ro, khong cho lau
                        user += '\n\nIMPORTANT: no tools are available. Output the final JSON now.'
                    if re.search(r'not (logged|signed)|log ?in|unauthori[sz]ed|401', msg, re.I): raise ApiError('grok CLI is not signed in: run `grok login --device-auth`. (%s)' % msg[:120], fatal=True, kind='auth')
                    last = 'grok CLI error (%s): %s' % (j.get('subtype') or j.get('stopReason') or '?', msg); s.usage.add(errors=1, retries=1)
                    try: s.log('[!] %s (prompt %d chars, attempt %d)' % (last[:200], len(user), attempt + 1))
                    except Exception: pass
                    if len(user) > int(cfg.get('split_prompt_chars') or 12000):
                        # v4.16: big batch failed after being billed -> let the caller split it instead of re-sending it whole
                        raise ApiError('split: ' + last, kind='split')
                    time.sleep(min(60, 2 ** attempt * 2 + random.random())); continue
                res, txt = j.get('result') or '', j.get('text') or ''
                # v4.12: 'result' doi khi la loi tom tat suy nghi, con JSON nam o 'text' -> chon cai doc duoc JSON
                if txt and txt != res and parse_json_obj(res) is None and parse_json_obj(txt) is not None:
                    return txt
                return res or txt
            finally: shutil.rmtree(d, ignore_errors=True)
        raise ApiError('giving up after %d attempts: %s' % (cfg['max_retries'] + 1, last), kind='server')

    def chat_codex_cli(s, messages):
        """one request through the official "codex exec" CLI (ChatGPT login): read-only sandbox, no approvals, ephemeral session,
        empty temp cwd, prompt on stdin, final message from -o file, token usage from the --json event stream. Only the binary is invoked."""
        cfg = s.cfg; exe = codex_exe(cfg)
        if not exe: raise ApiError('không tìm thấy codex CLI trên PATH (cài: npm i -g @openai/codex, rồi chạy: codex login)', fatal=True, kind='auth')
        system = '\n\n'.join(m['content'] for m in messages if m['role'] == 'system')
        system += '\n\nYou have no tools in this session. Do not plan or describe steps, do not run commands; reply only with the final answer.'
        user = '\n\n'.join(m['content'] for m in messages if m['role'] != 'system')
        env = {k: v for k, v in os.environ.items() if k not in ('XAI_API_KEY', 'DEEPSEEK_API_KEY', 'OPENAI_API_KEY', 'CODEX_API_KEY')}
        last = None; n_to = 0
        run_limit = min(float(cfg.get('timeout') or CLI_BATCH_TIMEOUT), float(cfg.get('cli_batch_timeout') or CLI_BATCH_TIMEOUT))
        wall_limit = max(run_limit, float(cfg.get('cli_wall_timeout') or CLI_WALL_TIMEOUT))
        to_retries = int(cfg.get('cli_timeout_retries', CLI_TIMEOUT_RETRIES))
        for attempt in range(cfg['max_retries'] + 1):
            d = tempfile.mkdtemp(prefix='wc3tr-codex-')
            try:
                prompt = '[INSTRUCTIONS]\n' + system + '\n\n[INPUT]\n' + user + '\n'
                pf = os.path.join(d, 'prompt.txt'); of = os.path.join(d, 'last.txt')
                with open(pf, 'w', encoding='utf-8') as _f: _f.write(prompt)
                cmd = codex_cmd(exe, cfg, d, of)
                try:
                    if subprocess.run is not _REAL_SUBPROCESS_RUN:     # tests patch subprocess.run with a fake CLI
                        r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=run_limit, env=env, cwd=d, encoding='utf-8', errors='replace', **_no_window())
                    else:
                        r = _run_cli(cmd, run_limit, wall_limit, env=env, cwd=d, stdin_path=pf)
                except (CliTimeout, subprocess.TimeoutExpired) as e:
                    n_to += 1; s.usage.add(errors=1, retries=1)
                    last = 'codex CLI timeout (%s; killed process group)' % (getattr(e, 'why', None) or 'after %ss' % run_limit)
                    try: s.log('[!] TIMEOUT %s - attempt %d, timeout retry %d/%d (prompt %d chars)' % (last, attempt + 1, n_to, to_retries, len(user)))
                    except Exception: pass
                    if n_to > to_retries:
                        raise ApiError('giving up after %d timeouts: %s' % (n_to, last), kind='timeout')
                    continue
                ev = parse_codex_events(r.stdout or '')
                u = ev['usage']
                if u:
                    s.usage.add(requests=1, prompt_tokens=int(u.get('input_tokens', 0) or 0), completion_tokens=int(u.get('output_tokens', 0) or 0),
                                cached_tokens=int(u.get('cached_input_tokens', 0) or 0), reasoning_tokens=int(u.get('reasoning_output_tokens', 0) or 0), free=True)
                txt = ''
                try:
                    if os.path.isfile(of): txt = open(of, encoding='utf-8', errors='replace').read().strip()
                except OSError: txt = ''
                txt = txt or ev['msg'].strip()
                if r.returncode == 0 and not ev['failed'] and txt:
                    if not u: s.usage.add(requests=1, free=True)
                    return txt
                msg = (ev['error'] or (r.stderr or '')[-400:] or (r.stdout or '')[-300:] or 'empty reply (exit %s)' % r.returncode).strip()
                msg1 = re.sub(r'\s+', ' ', msg)[:300]
                if CODEX_QUOTA_RE.search(msg) and not CODEX_AUTH_RE.search(msg):
                    raise ApiError('codex CLI: hết hạn mức gói ChatGPT: %s' % msg1, fatal=True, kind='quota')
                if CODEX_AUTH_RE.search(msg):
                    raise ApiError('codex CLI is not signed in: run: codex login. (%s)' % msg1[:120], fatal=True, kind='auth')
                if CODEX_BAD_RE.search(msg) and not CODEX_RATE_RE.search(msg) and not CODEX_CTX_RE.search(msg):
                    raise ApiError('codex CLI: model / tham số không hợp lệ: %s' % msg1, fatal=True, kind='bad')
                last = 'codex CLI exit %s: %s' % (r.returncode, msg1); s.usage.add(errors=1, retries=1)
                try: s.log('[!] %s (attempt %d)' % (last[:200], attempt + 1))
                except Exception: pass
                if CODEX_CTX_RE.search(msg) and len(user) > int(cfg.get('split_prompt_chars') or 12000):
                    raise ApiError('split: ' + last, kind='split')
                kind = 'rate' if CODEX_RATE_RE.search(msg) else 'server'
                if attempt >= cfg['max_retries']: raise ApiError('giving up after %d attempts: %s' % (cfg['max_retries'] + 1, last), kind=kind)
                wait = 2 ** attempt * (5 if kind == 'rate' else 2) + random.random()
                m = re.search(r'try again in (\d+(?:\.\d+)?)\s*(ms|s|sec|seconds|m|min|minutes)\b', msg, re.I)
                if m:
                    v = float(m.group(1)); u0 = m.group(2).lower(); v = v / 1000 if u0 == 'ms' else v * 60 if u0.startswith('m') else v
                    wait = max(wait, v + 1)
                time.sleep(min(float(cfg.get('retry_after_max') or 90), wait)); continue
            finally: shutil.rmtree(d, ignore_errors=True)
        raise ApiError('giving up after %d attempts: %s' % (cfg['max_retries'] + 1, last), kind='server')

    def chat(s, messages):
        cfg = s.cfg
        if cfg.get('provider') == 'grok_cli': return s.chat_grok_cli(messages)
        if cfg.get('provider') == 'codex_cli': return s.chat_codex_cli(messages)
        xai = cfg.get('provider') == 'xai'
        body = {'model': cfg['model'], 'messages': messages, 'temperature': cfg['temperature']}
        # xAI: max_tokens is deprecated, max_completion_tokens counts visible output only (reasoning tokens are extra)
        body['max_completion_tokens' if xai else 'max_tokens'] = cfg['max_tokens']
        if xai and cfg.get('reasoning_effort'): body['reasoning_effort'] = cfg['reasoning_effort']
        headers_extra = {}
        if s.json_mode: body['response_format'] = {'type': 'json_object'}
        body.update(cfg.get('extra_body') or {})
        last = None; kind = 'server'
        hdr = {'Authorization': 'Bearer ' + s.key, 'Content-Type': 'application/json'}
        wait_max = float(cfg.get('retry_after_max') or 90)
        for attempt in range(cfg['max_retries'] + 1):
            try:
                code, txt0, rh = _post(s.url, body, hdr, cfg['timeout'])
            except NetError as e:
                last = 'network: ' + s.redact(e); kind = 'net'; s.usage.add(errors=1, retries=1); time.sleep(min(wait_max, 2 ** attempt + random.random()) if attempt < cfg['max_retries'] else 0); continue
            if code == 200:
                try: j = json.loads(txt0)
                except ValueError: last = 'bad JSON from server'; s.usage.add(errors=1, retries=1); continue
                u = j.get('usage') or {}
                det = u.get('prompt_tokens_details') or {}; cdet = u.get('completion_tokens_details') or {}
                s.usage.add(requests=1, prompt_tokens=u.get('prompt_tokens', 0) or 0, completion_tokens=u.get('completion_tokens', 0) or 0,
                            cached_tokens=det.get('cached_tokens', 0) or u.get('prompt_cache_hit_tokens', 0) or 0, reasoning_tokens=cdet.get('reasoning_tokens', 0) or 0)
                try: s.last_finish = (j['choices'][0] or {}).get('finish_reason')   # v4.23: de bao 'bi cat' thay vi 'sai JSON'
                except (KeyError, IndexError, TypeError, AttributeError): s.last_finish = None
                try: return j['choices'][0]['message'].get('content') or ''
                except (KeyError, IndexError, TypeError, AttributeError): last = 'unexpected response: ' + s.redact(txt0[:300]); continue
            txt = s.redact(txt0[:500])
            if code == 400 and s.json_mode and 'response_format' in txt.lower():
                s.json_mode = False; body.pop('response_format', None); s.log('server rejects response_format; continuing without JSON mode'); continue
            if code == 402 or (code in (403, 429) and QUOTA_RE.search(txt)):
                # het han muc / het tien: thu lai vo ich -> bao ngay (co du phong thi chuyen sang du phong)
                raise ApiError('HTTP %d (hết hạn mức) từ %s: %s' % (code, s.url, txt), fatal=True, kind='quota', code=code)
            if code in (401, 403):
                raise ApiError('HTTP %d (key sai / không có quyền) từ %s: %s' % (code, s.url, txt), fatal=True, kind='auth', code=code)
            if code in (404, 400, 422):
                raise ApiError('HTTP %d from %s: %s' % (code, s.url, txt), fatal=True, kind='bad', code=code)
            kind = 'rate' if code == 429 else 'server'
            last = 'HTTP %d: %s' % (code, txt); s.usage.add(errors=1, retries=1)
            if attempt >= cfg['max_retries']: break
            ra = (rh or {}).get('Retry-After')
            time.sleep(min(wait_max, float(ra)) if ra and ra.replace('.', '').isdigit() else min(wait_max, 2 ** attempt * 2 + random.random()))
        raise ApiError('giving up after %d attempts: %s' % (cfg['max_retries'] + 1, last), kind=kind)


class FailoverClient:
    """v4.7: model chinh + model du phong. Model chinh loi (het han muc / gioi han toc do / loi may chu / mang / key sai /
    model khong ton tai) -> chuyen HAN sang du phong cho phan con lai cua lan chay (ghi log, khong ghi key).
    Gia tinh tien doi theo model dang dung (Usage.set_prices) -> tran chi phi tinh tren tong ca hai."""
    def __init__(s, primary, fallback, usage, log):
        s.primary = dict(primary); s.fallback = dict(fallback) if fallback else None
        s.usage = usage; s.log = log or (lambda m: None); s.lock = threading.Lock()
        s.clients = [Client(s.primary, usage, s.log)] + ([Client(s.fallback, usage, s.log)] if s.fallback else [])
        s.idx = 0; s.switch_reason = None; s.switched_at = None
    @property
    def active_cfg(s): return s.primary if s.idx == 0 else s.fallback
    @property
    def switched(s): return s.idx == 1
    @property
    def model(s): return s.active_cfg.get('model', '')
    @property
    def last_finish(s): return getattr(s.clients[s.idx], 'last_finish', None)
    def label(s, cfg=None):
        c = cfg or s.active_cfg
        return '%s · %s' % (c.get('label') or c.get('provider'), c.get('model'))
    def _switch(s, err):
        with s.lock:
            if s.idx == 1 or not s.fallback: return
            s.idx = 1; s.switch_reason = err.kind or 'error'; s.switched_at = time.time()
            s.usage.set_prices(s.fallback.get('price_in', 0), s.fallback.get('price_out', 0))
        why = {'quota': 'hết hạn mức', 'rate': 'bị giới hạn tốc độ', 'server': 'lỗi máy chủ', 'net': 'lỗi mạng',
               'auth': 'key sai / không có quyền', 'bad': 'model / yêu cầu không hợp lệ'}.get(err.kind, 'lỗi')
        s.log('CHUYỂN SANG MODEL DỰ PHÒNG: %s → %s (lý do: %s · %s)' % (s.label(s.primary), s.label(s.fallback), why, str(err)[:160]))
    def chat(s, messages):
        i = s.idx
        try:
            return s.clients[i].chat(messages)
        except ApiError as e:
            if i == 0 and s.fallback:
                s._switch(e)
                return s.clients[1].chat(messages)
            raise


# v4.16: adaptive batching. A batch is capped by item count, source chars AND the estimated size of the reply
# (Vietnamese output bytes): long Chinese tooltips expand ~4-5x in UTF-8 bytes, so a 30k-char tip batch asked
# the model for ~150 KB of JSON and the reply was truncated -> billed failure, re-sent whole, then split.
LONG_ITEM_CHARS = 120


def est_out_bytes(text):
    """Estimated UTF-8 bytes of the Vietnamese translation (+ JSON quoting) of one source string."""
    han = len(HAN.findall(text))
    return int(han * 4.6 + (len(text) - han) * 1.15) + 12


def batch_limits(cfg, long_batch):
    size = max(1, int(cfg.get('batch_size') or 20))
    chars = max(1, int(cfg.get('batch_chars') or 5000))
    out = int(cfg.get('batch_out_bytes') or 0)
    if long_batch:
        size = max(1, min(size, int(cfg.get('batch_size_long') or size)))
        if cfg.get('batch_out_bytes_long'): out = int(cfg['batch_out_bytes_long'])
    return size, chars, out


def plan_batches(todo, cfg):
    """-> list of batches (lists of jobs). Same streams/unit rules as before, plus the output-size cap;
    a batch counts as 'long' once it holds an item >= LONG_ITEM_CHARS (then the long caps apply)."""
    out = []
    for stream in (['cjkname'], ['name'], ['title'], ['text', 'speaker', 'maptitle']):
        items = [j for j in todo if j['cls'] in stream]
        cur = []; chars = 0; ob = 0; long_b = False
        for j in items:
            t = j['text']; w = est_out_bytes(t); lg = long_b or len(t) >= LONG_ITEM_CHARS
            size, cap_c, cap_o = batch_limits(cfg, lg)
            if cur and (len(cur) >= size or chars + len(t) > cap_c or (cap_o and ob + w > cap_o) or cur[-1]['unit'] != j['unit']):
                out.append(cur); prev = cur[-3:]; cur = []; chars = 0; ob = 0; lg = len(t) >= LONG_ITEM_CHARS
                if prev and prev[-1]['unit'] == j['unit'] and stream[0] not in ('title', 'cjkname', 'name'): j['_ctx'] = [p['text'] for p in prev]
            cur.append(j); chars += len(t); ob += w; long_b = lg
        if cur: out.append(cur)
    return out


def test_connection(cfg, timeout=20):
    """Kiem tra ket noi KHONG ton tien: API -> GET /models; grok CLI -> `grok --version`. -> (ok, message)"""
    if cfg.get('provider') == 'codex_cli':
        exe = codex_exe(cfg)
        if not exe: return False, 'không tìm thấy codex trên PATH'
        try:
            r = subprocess.run([exe, '--version'], capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL, **_no_window())
            if r.returncode != 0: return False, 'codex lỗi: %s' % (r.stderr or r.stdout).strip()[:100]
            ver = (r.stdout or r.stderr).strip()[:60]
            r2 = subprocess.run([exe, 'login', 'status'], capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL, **_no_window())
            st = ((r2.stdout or '') + ' ' + (r2.stderr or '')).strip()
            ok = r2.returncode == 0 and not re.search(r'not (logged|signed)', st, re.I)
            return ok, '%s · %s' % (ver, (st[:80] or ('đã đăng nhập' if ok else 'chưa đăng nhập: chạy codex login')))
        except Exception as e:  # noqa: BLE001
            return False, 'codex lỗi: %s' % e
    if cfg.get('provider') == 'grok_cli':
        exe = grok_exe(cfg)
        if not exe: return False, 'không tìm thấy grok trên PATH'
        try:
            r = subprocess.run([exe, '--version'], capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL, **_no_window())
            return r.returncode == 0, ('grok %s' % (r.stdout or r.stderr).strip()[:80])
        except Exception as e:  # noqa: BLE001
            return False, 'grok lỗi: %s' % e
    key = cfg.get('api_key') or ''
    if not key: return False, 'chưa có API key'
    url = (cfg.get('base_url') or '').rstrip('/') + '/models'
    try:
        code, txt, _ = http_json(url, None, {'Authorization': 'Bearer ' + key}, timeout)
    except Exception as e:  # noqa: BLE001
        return False, 'lỗi mạng: %s' % str(e).replace(key, '***')[:150]
    if code == 200: return True, 'kết nối OK (HTTP 200)'
    return False, 'HTTP %d: %s' % (code, txt.replace(key, '***')[:150])

def parse_json_obj(txt):
    t = txt.strip()
    t = re.sub(r'^```(?:json)?\s*|\s*```$', '', t)
    try: return json.loads(t)
    except ValueError: pass
    a, b = t.find('{'), t.rfind('}')
    if a != -1 and b > a:
        try: return json.loads(t[a:b + 1])
        except ValueError: pass
    # v4.12: Grok CLI doi khi noi them loi giai thich / suy nghi (co dau ngoac) truoc/sau JSON -> lay object JSON lon nhat
    best = None; dec = json.JSONDecoder(); i = t.find('{')
    while i != -1:
        try:
            o, end = dec.raw_decode(t, i)
            if isinstance(o, dict) and (best is None or len(o) > len(best[0])): best = (o, end)
            i = t.find('{', end if isinstance(o, dict) else i + 1)
        except ValueError:
            i = t.find('{', i + 1)
    return best[0] if best else None

class Translator:
    def __init__(s, cfg, cache, glossary, log, usage=None, mock=False, fallback_cfg=None, client=None):
        s.cfg = cfg; s.cache = cache; s.gl = glossary; s.log = log; s.mock = mock
        sim = (not mock) or cfg.get('mock_cost')       # v4.7: che do thu KHONG tinh tien (tru khi test bat mock_cost)
        s.usage = usage or Usage(cfg.get('price_in', 0) if sim else 0, cfg.get('price_out', 0) if sim else 0)
        s.fallback_cfg = fallback_cfg
        s.client = None if mock else (client or FailoverClient(cfg, fallback_cfg, s.usage, log))
        s.failures = {}; s.lock = threading.Lock(); s.done = 0; s.total = 0; s.fatal = None
        # v4.5 hooks
        s.stop_ev = threading.Event(); s.pause_ev = threading.Event()   # pause_ev set = dang tam dung
        s.cap = float(cfg.get('cost_cap') or 0)       # 0 = khong gioi han
        s.reserved = 0.0; s.stop_reason = None; s.stopped = set(); s.force = set()
        s.on_result = None                            # callback(list[(key, src, vi)])
        s.on_progress = None                          # callback(dict)
        s.batches_total = 0; s.batches_done = 0

    def _prov(s):
        return (s.client.active_cfg if s.client is not None else s.cfg).get('provider')

    def _model(s):
        return s.client.model if s.client is not None else s.cfg['model']

    def stop(s, reason='user'):
        if not s.stop_reason: s.stop_reason = reason
        s.stop_ev.set(); s.pause_ev.clear()

    def est_cost_hi(s, msgs, items):
        """uoc tinh chi phi cao nhat cua 1 request (de chan truoc khi gui)."""
        cin = sum(len(m['content']) for m in msgs) / 2.6
        cout = sum(len(j['text']) for j in items) / 1.6 + 12 * len(items) + 40
        f = 1.5 if s._prov() == 'grok_cli' else 1.0   # reasoning cua CLI
        pin, pout = s.usage.price_in, s.usage.price_out
        if s.client is not None and s.client.fallback and not s.client.switched:
            # request nay co the bi chuyen sang du phong giua chung -> dat cho theo gia cao hon cua 2 model
            pin = max(pin, float(s.client.fallback.get('price_in') or 0)); pout = max(pout, float(s.client.fallback.get('price_out') or 0))
            if s.client.fallback.get('provider') == 'grok_cli': f = 1.5
        return f * (cin * pin + cout * pout) / 1e6

    def _gate(s, msgs, items):
        """cho khi tam dung; dung neu bam Dung hoac neu request nay co the vuot tran chi phi. -> uoc tinh da dat cho"""
        while s.pause_ev.is_set() and not s.stop_ev.is_set(): time.sleep(0.05)
        if s.stop_ev.is_set(): raise StopRun(s.stop_reason or 'user')
        est = s.est_cost_hi(msgs, items)
        if s.cap > 0:
            with s.lock:
                spent = s.usage.cost()
                if spent + s.reserved + est > s.cap:
                    s.stop('cap')
                    s.log('DỪNG: lô tiếp theo (~$%.4f) sẽ vượt trần chi phí $%.2f (đã dùng $%.4f)' % (est, s.cap, spent))
                    raise StopRun('cap')
                s.reserved += est
        return est

    def _ungate(s, est):
        if s.cap > 0:
            with s.lock: s.reserved = max(0.0, s.reserved - est)
            if s.usage.cost() >= s.cap:
                s.stop('cap'); s.log('DỪNG: đã chạm trần chi phí $%.2f' % s.cap)

    # ---- v4.18: multi-level fields joined with ',' whose levels repeat (e.g. 20 identical level tooltips, 7k chars)
    # overflow the reply and come back as truncated non-JSON 3x. Translate each distinct level once, then re-join.
    SUB = '\x1e#'

    @staticmethod
    def split_levels(text, min_len=600, min_parts=3):
        """-> list of level segments if text is a long ','-joined list with repeated levels, else None."""
        if len(text) < min_len or ',' not in text: return None
        parts = text.split(',')
        if len(parts) < min_parts or any(not p.strip() for p in parts): return None
        if len(set(parts)) * 2 > len(parts): return None          # need heavy repetition
        return parts

    def run(s, jobs, map_title=''):
        groups = {}; out = []
        for j in jobs:
            parts = s.split_levels(j['text'])
            if not parts: out.append(j); continue
            uniq = list(dict.fromkeys(parts)); subs = []
            for i, seg in enumerate(uniq):
                sj = dict(j); sj['key'] = '%s%s%d' % (j['key'], s.SUB, i); sj['text'] = seg
                if j.get('keep'): sj['keep'] = [k for k in j['keep'] if k in seg]
                subs.append(sj)
            groups[j['key']] = (j, parts, {seg: sj['key'] for seg, sj in zip(uniq, subs)})
            out.extend(subs)
        if not groups: return s._run_core(jobs, map_title)
        s.log('[lv] %d chuỗi nhiều cấp lặp lại -> dịch %d cấp riêng' % (len(groups), len(out) - (len(jobs) - len(groups))))
        cb = s.on_result; sub_res = {}

        def join(pk):
            j, parts, m = groups[pk]
            if all(m[p] in sub_res for p in parts): return ','.join(sub_res[m[p]] for p in parts)
            return None

        def on_result(got):
            plain = []; done = set()
            for k, src, vi in got:
                if s.SUB in k:
                    sub_res[k] = vi; pk = k.split(s.SUB, 1)[0]
                    if pk not in done:
                        v = join(pk)
                        if v is not None: done.add(pk); plain.append((pk, groups[pk][0]['text'], v))
                else: plain.append((k, src, vi))
            if plain and cb: cb(plain)
        s.on_result = on_result
        try:
            res = s._run_core(out, map_title)
        finally:
            s.on_result = cb
        for k in [k for k in res if s.SUB in k]: sub_res[k] = res.pop(k)
        for pk, (j, parts, m) in groups.items():
            v = join(pk)
            if v is not None: res[pk] = v; continue
            errs = [s.failures.pop(k)['error'] for k in list(m.values()) if k in s.failures]
            stopped = [k for k in m.values() if k in s.stopped]
            for k in stopped: s.stopped.discard(k)
            if stopped and not errs: s.stopped.add(pk)
            else: s.failures[pk] = {'text': j['text'], 'error': (errs[0] if errs else 'level missing'), 'ctx': j.get('ctx')}
        for k in [k for k in s.stopped if s.SUB in k]: s.stopped.discard(k)
        for k in [k for k in s.failures if s.SUB in k]: s.failures.pop(k)
        return res

    # ---- jobs: list of dict(key,cls,hint,text,ctx,unit,order)
    def _run_core(s, jobs, map_title=''):
        res = {}; todo = []
        for j in jobs:
            cls_k = j['cls'] + ('|cjk-' + cjk_mode(s.cfg) if HAN.search(j['text']) else '')
            if j.get('keep'): cls_k += '|keep:' + '\x1f'.join(j['keep'])
            ck = Cache.key(s.cfg['model'], cls_k, j['hint'], j['text']); j['ck'] = ck
            v = s.cache.get(ck) if (not s.mock or s.cfg.get('mock_cache')) and j['key'] not in s.force else None
            if v is None and s.fallback_cfg and not s.mock and j['key'] not in s.force:      # ban dich cu cua model du phong
                v = s.cache.get(Cache.key(s.fallback_cfg.get('model', ''), cls_k, j['hint'], j['text']))
            if v is not None: res[j['key']] = v
            else: todo.append(j)
        s.done = 0; s.total = len(todo); s.cached = len(jobs) - len(todo)
        s.log('jobs: %d unique strings, %d from cache, %d to translate' % (len(jobs), s.cached, len(todo)))
        if not todo: return res
        batches = s._batches(todo); s.batches_total = len(batches); s.batches_done = 0
        s.log('%d batches, concurrency %d, model %s%s' % (len(batches), s.cfg['concurrency'], s._model(), (' (dự phòng: %s)' % s.fallback_cfg.get('model')) if s.fallback_cfg and not s.mock else ''))
        with cf.ThreadPoolExecutor(max_workers=s.cfg['concurrency']) as ex:
            futs = [ex.submit(s._run_batch, b, map_title, res) for b in batches]
            try:
                for f in cf.as_completed(futs):
                    f.result()
            except BaseException:
                for f in futs: f.cancel()
                raise
        if s.fatal: raise s.fatal
        return res

    def _progress(s):
        if s.on_progress:
            try: s.on_progress(dict(done=s.done, total=s.total, batches=s.batches_done, batches_total=s.batches_total,
                                    cost=s.usage.cost(), usage=dict(s.usage.d), cached=getattr(s, 'cached', 0)))
            except Exception: pass

    def _batches(s, todo):
        return plan_batches(todo, s.cfg)

    def _request(s, items, map_title, errors, context):
        ids = {str(i + 1): j for i, j in enumerate(items)}
        def gentry(r):
            if HAN.search(r['english']):
                if s.cfg.get('cjk_names') == 'english': return {'zh': r['english'], 'en': r['vietnamese'], 'rule': 'write this name in English exactly as given'}
                return {'zh': r['english'], 'vi': r['vietnamese'], 'rule': 'write this name exactly as given'}
            return {'en': r['english'], 'vi': r['vietnamese'], 'rule': 'keep in English' if r['vietnamese'].lower() == r['english'].lower() else 'translate as'}
        payload = {'map': map_title or items[0]['unit'], 'glossary': [gentry(r) for r in s.gl.relevant([j['text'] for j in items])]}
        names = items[0]['cls'] in ('cjkname', 'name')
        cjk = items[0]['cls'] == 'cjkname' or any(HAN.search(j['text']) for j in items)
        if s.cfg.get('extra_instructions'): payload['extra_instructions'] = s.cfg['extra_instructions']
        if context: payload['context_before'] = context
        its = []
        for i, j in ids.items():
            d = {'id': i, 'kind': j['hint']}
            m = re.search(r'speaker: (.+)$', j.get('ctx') or '')
            if m: d['speaker'] = m.group(1)
            d['text'] = j['text']
            if j.get('keep'): d['keep_exactly'] = j['keep']      # Chinese chat commands players must type: copy unchanged
            if errors.get(i): d['previous_attempt_error'] = errors[i]
            its.append(d)
        payload['items'] = its
        en = s.cfg.get('cjk_names') == 'english'
        tv = cjk_mode(s.cfg) == 'thuanviet'
        sysp = ((NAME_PROMPT_EN if en else (NAME_PROMPT_TV if tv else NAME_PROMPT)) if items[0]['cls'] == 'cjkname' else NAME_PROMPT_VI) if names else (SYSTEM_PROMPT + (CJK_ADDENDUM_EN if en else CJK_ADDENDUM + (CJK_THUANVIET_RULES if tv else '')) if cjk else SYSTEM_PROMPT)
        msgs = [{'role': 'system', 'content': sysp}, {'role': 'user', 'content': (('Give the English names. Reply with JSON only.\n' if s.cfg.get('cjk_names') == 'english' and items[0]['cls'] == 'cjkname' else 'Give the Vietnamese names. Reply with JSON only.\n') if names else 'Translate these items. Reply with JSON only.\n') + json.dumps(payload, ensure_ascii=False)}]
        est = s._gate(msgs, items)
        try:
            if s.mock:
                obj = s._mock(ids, items[0]['cls'] == 'cjkname')
                pin = sum(len(m['content']) for m in msgs) / 3.2
                pout = len(json.dumps(obj, ensure_ascii=False)) / 2.2
                s.usage.add(requests=1, prompt_tokens=int(pin), completion_tokens=int(pout))
                if s.cfg.get('mock_delay'): time.sleep(float(s.cfg['mock_delay']))
                return ids, obj
            txt = s.client.chat(msgs)
            return ids, parse_json_obj(txt)
        finally:
            s._ungate(est)

    @staticmethod
    def _mock(ids, names):
        """ban dich gia (KHONG goi AI): giu nguyen ma, them 'ạ ' -> du dieu kien kiem tra."""
        obj = {}
        for i, j in ids.items():
            t = j['text']; core = t.strip()
            lead = t[:len(t) - len(t.lstrip())]; trail = t[len(t.rstrip()):]
            if HAN.search(t):     # mock for Chinese sources: drop the Han characters so validation can pass
                core = HAN.sub('', core).strip() or 'x'
                if names:
                    m = re.match(r'\|[cC][0-9a-fA-F]{8}', t); core = re.sub(r'^\|[cC][0-9a-fA-F]{8}', '', core)
                    obj[i] = (m.group(0) if m else '') + 'Name ' + core; continue
                core = 'ạ xxxxxx ' + core
                obj[i] = lead + core + trail; continue
            obj[i] = lead + 'ạ ' + core + trail
        return obj

    def _run_batch(s, items, map_title, res):
        if s.fatal: return
        if s.stop_ev.is_set():
            with s.lock: s.stopped.update(j['key'] for j in items)
            return
        context = items[0].get('_ctx', [])
        pending = list(items); errors = {}; stopped = False; to_failed = []
        for attempt in range(s.cfg['max_retries'] + 1):
            if not pending or stopped: break
            if s._prov() in CLI_PROVIDERS:
                # big batches: a truncated / unparsable reply is split in halves, never into hundreds of single calls
                n = max(1, -(-len(pending) // (2 ** attempt))) if attempt else len(pending)
                groups = [pending[i:i + n] for i in range(0, len(pending), n)]
            else:
                groups = [pending] if attempt < 2 else [[j] for j in pending]
            nxt = []
            for gi, grp in enumerate(groups):
                if stopped:
                    nxt.extend(grp); continue
                try:
                    ids, obj = s._request(grp, map_title, {str(i + 1): errors.get(j['key']) for i, j in enumerate(grp) if errors.get(j['key'])}, context)
                except StopRun:
                    stopped = True; nxt.extend(grp); continue
                except ApiError as e:
                    if e.fatal: s.fatal = e; s.stop('error'); return
                    if e.kind == 'timeout':
                        # v4.24: CLI timed out on every retry -> fail only this group now (no further split/resend), run goes on
                        s.log('[!] TIMEOUT: bỏ qua %d mục của lô này (đánh dấu lỗi, map vẫn chạy tiếp): %s' % (len(grp), str(e)[:200]))
                        with s.lock:
                            for j in grp: s.failures[j['key']] = {'text': j['text'], 'error': str(e)[:200], 'ctx': j.get('ctx')}
                        to_failed.extend(grp)
                        continue
                    for j in grp: errors[j['key']] = str(e)[:200]; nxt.append(j)
                    continue
                if attempt: s.usage.add(retries=0)
                if not isinstance(obj, dict):
                    s.log('[!] phản hồi AI không phải JSON (%d mục, lượt thử %d) - chia nhỏ và thử lại' % (len(grp), attempt + 1))
                    for j in grp: errors[j['key']] = 'response was not a JSON object'; nxt.append(j)
                    continue
                got = []
                for i, j in ids.items():
                    v = obj.get(i)
                    if isinstance(v, (int, float)): v = str(v)
                    if not isinstance(v, str): errors[j['key']] = 'missing in response'; nxt.append(j); continue
                    v = fix_whitespace(j['text'], normalize_punct(j['text'], v))
                    e = validate_name(j['text'], v) if j['cls'] == 'cjkname' else validate_keep(j['text'], v, j['cls'], j.get('keep', ()))
                    if e: errors[j['key']] = '; '.join(e)[:300]; nxt.append(j); continue
                    with s.lock: res[j['key']] = v
                    got.append((j['key'], j['text'], v))
                    if not s.mock or s.cfg.get('mock_cache'): s.cache.put(j['ck'], j['text'], v, s._model())
                if got and s.on_result:
                    try: s.on_result(got)
                    except Exception: pass
            pending = nxt
        with s.lock:
            if stopped:
                s.stopped.update(j['key'] for j in pending)
            else:
                for j in pending: s.failures[j['key']] = {'text': j['text'], 'error': errors.get(j['key']), 'ctx': j.get('ctx')}
            s.done += len(items) - (len(pending) if stopped else 0)
            s.batches_done += 1
            if (s.done // (10 * max(1, s.cfg['batch_size']))) != ((s.done - len(items)) // (10 * max(1, s.cfg['batch_size']))) or s.done == s.total: s.log('progress %d/%d  tokens in/out %d/%d' % (s.done, s.total, s.usage.d['prompt_tokens'], s.usage.d['completion_tokens']))
        s._progress()
