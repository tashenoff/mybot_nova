import asyncio
from image_service import AIImageService
from unittest.mock import Mock, AsyncMock, patch

async def test_default_clothing():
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
    
    # Test with empty prompt (should add default clothing)
    text_prompt = ""
    lewdness_level = 0
    progress_callback = Mock()
    
    # Patch to avoid real API call; just print the processed prompt
    with patch.object(service, 'client', new=AsyncMock()) as mock_client, \
         patch.object(service.controlnet_service, 'generate_image', new=AsyncMock(return_value=None)):
        
        # Mock response for client.post
        mock_response = AsyncMock()
        mock_response.raise_for_status = AsyncMock(return_value=None)
        mock_response.json = AsyncMock(return_value={"status": "success", "output": ["https://test.image"]})
        mock_client.post.return_value = mock_response
        
        with patch('prompt_producer.refine_image_prompt', new=Mock(return_value={
            "refined_text_prompt": "refined prompt",
            "pose_prompt": "",
            "negative_prompt_additions": "",
            "negative_prompt_remove": [],
            "control_image": None
        })):
            result = await service.generate_image_from_text_prompt(character, text_prompt, lewdness_level, progress_callback)
    
    print("Test completed. Check logs for full_text_prompt and final_prompt.")
    print(f"Result: {result}")

if __name__ == "__main__":
    asyncio.run(test_default_clothing())
