import json

from bot.image_understand import ImageUnderstander


class VisionProvider:
    vision_model = "gpt-5.4-mini"

    def __init__(self, payload=None, should_fail=False):
        self.payload = payload or {}
        self.should_fail = should_fail

    def analyze_image(self, *args, **kwargs):
        if self.should_fail:
            raise RuntimeError("boom")
        return json.dumps(self.payload, ensure_ascii=False)


def test_image_understand_normalizes_result():
    understander = ImageUnderstander(
        config={},
        provider=VisionProvider(
            {
                "summary": "画面清晰",
                "ocr_text": "测试文字",
                "style": "生活化室内场景",
                "match_score": "8",
                "quality_score": 9,
                "risk_flags": [],
                "suitable": True,
            }
        ),
    )

    result = understander.check_image_quality("dummy.png", "文案提示")
    assert result["summary"] == "画面清晰"
    assert result["match_score"] == 8
    assert result["quality_score"] == 9
    assert result["suitable"] is True


def test_image_understand_fallback_on_error():
    understander = ImageUnderstander(config={}, provider=VisionProvider(should_fail=True))
    result = understander.check_image_quality("dummy.png", "文案提示")
    assert result["suitable"] is False
    assert "analysis_failed" in result["risk_flags"]


def test_image_understand_parses_wrapped_json():
    class WrappedProvider(VisionProvider):
        def analyze_image(self, *args, **kwargs):
            payload = {
                "summary": "ok",
                "ocr_text": "",
                "style": "",
                "match_score": 7,
                "quality_score": 8,
                "risk_flags": [],
                "suitable": True,
            }
            return "前缀说明\n" + json.dumps(payload, ensure_ascii=False) + "\n后缀说明"

    understander = ImageUnderstander(config={}, provider=WrappedProvider())
    result = understander.check_image_quality("dummy.png", "文案提示")
    assert result["summary"] == "ok"
    assert result["suitable"] is True
