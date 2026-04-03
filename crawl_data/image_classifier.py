"""抓包图片分类整理"""
import os
import json

# 图片分类结果
IMAGE_CATEGORIES = {
    "对比_成长": [
        {
            "images": [
                "crawl_data/images/685986c200000000100132b7.jpg",  # 听劝第1天vs第5天
                "crawl_data/images/68821fea0000000010027030.jpg",  # 摆脱廉价感
                "crawl_data/images/67ea850c000000001a006281.jpg",  # Cleanfit迷之自信
            ],
            "title": "听劝改造5天变化记录",
            "content": """听劝第1天 vs 第5天

第1天：眼镜+紧身灰T+局促表情
第5天：摘掉眼镜+白T垂落+自信笑容

听进去的建议：
▪️ 换掉紧身内搭
▪️ 摘掉眼镜更有少年感
▪️ 放松姿态，不要局促

原来变帅真的不难！网友的建议太管用了

你们觉得我第5天对比第1天有变化吗？

#听劝 #改造 #男生穿搭 #变帅 #前后对比"""
        },
        {
            "images": [
                "crawl_data/images/68355c65000000000c03b803.jpg",  # OOTD上短下长
                "crawl_data/images/684c07e0000000000f0334c8.jpg",  # 鲜花少年
            ],
            "title": "从廉价感到现在只做了三步",
            "content": """摆脱廉价感只需3步：

1️⃣ 换掉皱巴巴的T恤
质感比款式更重要

2️⃣ 注意裤子长度
九分裤+露出脚踝最显高

3️⃣ 换双干净的鞋子
小白鞋或帆布鞋即可

底层逻辑：
▪️ 颜色不超3个
▪️ 宽松比紧身更高级
▪️ 配饰画龙点睛

#穿搭 #摆脱廉价感 #男生改造 #OOTD"""
        }
    ],
    "故事_生活": [
        {
            "images": [
                "crawl_data/images/68794eca000000001202c421.jpg",  # 情侣合影
            ],
            "title": "在广州塔下和她的第一张合照",
            "content": """在广州塔下完成人生大事之一：
和她的第一张正式合照

从学生时代到现在
终于在这座城市站稳脚跟

愿所有努力的人都能找到属于自己的幸福

#广州塔 #情侣 #恋爱 #成长 #都市生活"""
        },
        {
            "images": [
                "crawl_data/images/684c07e0000000000f0334c8.jpg",  # 鲜花少年
            ],
            "title": "夏天就是要自由地活着",
            "content": """初夏的街头
和好天气撞个满怀

穿最喜欢的衣服
见最想见的人

日子就该这样过
不被定义，只做自己

这个夏天你准备好了吗？

#初夏 #少年感 #穿搭 #生活碎片"""
        }
    ],
    "单品_穿搭": [
        {
            "images": [
                "crawl_data/images/69bfe0ad00000000220013a9.jpg",  # 十类穿搭单品
            ],
            "title": "今夏最实用的10类穿搭单品",
            "content": """夏日高频穿搭单品清单：

1️⃣ 条纹衬衫
2️⃣ 白色T恤
3️⃣ 灰色印花T恤
4️⃣ 编织托特包
5️⃣ 工装短裤
6️⃣ 白色裤子

穿搭公式：
衬衫+短裤=慵懒男友风
白T+工装裤=简约帅气

收藏起来给男朋友看！

#男士穿搭 #夏日穿搭 #穿搭灵感"""
        }
    ]
}


def create_classified_folders():
    """创建分类目录并复制图片"""
    base_dir = "crawl_data/classified"
    os.makedirs(base_dir, exist_ok=True)

    for category, items in IMAGE_CATEGORIES.items():
        category_dir = os.path.join(base_dir, category)
        os.makedirs(category_dir, exist_ok=True)

        for i, item in enumerate(items):
            item_dir = os.path.join(category_dir, f"item_{i+1}")
            os.makedirs(item_dir, exist_ok=True)

            # 复制图片
            from shutil import copy2
            for j, img_path in enumerate(item["images"]):
                if os.path.exists(img_path):
                    ext = os.path.splitext(img_path)[1]
                    dest = os.path.join(item_dir, f"img_{j+1}{ext}")
                    copy2(img_path, dest)

            # 保存文案
            with open(os.path.join(item_dir, "content.txt"), "w", encoding="utf-8") as f:
                f.write(f"标题：{item['title']}\n\n")
                f.write(f"正文：\n{item['content']}")

    print(f"分类完成！共 {len(IMAGE_CATEGORIES)} 个分类")


if __name__ == "__main__":
    create_classified_folders()
