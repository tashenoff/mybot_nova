-- Создание таблицы для игровых сессий
CREATE TABLE IF NOT EXISTS game_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    game_id TEXT NOT NULL,
    game_data TEXT,  -- JSON с данными игры (например, код сейфа)
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, game_id)  -- Один пользователь = одна активная сессия на игру
);

-- Индекс для быстрого поиска по пользователю
CREATE INDEX IF NOT EXISTS idx_game_sessions_user ON game_sessions(user_id);

-- Индекс для поиска по игре
CREATE INDEX IF NOT EXISTS idx_game_sessions_game ON game_sessions(game_id);
