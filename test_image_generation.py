"""测试 MiniMax image-01 subject_reference 参数"""
import json
import sys
import os
import base64
import requests
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8')

API_KEY = "sk-cp-T4tTDdRkiRHg4A_qlSmV_fqH_3hzNjFhcMZo5FvkbxiKTsCLB3-vAMyAMK7Y9G-k5FpU0d1-P3-bGs9k_Y6bYfzCZqTtD88CVV6HBchUTyyDJvUwZQzYLck"
BASE_URL = "https://api.minimax.chat/v1"

def test_subject_reference_char(prompt, output_path=None):
    """测试 subject_reference 传文字描述"""
    url = f"{BASE_URL}/image_generation"

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }

    # subject_reference 传文字描述而不是 base64 图片
    payload = {
        "model": "image-01",
        "prompt": prompt,
        "subject_reference": [{
            "type": "character",  # 或者不传 type
            "reference": "一碗红烧肉，深红色，美味家常菜",
            "weight": 0.6
        }]
    }

    try:
        response = requests.post(url, headers=headers, json=payload, timeout=60)
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text[:500]}")

        if response.status_code == 200:
            data = response.json()
            image_url = None
            if "data" in data and "image_urls" in data["data"]:
                image_urls = data["data"]["image_urls"]
                if image_urls:
                    image_url = image_urls[0]

            if image_url:
                img_response = requests.get(image_url, timeout=30)
                if img_response.status_code == 200:
                    if output_path is None:
                        output_path = f"test_char_ref_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                    with open(output_path, 'wb') as f:
                        f.write(img_response.content)
                    print(f"✓ 已保存: {output_path}")
                    return output_path

        return None

    except Exception as e:
        print(f"异常: {e}")
        return None

def test_image_reference_base64(ref_image_path, prompt, output_path=None):
    """测试 subject_reference 传 base64 图片"""
    url = f"{BASE_URL}/image_generation"

    with open(ref_image_path, 'rb') as f:
        ref_b64 = base64.b64encode(f.read()).decode('utf-8')

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": "image-01",
        "prompt": prompt,
        "subject_reference": [{
            "reference_image": ref_b64,
            "weight": 0.6
        }]
    }

    try:
        response = requests.post(url, headers=headers, json=payload, timeout=60)
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text[:500]}")
        return response.json()

    except Exception as e:
        print(f"异常: {e}")
        return None

def test_simple_generation(prompt, output_path=None):
    """纯文字生图测试"""
    url = f"{BASE_URL}/image_generation"

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": "image-01",
        "prompt": prompt,
    }

    try:
        response = requests.post(url, headers=headers, json=payload, timeout=60)
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text[:800]}")

        if response.status_code == 200:
            data = response.json()
            image_url = None
            if data.get("data") and data["data"].get("image_urls"):
                image_urls = data["data"]["image_urls"]
                if image_urls:
                    image_url = image_urls[0]

            if image_url:
                img_response = requests.get(image_url, timeout=30)
                if img_response.status_code == 200:
                    if output_path is None:
                        output_path = f"test_simple_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                    with open(output_path, 'wb') as f:
                        f.write(img_response.content)
                    print(f"✓ 已保存: {output_path}")
                    return output_path
            else:
                print(f"  无图片URL，data={data.get('data')}")

        return None

    except Exception as e:
        print(f"异常: {e}")
        return None


if __name__ == "__main__":
    print("=" * 60)
    print("MiniMax image-01 subject_reference 测试")
    print("=" * 60)

    # 测试0: 纯文字生图（无 subject_reference）
    print("\n[测试0] 纯文字生图")
    test_simple_generation(
        "一碗红烧肉，深红色，美味家常菜，真实摄影风格",
        "test_simple.png"
    )

    # 测试1: 传文字描述到 subject_reference
    print("\n[测试1] subject_reference 传文字描述")
    test_subject_reference_char(
        "生成一张图片",
        "test_char_ref.png"
    )

    # 测试2: 传 base64 图片（确认错误信息）
    print("\n[测试2] subject_reference 传 base64 图片")
    import glob
    images = glob.glob("crawl_data/images_cache/*.jpg")[:1]
    if images:
        print(f"参考图片: {images[0]}")
        test_image_reference_base64(
            images[0],
            "生成类似风格的图片"
        )

    print("\n" + "=" * 60)