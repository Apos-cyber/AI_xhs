"""AI改写爆款笔记 - 生成原创标题和文案"""
import json
import random
import sys
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8')

# 爆款标题模式分析
TITLE_PATTERNS = {
    "美妆": [
        "新手vs高手!不同{topic}叠涂思路",
        "{time}超详细！新手全妆跟练！万能{style}妆！",
        "{effect}！新手get{result}",
        "{emotion}！{topic}消失术",
        "女生一定要学会的淡妆！！",
        "坚持{topic}的意义……（新手{tutorial}教程）",
        "{degree}妆容技巧｜{step}步get{result}",
        "这算无效{topic}吗",
        "{effect}淡裸妆！日常妆容的神~",
        "高智感淡裸妆！{topic}的神~",
    ],
    "美食": [
        "{price}块钱就能搞定的家常菜！！再也不用吃外卖了",
        "{effect}！天冷来一碗暖身暖胃！",
        "花费{price}｜大学生挑战{challenge}第{n}顿",
        "{topic}严选❗TOP{n}{type}🔥跟着做准没错✨",
        "{emotion}！{n}道{topic}做法",
        "{effect}！{n}个{garden}强推的{topic}店铺",
        "本地人才知道的{topic}合集…好吃无广！！",
        "这玩意谁发明的啊……真的巨好吃！！",
        "把生活过成{topic}杂志|{n}宫格治愈系{type}菜单",
        "{location}土著认证👍从小吃到大的老牌{type}",
    ],
    "穿搭": [
        "{age}叔叔｜{n}套男生穿搭学会{color}搭{color2}",
        "早春就让男朋友这样穿，{feeling}感满满",
        "当你自以为穿的很帅回{hometown}时",
        "收藏！最适合普通人的实用叠穿技巧在此！",
        "可以矮，但是不能不会穿！",
        "小个子男生夏天该怎么穿才能显高变帅呢❓",
        "男生怎么判断自己适合什么风格？",
        "{feeling}感{topic}✨我的{n}种{tips}总结~",
        "男生夏季一周穿搭合集",
        "当你穿成Allblack回公司上班时...",
    ]
}

# 关键词替换库
KEYWORD_LIB = {
    "美妆": {
        "topic": ["腮红", "眼妆", "底妆", "高光", "修容", "眉妆", "唇妆"],
        "effect": ["汤鲜味美", "嫩滑", "通透", "持久", "自然", "清透", "水光"],
        "result": ["妈生感", "通透感", "精致感", "自然感", "高级感", "氛围感"],
        "tutorial": ["腮红", "眼影", "修容", "遮瑕"],
        "emotion": ["清冷且明艳", "明媚且自由", "慵懒", "高级", "清透"],
        "degree": ["高智感", "清冷感", "纯欲感", "网感", "韩感", "氛围感"],
        "step": ["3步", "5步", "3分钟", "5分钟"],
        "time": ["8min", "5min", "10min", "3min"],
        "style": ["甜妹", "纯欲", "韩系", "清冷", "欧美"],
    },
    "美食": {
        "price": ["5", "8", "10", "15", "20", "5.5", "6.6"],
        "effect": ["汤鲜味美", "香辣过瘾", "鲜嫩多汁", "软糯入味", "酥脆可口"],
        "challenge": ["十块钱做饭", "低成本", "省钱"],
        "type": ["家常菜", "早餐", "快手菜", "下饭菜", "甜品"],
        "topic": ["家常菜", "早餐", "快手菜", "美食", "甜品"],
        "garden": ["本地人", "老饕", "吃货"],
        "n": ["5", "8", "10", "12", "16", "21"],
        "location": ["深圳", "广州", "惠州", "成都", "重庆", "上海", "北京"],
        "emotion": ["轻松拿捏", "巨好吃", "绝绝子"],
    },
    "穿搭": {
        "age": ["20+", "25+", "30+", "35+", "40+"],
        "feeling": ["少年感", "高级感", "氛围感", "精致感", "Cleanfit", "韩系", "美式复古"],
        "color": ["蓝色", "绿色", "卡其色", "黑色", "白色", "美拉德", "美式复古"],
        "color2": ["卡其色", "深蓝", "黑色", "白色", "棕色"],
        "topic": ["妆容", "穿搭", "EYE", "眼妆", "腮红"],
        "tips": ["妆容", "穿搭", "风格", "单品"],
        "hometown": ["农村", "老家", "村里", "学校", "公司"],
        "n": ["3", "4", "5", "6", "7", "8", "40"],
    }
}

# 爆款文案模板
CONTENT_TEMPLATES = {
    "美妆": [
        "今天分享一个新手也能轻松上手的妆容技巧✨\n\n核心要点：\n1. 底妆要轻薄透亮\n2. 眼妆要自然有神\n3. 腮红要少量多次\n\n跟着做准没错！\n\n#新手化妆 #日常妆容 #美妆教程",
        "终于找到适合自己的妆容风格了！\n\n以前总觉得化妆很难，后来发现只要掌握几个要点就能轻松上手：\n• 底妆服帖是关键\n• 眼妆不要太重\n• 腮红是灵魂\n\n新手建议从淡妆开始练习~\n\n#化妆技巧 #新手教程 #日常美妆",
        "日常通勤妆容分享 | 5分钟出门必备\n\n步骤：\n1️⃣ 保湿打底\n2️⃣ 轻薄底妆\n3️⃣ 自然眉形\n4️⃣ 淡淡腮红\n\n五分钟搞定，清新又自然~\n\n#日常妆容 #快速化妆 #通勤妆容",
    ],
    "美食": [
        "不到10块钱的快手家常菜！再也不用点外卖了😋\n\n食材简单常见，做法简单，巨下饭！\n\n成本不到10块，但味道绝绝子~\n\n答应我一定要试试！\n\n#家常菜 #快手菜 #省钱做饭 #美食教程",
        "今天吃什么？分享一道简单又好吃的家常菜\n\n成本：5块钱\n时间：10分钟\n难度：⭐\n\n重点是要控制火候，大火快炒是关键~\n\n学会了再也不用叫外卖了！\n\n#美食 #家常菜 #快手菜 #省钱",
        "发现一个巨好吃的做法！香到邻居来敲门的那种~\n\n食材简单，调料常见，但味道绝了！\n\n关键是火候和调味的搭配~\n\n新手也能零失败！\n\n#美食教程 #家常菜 #下饭菜",
    ],
    "穿搭": [
        "男生穿搭干货 | 学会这个技巧就够了\n\n核心观点：\n• 合身最重要\n• 颜色搭配要协调\n• 细节决定质感\n\n不管什么身材都能穿出高级感~\n\n#男生穿搭 #穿搭技巧 #时尚干货",
        "换季不知道怎么穿？给你几个搭配思路\n\n1. 基础款+设计感单品\n2. 同色系搭配更高级\n3. 配饰是灵魂\n\n简单实用，直接抄作业！\n\n#穿搭分享 #换季搭配 #时尚",
        "小个子显高穿搭 | 细节决定一切\n\n重点：\n• 上短下长\n• 腰线提升\n• 适当露肤\n\n学会了视觉增高5cm~\n\n#小个子穿搭 #显高 #穿搭技巧",
    ]
}

def generate_title(category: str) -> str:
    """根据类别生成原创标题"""
    templates = TITLE_PATTERNS.get(category, TITLE_PATTERNS["美妆"])
    template = random.choice(templates)

    keywords = KEYWORD_LIB.get(category, KEYWORD_LIB["美妆"])

    result = template
    for key, values in keywords.items():
        placeholder = "{" + key + "}"
        if placeholder in result:
            result = result.replace(placeholder, random.choice(values))

    return result

def generate_content(category: str) -> str:
    """根据类别生成原创文案"""
    templates = CONTENT_TEMPLATES.get(category, CONTENT_TEMPLATES["美妆"])
    return random.choice(templates)

def rewrite_batch(category: str, count: int = 5) -> list:
    """批量生成改写内容"""
    results = []
    for i in range(count):
        result = {
            "index": i + 1,
            "category": category,
            "title": generate_title(category),
            "content": generate_content(category),
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        results.append(result)
    return results

def main():
    print("=" * 60)
    print("AI改写爆款笔记 - 生成原创内容")
    print("=" * 60)

    # 读取爬取的数据
    with open("crawl_data/stealth_v2_final.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    notes = data.get("notes", [])
    print(f"\n已加载 {len(notes)} 篇爆款笔记")

    # 按类别统计
    categories = {}
    for note in notes:
        cat = note.get("keyword", "其他")
        categories[cat] = categories.get(cat, 0) + 1

    print("\n类别分布:")
    for cat, count in categories.items():
        print(f"  {cat}: {count} 篇")

    # 选择要生成的类别
    print("\n" + "=" * 60)
    print("生成原创内容")
    print("=" * 60)

    all_results = []

    for category in ["美妆", "美食", "穿搭"]:
        print(f"\n【{category}】生成5篇:")
        results = rewrite_batch(category, 5)
        all_results.extend(results)

        for r in results:
            print(f"\n  标题: {r['title']}")
            print(f"  文案: {r['content'][:50]}...")

    # 保存结果
    output_file = f"ai_rewritten_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump({"count": len(all_results), "results": all_results}, f, ensure_ascii=False, indent=2)

    print(f"\n" + "=" * 60)
    print(f"已保存到: {output_file}")
    print("=" * 60)

    # 也打印出来方便查看
    print("\n【全部生成结果】\n")
    for r in all_results:
        print(f"{r['index']}. 【{r['category']}】")
        print(f"   标题: {r['title']}")
        print(f"   文案: {r['content']}")
        print()

if __name__ == "__main__":
    main()
