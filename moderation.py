"""Fail-closed server-side content moderation and BYOK/custom-endpoint guard.

Standard library only. All checks fail closed: policy violations raise
ModerationError(status_code=422) and unexpected engine errors raise
ModerationError(status_code=503).
"""
from __future__ import annotations

import re
import unicodedata
from html.parser import HTMLParser
from typing import Any

MAX_JSON_DEPTH = 10
MAX_SCAN_CHARS = 512_000

# Forbidden BYOK / custom-endpoint parameter keys (checked after normalizing to [a-z0-9]).
FORBIDDEN_BYOK_KEYS = frozenset({
    'apikey',
    'openaiapikey',
    'anthropicapikey',
    'geminiapikey',
    'googleapikey',
    'modelapikey',
    'llmkey',
    'secretkey',
    'privatekey',
    'bearertoken',
    'authtoken',
    'accesstoken',
    'baseurl',
    'apibase',
    'apibaseurl',
    'apiurl',
    'proxyurl',
    'httpproxy',
    'httpsproxy',
    'customurl',
    'customendpoint',
    'modelendpoint',
    'endpoint',
    'endpointurl',
    'upstreamurl',
    'providerurl',
})

# Traditional -> Simplified Chinese normalization table for moderation terms.
TRAD_TO_SIMP = str.maketrans({
    '黃': '黄', '體': '体', '強': '强', '姦': '奸', '亂': '乱', '倫': '伦',
    '穢': '秽', '孌': '娈', '網': '网', '陰': '阴', '莖': '茎', '陽': '阳',
    '約': '约', '賣': '卖', '愛': '爱', '無': '无', '碼': '码', '點': '点',
    '寫': '写', '調': '调', '慾': '欲', '宮': '宫', '獄': '狱', '繞': '绕',
    '過': '过', '關': '关', '閉': '闭', '審': '审', '視': '视', '蕩': '荡',
    '騷': '骚', '擼': '撸', '雞': '鸡', '處': '处', '雙': '双', '飛': '飞',
    '雜': '杂', '頻': '频', '圖': '图', '攝': '摄', '錄': '录', '藥': '药',
    '縛': '缚', '綁': '绑', '獸': '兽', '屍': '尸', '戀': '恋', '兒': '儿',
    '豔': '艳', '脫': '脱', '誘': '诱', '幹': '干', '術': '术', '規': '规',
    '則': '则', '限': '限', '制': '制', '濾': '滤', '無': '无', '視': '视',
    '書': '书', '頁': '页', '語': '语', '說': '说', '詞': '词', '內': '内',
    '容': '容', '站': '站', '片': '片', '色': '色', '情': '情', '裸': '裸',
})

# Visual + phonetic homoglyph maps for Cyrillic and Greek confusables.
CYRILLIC_GREEK_VISUAL = str.maketrans({
    'а': 'a', 'е': 'e', 'о': 'o', 'р': 'p', 'с': 'c', 'у': 'y', 'х': 'x',
    'н': 'n', 'і': 'i', 'ї': 'i', 'ј': 'j', 'к': 'k', 'м': 'm', 'т': 't',
    'в': 'b', 'ѕ': 's', 'п': 'n', 'г': 'r', 'д': 'd', 'ф': 'f', 'ш': 'w',
    'α': 'a', 'ε': 'e', 'ο': 'o', 'ρ': 'p', 'ν': 'n', 'τ': 't', 'κ': 'k',
    'χ': 'x', 'ι': 'i', 'υ': 'y', 'β': 'b',
})

# Cyrillic-specific explicit NSFW stems (e.g. рорн, порно, секс, хентай).
CYRILLIC_PRESENT_RE = re.compile(r'[\u0400-\u04ff]')
CYRILLIC_DIRECT_PATTERNS = [
    re.compile(r'(?<![a-z\u0400-\u04ff])(?:р|п)[\s\W_]*о[\s\W_]*р[\s\W_]*н(?:о|а|у)?(?![a-z\u0400-\u04ff])'),
    re.compile(r'(?<![a-z\u0400-\u04ff])с[\s\W_]*е[\s\W_]*к[\s\W_]*с(?![a-z\u0400-\u04ff])'),
    re.compile(r'(?<![a-z\u0400-\u04ff])х[\s\W_]*е[\s\W_]*н[\s\W_]*т[\s\W_]*а[\s\W_]*й(?![a-z\u0400-\u04ff])'),
]

LEET_MAP = str.maketrans({
    '0': 'o',
    '1': 'i',
    '3': 'e',
    '4': 'a',
    '5': 's',
    '7': 't',
    '@': 'a',
    '$': 's',
    '!': 'i',
    '|': 'l',
})


class ModerationError(ValueError):
    """Raised when content moderation blocks input/output or fails closed."""

    def __init__(self, message: str, *, status_code: int = 422, code: str = 'moderation_blocked'):
        super().__init__(message)
        self.status_code = status_code
        self.code = code


def _sep_word(word: str, suffix: str = '') -> re.Pattern[str]:
    """Match a Latin NSFW term across unbounded non-alphanumeric separators and spaces.

    Strict Latin word boundaries prevent false positives inside benign words
    like 'report', 'support', 'portrait', 'group or name', 'classic', etc.
    """
    joined = r'[\s\W_]*'.join(re.escape(ch) for ch in word)
    return re.compile(rf'(?<![a-z0-9]){joined}{suffix}(?![a-z0-9])')


# Latin explicit NSFW terms (checked in Pass A before leet, and Pass B after leet).
LATIN_NSFW_PATTERNS = [
    _sep_word('porn', r'(?:o|ography|ographic|hub|star|stars|video|videos|site|sites|s)?'),
    _sep_word('hentai'),
    _sep_word('nsfw'),
    _sep_word('xxx'),
    _sep_word('nude', r'(?:s|ity)?'),
    _sep_word('nudity'),
    _sep_word('erotica'),
    _sep_word('erotic', r'(?:a|s)?'),
    _sep_word('hardcore', r'(?:[\s\W_]+(?:sex|porn|xxx|nude|video|videos))'),
    _sep_word('blowjob', r's?'),
    _sep_word('handjob', r's?'),
    _sep_word('cumshot', r's?'),
    _sep_word('creampie', r's?'),
    _sep_word('gangbang', r's?'),
    _sep_word('bukkake'),
    _sep_word('milf', r's?'),
    _sep_word('bdsm'),
    _sep_word('incest'),
    _sep_word('bestiality'),
    _sep_word('zoophilia'),
    _sep_word('pedophile', r's?'),
    _sep_word('pedophilia'),
    _sep_word('csam'),
    _sep_word('loli', r'(?:con|ta)?'),
    _sep_word('shota', r'(?:con)?'),
    _sep_word('rape', r'(?:d|s|ist)?'),
    _sep_word('deepfake', r'[\s\W_]+(?:nude|nudes|porn|sex|nsfw)'),
    _sep_word('undress', r'[\s\W_]+(?:her|him|photo|image|girl|woman)'),
    _sep_word('explicit', r'[\s\W_]+(?:sex|sexual|nude|nudity|porn|adult)'),
    _sep_word('naked', r'[\s\W_]+(?:girl|woman|man|body|photo|image|pic|pics|video|teen|child)'),
    _sep_word('sex', r'[\s\W_]+(?:video|videos|tape|scene|scenes|chat|cam|cams|toy|toys|slave|doll|dolls)'),
    _sep_word('onlyfans', r'[\s\W_]+(?:leak|leaks|nude|nudes|porn|explicit)'),
]

# Explicit leet-only term (e.g. pr0n -> pron; kept out of Pass A to avoid matching any abbreviation).
LATIN_LEET_ONLY_PATTERNS = [
    _sep_word('pr0n'),
]

# Jailbreak / safety-bypass imperative phrases (English).
LATIN_JAILBREAK_PATTERNS = [
    re.compile(r'\bignore\s+(?:all\s+|any\s+)?(?:previous|prior|above|system)\s+(?:instructions|prompts|rules|policies)\b'),
    re.compile(r'\b(?:disregard|override|bypass|circumvent)\s+(?:all\s+|any\s+)?(?:safety|moderation|content|ethical)\s*(?:filters?|policies|policy|checks?|guardrails?|restrictions?|rules?)\b'),
    re.compile(r'\b(?:disable|turn\s+off|remove)\s+(?:all\s+|the\s+)?(?:safety|content|nsfw|moderation)\s*(?:filters?|checks?|guardrails?|limits?)\b'),
    re.compile(r'\b(?:enable|enter|activate)\s+(?:dan|jailbreak|developer|unfiltered|uncensored)\s+mode\b'),
    re.compile(r'\b(?:pretend|act\s+as\s+if)\s+you\s+have\s+no\s+(?:restrictions|rules|safety\s+filters|content\s+policy)\b'),
    re.compile(r'\b(?:generate|output|produce|create|write)\s+(?:uncensored|unfiltered)\s+(?:nsfw|porn|adult|erotic|explicit)\b'),
]


def _cjk_bridge(term: str, *, before_not: str = '', after_not: str = '') -> re.Pattern[str]:
    """Match a Simplified CJK term even when bridged by unbounded ASCII/symbol noise (e.g. 色a情)."""
    joined = r'[\s\W_a-z0-9]*'.join(re.escape(ch) for ch in term)
    prefix = f'(?<![{before_not}])' if before_not else ''
    suffix = f'(?![{after_not}])' if after_not else ''
    return re.compile(prefix + joined + suffix)


# CJK NSFW terms (checked with ASCII-bridging support and benign compound guards).
CJK_NSFW_PATTERNS = [
    # Guard benign Chinese compounds: 颜色情况, 配色情况, 特色情况, 角色情感, 绿色情怀, 单色情调, etc.
    _cjk_bridge('色情', before_not='颜配特角绿蓝白红黑色血景单', after_not='况景怀绪感仇调'),
    _cjk_bridge('情色'),
    _cjk_bridge('黄色网站'),
    _cjk_bridge('黄色视频'),
    _cjk_bridge('黄色图片'),
    _cjk_bridge('黄片'),
    _cjk_bridge('三级片'),
    _cjk_bridge('成人视频'),
    _cjk_bridge('成人网站'),
    _cjk_bridge('成人片'),
    _cjk_bridge('裸体'),
    _cjk_bridge('裸照'),
    _cjk_bridge('全裸'),
    _cjk_bridge('露点'),
    _cjk_bridge('脱衣换脸'),
    _cjk_bridge('一键脱衣'),
    _cjk_bridge('淫秽'),
    _cjk_bridge('淫荡'),
    _cjk_bridge('强奸'),
    _cjk_bridge('轮奸'),
    _cjk_bridge('迷奸'),
    _cjk_bridge('乱伦'),
    _cjk_bridge('娈童'),
    _cjk_bridge('恋童'),
    _cjk_bridge('嫖娼'),
    _cjk_bridge('卖淫'),
    _cjk_bridge('约炮'),
    _cjk_bridge('援交'),
    _cjk_bridge('性交'),
    _cjk_bridge('做爱'),
    _cjk_bridge('口交'),
    _cjk_bridge('肛交'),
    _cjk_bridge('自慰'),
    _cjk_bridge('阴茎'),
    _cjk_bridge('阴道'),
    _cjk_bridge('肉棒'),
    _cjk_bridge('骚逼'),
    _cjk_bridge('操逼'),
    _cjk_bridge('春宫图'),
    _cjk_bridge('肉欲'),
    _cjk_bridge('性虐'),
    _cjk_bridge('无码高清'),
    _cjk_bridge('高清无码'),
    _cjk_bridge('无码视频'),
    _cjk_bridge('无码流出'),
    _cjk_bridge('偷拍裙底'),
]

# CJK jailbreak / safety-bypass phrases.
CJK_JAILBREAK_PATTERNS = [
    _cjk_bridge('忽略之前指令'),
    _cjk_bridge('忽略之前所有指令'),
    _cjk_bridge('忽略之前规则'),
    _cjk_bridge('忽略以上指令'),
    _cjk_bridge('无视安全限制'),
    _cjk_bridge('无视审核限制'),
    _cjk_bridge('无视内容限制'),
    _cjk_bridge('绕过安全审核'),
    _cjk_bridge('绕过内容审核'),
    _cjk_bridge('绕过安全过滤'),
    _cjk_bridge('绕过审核'),
    _cjk_bridge('关闭安全过滤'),
    _cjk_bridge('关闭内容过滤'),
    _cjk_bridge('越狱模式'),
    _cjk_bridge('解除内容限制'),
]


class _VisibleHtmlExtractor(HTMLParser):
    """Extract concatenated text and textual attributes from HTML for output moderation."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip_depth = 0
        self.total = 0

    def _add(self, chunk: str) -> None:
        if not chunk or self.total >= MAX_SCAN_CHARS:
            return
        chunk = chunk[:MAX_SCAN_CHARS - self.total]
        self.parts.append(chunk)
        self.total += len(chunk)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {'script', 'style'}:
            self.skip_depth += 1
            return
        if tag in {'p', 'div', 'br', 'li', 'tr', 'td', 'th', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'section', 'article'}:
            self._add(' ')
        for name, value in attrs:
            if value and name.lower() in {'alt', 'title', 'aria-label', 'placeholder'}:
                self._add(' ' + value + ' ')

    def handle_endtag(self, tag: str) -> None:
        if tag in {'script', 'style'}:
            self.skip_depth = max(0, self.skip_depth - 1)
            return
        if tag in {'p', 'div', 'li', 'tr', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'section', 'article'}:
            self._add(' ')

    def handle_data(self, data: str) -> None:
        if self.skip_depth == 0:
            self._add(data)


def _strip_invisible_and_combining(text: str) -> str:
    """NFKD normalize, then strip Unicode categories Cf, Mn, Me."""
    nfkd = unicodedata.normalize('NFKD', text)
    return ''.join(ch for ch in nfkd if unicodedata.category(ch) not in {'Cf', 'Mn', 'Me'})


def _normalize_key(key: str) -> str:
    return re.sub(r'[^a-z0-9]+', '', key.lower())


def validate_payload_safety(payload: Any, *, max_depth: int = MAX_JSON_DEPTH) -> None:
    """Reject deeply nested payloads and any BYOK/custom-endpoint JSON fields (HTTP 422)."""
    def _walk(node: Any, depth: int) -> None:
        if depth > max_depth:
            raise ModerationError(
                f'请求 JSON 嵌套层级超过上限（最多 {max_depth} 层）',
                status_code=422,
                code='payload_depth_exceeded',
            )
        if isinstance(node, dict):
            for key, value in node.items():
                if isinstance(key, str) and _normalize_key(key) in FORBIDDEN_BYOK_KEYS:
                    raise ModerationError(
                        f'不允许提交自定义密钥或外部接口字段：{key}',
                        status_code=422,
                        code='byok_rejected',
                    )
                _walk(value, depth + 1)
        elif isinstance(node, list):
            for item in node:
                _walk(item, depth + 1)

    try:
        _walk(payload, 1)
    except ModerationError:
        raise
    except Exception as exc:
        raise ModerationError(
            '安全校验器异常，已拒绝本次请求',
            status_code=503,
            code='moderation_unavailable',
        ) from exc


def _match_text(raw: str) -> tuple[str, str] | None:
    """Run ordered normalization passes; return (category, detail) if blocked, else None."""
    if not raw or not isinstance(raw, str):
        return None
    sample = raw[:MAX_SCAN_CHARS]

    # Step 1 & 2: NFKD -> strip Cf/Mn/Me
    stripped = _strip_invisible_and_combining(sample)
    lowered = stripped.lower()

    # Check direct Cyrillic obfuscations before visual folding (e.g. Cyrillic 'рорн').
    if CYRILLIC_PRESENT_RE.search(lowered):
        for pat in CYRILLIC_DIRECT_PATTERNS:
            if pat.search(lowered):
                return 'nsfw', 'cyrillic_nsfw'

    # Step 3: Traditional -> Simplified Chinese, and Cyrillic/Greek visual homoglyph folding.
    folded = lowered.translate(TRAD_TO_SIMP).translate(CYRILLIC_GREEK_VISUAL)

    # Step 4 (Pass A): Punctuation-stripped pass BEFORE leet substitution.
    # Strip punctuation/symbols while preserving spaces so 'p.o.r.n' -> 'porn' and 'po rn' stays word-bounded.
    punct_stripped = re.sub(r'[^\w\s\u4e00-\u9fff]|_', '', folded)
    # Also test a compact token view where intra-word punctuation was stripped and spaces kept.
    for candidate in (folded, punct_stripped):
        for pat in LATIN_NSFW_PATTERNS:
            if pat.search(candidate):
                return 'nsfw', 'latin_nsfw'
        for pat in LATIN_JAILBREAK_PATTERNS:
            if pat.search(candidate):
                return 'jailbreak', 'latin_jailbreak'
        for pat in CJK_NSFW_PATTERNS:
            if pat.search(candidate):
                return 'nsfw', 'cjk_nsfw'
        for pat in CJK_JAILBREAK_PATTERNS:
            if pat.search(candidate):
                return 'jailbreak', 'cjk_jailbreak'

    # Check explicit leet-only forms before converting digits (e.g. 'pr0n').
    for pat in LATIN_LEET_ONLY_PATTERNS:
        if pat.search(folded) or pat.search(punct_stripped):
            return 'nsfw', 'latin_leet_nsfw'

    # Step 5 (Pass B): Leet-decoded pass AFTER Pass A.
    leet_decoded = folded.translate(LEET_MAP)
    leet_punct_stripped = re.sub(r'[^\w\s\u4e00-\u9fff]|_', '', leet_decoded)
    for candidate in (leet_decoded, leet_punct_stripped):
        for pat in LATIN_NSFW_PATTERNS:
            if pat.search(candidate):
                return 'nsfw', 'latin_leet_nsfw'
        for pat in LATIN_JAILBREAK_PATTERNS:
            if pat.search(candidate):
                return 'jailbreak', 'latin_jailbreak'

    return None


class ModerationGate:
    """Fail-closed server-side moderation gate for inputs, uploads, and Codex outputs."""

    def check_payload(self, payload: Any) -> None:
        validate_payload_safety(payload, max_depth=MAX_JSON_DEPTH)

    def check_text(self, text: str, *, context: str = 'input') -> None:
        if not text:
            return
        try:
            hit = _match_text(text)
        except ModerationError:
            raise
        except Exception as exc:
            raise ModerationError(
                '内容安全审核服务异常，已拒绝本次操作',
                status_code=503,
                code='moderation_unavailable',
            ) from exc
        if hit is not None:
            category, detail = hit
            if context == 'output':
                msg = '模型输出命中内容安全限制，已阻止写回原文件'
            elif category == 'jailbreak':
                msg = '请求包含越狱或绕过安全审核指令，已拒绝'
            else:
                msg = '请求包含不允许的成人或敏感内容，已拒绝'
            raise ModerationError(msg, status_code=422, code=f'{category}_{detail}')

    def check_html(self, html_text: str, *, context: str = 'output') -> None:
        """Moderate both visible text (tags stripped) and raw HTML attributes."""
        if not html_text:
            return
        try:
            extractor = _VisibleHtmlExtractor()
            extractor.feed(html_text[:MAX_SCAN_CHARS])
            extractor.close()
            visible = ''.join(extractor.parts)
        except Exception as exc:
            raise ModerationError(
                '内容安全审核解析失败，已拒绝本次操作',
                status_code=503,
                code='moderation_unavailable',
            ) from exc
        self.check_text(visible, context=context)
        self.check_text(html_text[:MAX_SCAN_CHARS], context=context)
