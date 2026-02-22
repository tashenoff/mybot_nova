import asyncio
import aiohttp
from aiohttp import web
from database import get_all_chats_summary, get_chat_history
from models import ChatMessage
from aiohttp.web import HTTPFound

async def root_handler(request):
    raise HTTPFound(location='/admin')

async def get_chats(request):
    """GET /api/chats - list of chat summaries"""
    try:
        summaries = await get_all_chats_summary()
        return web.json_response(summaries)
    except Exception as e:
        return web.json_response({'error': str(e)}, status=500)

async def get_chat(request):
    """GET /api/chats/{chat_id} - full chat history"""
    try:
        chat_id = int(request.match_info['chat_id'])
        history = await get_chat_history(chat_id, [])
        messages = [
            {
                'role': msg.role,
                'content': msg.content,
                'timestamp': msg.timestamp.isoformat() if msg.timestamp else None
            }
            for msg in history.messages
        ]
        active_character = history.active_character
        return web.json_response({
            'messages': messages,
            'active_character': active_character,
            'user_name': history.user_name
        })
    except ValueError:
        return web.json_response({'error': 'Invalid chat_id'}, status=400)
    except Exception as e:
        return web.json_response({'error': str(e)}, status=500)

async def admin_page(request):
    """GET /admin - serve HTML page"""
    try:
        with open('admin_chats.html', 'r', encoding='utf-8') as f:
            html = f.read()
        return web.Response(text=html, content_type='text/html', charset='utf-8')
    except FileNotFoundError:
        return web.Response(text="HTML file not found. Create admin_chats.html first.", content_type='text/html', status=404)

app = web.Application()
app.add_routes([
    web.get('/api/chats', get_chats),
    web.get('/api/chats/{chat_id}', get_chat),
    web.get('/', root_handler),
    web.get('/admin', admin_page)
])

if __name__ == '__main__':
    web.run_app(app, host='127.0.0.1', port=5000)
