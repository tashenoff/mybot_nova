-- Migration: Add micro achievements table
-- Created: 2025-11-23
-- Description: Создание таблицы для хранения разблокированных микро-достижений пользователей

-- Таблица микро-достижений пользователей
CREATE TABLE IF NOT EXISTS user_micro_achievements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    character_id TEXT NOT NULL,
    achievement_id TEXT NOT NULL,
    unlocked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    crystals_awarded INTEGER DEFAULT 0,
    UNIQUE(user_id, character_id, achievement_id),
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

-- Индексы для оптимизации запросов
CREATE INDEX IF NOT EXISTS idx_micro_achievements_user 
    ON user_micro_achievements(user_id);

CREATE INDEX IF NOT EXISTS idx_micro_achievements_character 
    ON user_micro_achievements(user_id, character_id);

CREATE INDEX IF NOT EXISTS idx_micro_achievements_achievement 
    ON user_micro_achievements(achievement_id);
