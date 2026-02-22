from prompt_producer import refine_image_prompt

def test_prompt_producer():
    test_cases = [
        # 1. Обычный промпт без позы
        ("a young woman, brown hair, blue eyes, casual dress, earrings", "No pose"),
        
        # 2. С позой "на коленях" (on knees, no ControlNet)
        ("a young woman, brown hair, blue eyes, on knees, casual dress", "Kneeling pose"),
        
        # 3. С back view "со спины" (removes frontal if any, no ControlNet)
        ("a young woman, brown hair, со спины, casual dress, cleavage", "Back view with frontal keyword"),
        
        # 4. С фронтальной анатомией + back view
        ("a young woman, грудь, со спины, casual dress", "Frontal in back view"),
        
        # 5. С doggystyle (full, with ControlNet, but focus on refined/promp)
        ("a young woman, brown hair, doggystyle, casual dress", "Doggystyle pose"),
    ]
    
    for prompt, description in test_cases:
        print(f"\n=== Test: {description} ===")
        print(f"Input prompt: {prompt}")
        result = refine_image_prompt(prompt)
        print(f"Output: {result}")
        print(f"  - refined_text_prompt: '{result.get('refined_text_prompt', 'N/A')}'")
        print(f"  - pose_prompt: '{result.get('pose_prompt', 'N/A')}'")
        print(f"  - negative_prompt_additions: {result.get('negative_prompt_additions', 'N/A')}")
        print(f"  - control_image: {result.get('control_image', 'N/A')}")
        print(f"  - negative_prompt_remove: {result.get('negative_prompt_remove', 'N/A')}")

if __name__ == "__main__":
    test_prompt_producer()
