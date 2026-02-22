import asyncio
from image_service import AIImageService
from unittest.mock import Mock, AsyncMock, patch

async def test_refine_prompt_integration():
    service = AIImageService()
    
    # Mock character with template
    character = {
        "ai_image_generation_settings": {
            "enabled": True,
            "model_id": "test_model",
            "negative_prompt": "",
            "width": 512,
            "height": 512,
            "num_inference_steps": 20,
            "scheduler": "euler",
            "guidance": 7.5,
            "samples": 1,
            "seed": 42,
            "lora_strength": "1.0",
            "lora_model": "",
            "nsfw_lora_model": "",
            "enhance_prompt": "no"
        },
        "image_prompt_template": {
            "base_character": {
                "character": "a young woman",
                "hair_color": "brown",
                "eye_color": "blue",
                "clothing_type": "casual dress",
                "accessories": ["earrings"]
            },
            "style": "anime"
        }
    }
    
    # Test with pose keyword to trigger refine_image_prompt
    text_prompt = "doggystyle pose"  # This should trigger pose detection and back view
    lewdness_level = 0
    progress_callback = Mock()
    
    # Patch to avoid real API call
    with patch.object(service, 'client', new=AsyncMock()) as mock_client, \
         patch.object(service.controlnet_service, 'generate_image', new=AsyncMock(return_value=None)):
        
        # Mock response
        mock_response = AsyncMock()
        mock_response.raise_for_status = AsyncMock(return_value=None)
        mock_response.json = AsyncMock(return_value={"status": "success", "output": ["https://test.image"]})
        mock_client.post.return_value = mock_response
        
        # No patch for refine_image_prompt - let it run real
        result = await service.generate_image_from_text_prompt(character, text_prompt, lewdness_level, progress_callback)
    
    print("Integration test completed. Check console for refine_image_prompt results (pose detection, refined_prompt, control_image).")
    print(f"Final result: {result}")

if __name__ == "__main__":
    asyncio.run(test_refine_prompt_integration())
