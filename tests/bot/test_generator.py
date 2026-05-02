from bot.generator import Generator


class DummyProvider:
    def __init__(self, responses):
        self.responses = list(responses)

    def generate_json(self, *args, **kwargs):
        return self.responses.pop(0)


def test_generator_loads_guides_and_returns_valid_package(monkeypatch):
    provider = DummyProvider(
        [
            {
                "title": "深圳这店别乱去",
                "content": "第一口真的有点惊到我\n\n环境不装，但味道很顶\n下次还会去。",
                "tags": ["深圳探店", "#美食", "#日常记录"],
                "image_prompts": ["店门口夜景", "食物近景", "室内氛围"],
            }
        ]
    )
    generator = Generator(config={}, provider=provider)

    monkeypatch.setattr(
        "bot.crawler.Crawler.get_cached_reference",
        lambda self, topic: [{"displayTitle": "参考标题", "imageUrl": "http://example.com/a.png"}],
    )

    result = generator.generate("深圳美食", ["1"])
    assert result["title"] == "深圳这店别乱去"
    assert len(result["tags"]) == 3
    assert result["tags"][0].startswith("#")
    assert result["style_check"]["passed"] is True
    assert result["ref_images"] == ["http://example.com/a.png"]


def test_generator_retries_when_first_result_invalid(monkeypatch):
    provider = DummyProvider(
        [
            {
                "title": "这个标题实在是太长了完全不符合要求",
                "content": "只有一段",
                "tags": ["标签1"],
                "image_prompts": ["一条"],
            },
            {
                "title": "别被这家骗了",
                "content": "第一眼以为很普通\n\n结果越吃越上头\n真的有点离谱。",
                "tags": ["#深圳", "#探店", "#吃饭"],
                "image_prompts": ["门头", "菜品特写", "室内环境"],
            },
        ]
    )
    generator = Generator(config={}, provider=provider)

    monkeypatch.setattr("bot.crawler.Crawler.get_cached_reference", lambda self, topic: [])

    result = generator.generate("深圳探店", [])
    assert result["title"] == "别被这家骗了"
    assert result["style_check"]["passed"] is True
