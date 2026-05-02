import sys
sys.stdout.reconfigure(encoding='utf-8')
import yaml, requests, re
with open('config.yaml','r',encoding='utf-8') as f:
    c = yaml.safe_load(f)
ai = c.get('ai', {})
api_key = ai.get('api_key', '')
base_url = ai.get('base_url', '').rstrip('/')

def show_clean(text, label):
    print(f"\n{'='*50}")
    print(f"[{label}] 原始输出:")
    print(text[:500])
    print(f"\n[think块最后3行]:")
    blocks = re.findall(r'<think>(.*?)</think>', text, flags=re.DOTALL)
    if blocks:
        lines = [l.strip() for l in blocks[-1].split('\n') if l.strip()]
        for l in lines[-3:]:
            print(f"  {l[:100]}")
    # 各种提取策略的结果
    strategies = {}

    # 策略1: 找引号
    quoted = re.findall(r'"([^"]{3,20})"', text)
    cn_q = [q for q in quoted if any('\u4e00' <= ch <= '\u9fff' for ch in q)]
    strategies['引号(中文)'] = cn_q[-3:] if cn_q else []

    # 策略2: 》之后第一行
    idx = text.rfind('</think>')
    after = text[idx+4:].strip() if idx != -1 else ''
    strategies['>之后首行'] = after.split('\n')[0][:50] if after else ''

    # 策略3: think块末行
    if blocks:
        lb = blocks[-1]
        lines2 = [l.strip() for l in lb.split('\n') if l.strip() and any('\u4e00' <= ch <= '\u9fff' for ch in l)]
        strategies['think末行(中文)'] = lines2[-1][:50] if lines2 else ''

    print(f"\n提取策略结果:")
    for k, v in strategies.items():
        print(f"  {k}: {v}")

url = f'{base_url}/chat/completions'
headers = {'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'}

tests = [
    '生成一个小红书标题，关于深圳美食，10字以内',
    '写一段30字的正文，关于深圳美食',
    '用5个字形容深圳美食',
]
for t in tests:
    resp = requests.post(url, headers=headers,
        json={'model': 'minimax-m2.7-highspeed',
              'messages': [{'role':'user','content':t}],
              'max_tokens': 200}, timeout=30)
    content = resp.json().get('choices',[{}])[0].get('message',{}).get('content','')
    show_clean(content, t[:20])
