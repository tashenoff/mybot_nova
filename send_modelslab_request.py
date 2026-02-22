import requests
import json

# URL API
url = "https://modelslab.com/api/v6/images/text2img"

# Данные запроса
data = {
    "key": "dTQJvdYQ39MGukZ9ZaBH6Qgf0gzqSj6kCGjVhVcc0IwhxRRRWf3wFtXXw0fM",  # ВСТАВЬТЕ ВАШ API КЛЮЧ ЗДЕСЬ
    "model_id": "fluxdev",
    "prompt": " young woman, gamer and streamer, confident and provocative, black with neon green streaks hair, deep blue eyes, black or charcoal gray with subtle neon trim accents A cozy oversized gaming t-shirt paired with soft sleep shorts. The t-shirt has a loose, relaxed fit, short sleeves, and a round neckline. The fabric looks soft and breathable, made of cotton. The matching sleep shorts are lightweight, mid-thigh length, with an elastic waistband and drawstring, made of soft cotton jersey. Styled flat lay on a neutral background, soft studio lighting, minimal aesthetic, lifestyle fashion product photo., messy hair with neon green streaks, simple wireless headphones, energy drink cup on desk, A girl with neon green streaks in her messy hair sits in a gaming chair, wearing an oversized black t-shirt with neon trim. She holds a cup of energy drink, soft morning light from the window illuminates the cozy room with gaming peripherals on the desk., The art style is authentic anime, small areolas, subtle nipples, natural breasts, gaming aesthetic, vibrant, stylized smooth shading, soft skin, anime vibrant colors, aidmaNSFWunlock",
    "negative_prompt": "overly realistic, photorealistic, skin pores, censored, mosaic, blurry genital, smooth crotch, patch,(bad hands:1.3), (extra fingers:1.3), (fused fingers:1.3), poorly drawn, bad anatomy, deformed, error, text, watermark, signature",
    "panorama": None,
    "self_attention": None,
    "width": 1024,
    "height": 1024,
    "samples": 1,
    "upscale": None,
    "safety_checker": None,
    "clip_skip": None,
    "free_u": None,
    "instant_response": None,
    "steps": 20,
    "use_karras_sigmas": True,
    "algorithm_type": None,
    "safety_checker_type": None,
    "tomesd": None,
    "seed": None,
    "webhook": None,
    "track_id": None,
    "scheduler": "EulerAncestralDiscreteScheduler",
    "base64": "no",
    "temp": None,
    "ip_adapter_id": None,
    "ip_adapter_scale": None,
    "ip_adapter_image": None,
    "vae": None,
    "enhance_style": None,
    "enhance_prompt": False,
    "highres_fix": None,
    "watermark": "no",
    "guidance_scale": 5,
    "lora": "outlined-vibrant-anime-flux-lora-style-v2-0,pony-nsfw-style-flux",
    "lora_strength": "0.9,0.9"
}

# Заголовки
headers = {
    "Content-Type": "application/json"
}

print("Отправка запроса к ModelsLab API...")
print(f"URL: {url}")
print("-" * 50)

try:
    # Отправка POST запроса
    response = requests.post(url, json=data, headers=headers)
    
    print(f"Статус код: {response.status_code}")
    print("-" * 50)
    
    # Вывод ответа
    if response.status_code == 200:
        print("Успешный ответ:")
        print(json.dumps(response.json(), indent=2, ensure_ascii=False))
    else:
        print("Ошибка:")
        print(response.text)
        
except requests.exceptions.RequestException as e:
    print(f"Ошибка при отправке запроса: {e}")
