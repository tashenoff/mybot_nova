import asyncio
from aiohttp import web


async def logs_page_handler(request):
    return web.FileResponse('./logs.html')

async def websocket_handler(request):
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    log_file_path = 'chat.log' # Используем новый файл логов

    try:
        f = open(log_file_path, 'r', encoding='utf-8')
        # Сначала отправляем последние строки, если они есть
        lines = f.readlines()
        for line in lines[-100:]:
            await ws.send_str(line.strip())

        # Теперь следим за новыми строками
        while not ws.closed:
            line = await asyncio.to_thread(f.readline)
            if line:
                await ws.send_str(line.strip())
            await asyncio.sleep(0.1)

    except FileNotFoundError:
        await ws.send_str(f"ERROR: {log_file_path} not found. Make sure the bot is running and has processed messages.")
    except Exception as e:
        print(f"Error in websocket handler: {e}")
    finally:
        if 'f' in locals() and not f.closed:
            f.close()
        print("WebSocket connection closed.")
        await ws.close()
        
    return ws

async def main():
    # Убедимся, что файл логов существует, чтобы избежать FileNotFoundError
    with open('chat.log', 'a', encoding='utf-8') as f:
        pass
        
    app = web.Application()
    app.router.add_get("/logs", logs_page_handler)
    app.router.add_get("/ws/logs", websocket_handler)
    
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, 'localhost', 8080)
    
    print("Log server is running on http://localhost:8080/logs")
    await site.start()
    
    # Keep the server running indefinitely
    await asyncio.Event().wait()

if __name__ =='__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Log server stopped.")
