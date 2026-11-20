"""Public merchant disclosures; no checkout, billing, or member data access."""
import json
import re
from pathlib import Path

PAGES = (
    ('pricing', '服務與價格', '/pricing'),
    ('contact', '客服與營運資訊', '/contact'),
    ('privacy', '隱私權政策', '/privacy'),
    ('terms', '會員服務條款', '/terms'),
    ('consumer', '消費者權益', '/consumer-rights'),
    ('refunds', '退款與取消流程', '/refunds'),
)


def load_profile(path=None):
    path = Path(path) if path else Path(__file__).with_name('merchant_profile.json')
    profile = json.loads(path.read_text(encoding='utf-8'))
    email = profile['support']['email']
    if email and not re.fullmatch(r'[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+', email):
        raise ValueError('客服 Email 格式不正確')
    phone = profile['support']['phone']
    if phone and not re.fullmatch(r'[+\d()\s#-]+', phone):
        raise ValueError('客服電話格式不正確')
    if profile['pricing']['currency'] != 'TWD':
        raise ValueError('售價必須以新台幣 TWD 揭露')
    for plan in profile['pricing']['plans']:
        if not isinstance(plan.get('name'), str) or not plan['name'].strip():
            raise ValueError('儲值方案需要名稱')
        if any(type(plan.get(k)) is not int or plan[k] <= 0 for k in ('price_twd', 'fruits')):
            raise ValueError('儲值方案金額與付費果實數必須是正整數')
    if profile['refunds']['policy'] not in ('pending', 'unused_paid_refundable'):
        raise ValueError('退款規則尚未支援')
    return profile


def missing_information(profile):
    fields = (
        ('business', 'name', '營運者名稱'),
        ('business', 'representative', '負責人'),
        ('business', 'address', '交易聯絡地址'),
        ('support', 'email', '客服 Email'),
        ('support', 'phone', '客服電話'),
        ('support', 'hours', '客服服務時段'),
        ('support', 'response_time', '客服回覆時間'),
        ('pricing', 'fruit_validity', '果實使用期限'),
        ('refunds', 'processing_time', '退款作業時間'),
    )
    missing = [label for group, key, label in fields if not profile[group].get(key)]
    if not profile['pricing']['plans']:
        missing.append('果實方案與新台幣售價')
    if profile['refunds']['policy'] == 'pending':
        missing.append('退款規則確認')
    return missing


def view_profile(profile):
    """Derive only safe link values; every visible field remains autoescaped."""
    plans = profile['pricing']['plans']
    unit_price = None
    if len(plans) == 1 and plans[0]['price_twd'] % plans[0]['fruits'] == 0:
        unit_price = plans[0]['price_twd'] // plans[0]['fruits']
    return {
        **profile,
        'unit_price': unit_price,
        'phone_link': re.sub(r'[^+\d]', '', profile['support']['phone'] or ''),
        'missing': missing_information(profile),
    }
