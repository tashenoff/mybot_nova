-- Миграция для добавления таблицы user_world_roles
-- Эта таблица хранит выбранные пользователями роли для миров

-- Для PostgreSQL
CREATE TABLE IF NOT EXISTS user_world_roles (
    user_id BIGINT NOT NULL,
    world_id TEXT NOT NULL,
    role_id TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, world_id),
    FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE
);

-- Для SQLite (используется в локальной разработке)
-- CREATE TABLE IF NOT EXISTS user_world_roles (
--     user_id INTEGER NOT NULL,
--     world_id TEXT NOT NULL,
--     role_id TEXT NOT NULL,
--     created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
--     updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
--     PRIMARY KEY (user_id, world_id),
--     FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE
-- );

-- Индексы для оптимизации запросов
CREATE INDEX IF NOT EXISTS idx_user_world_roles_user_id ON user_world_roles(user_id);
CREATE INDEX IF NOT EXISTS idx_user_world_roles_world_id ON user_world_roles(world_id);
