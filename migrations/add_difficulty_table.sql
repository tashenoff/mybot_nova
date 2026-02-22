-- Migration: Add user_character_difficulty table
-- Date: 2025-11-19
-- Description: Adds support for difficulty levels system

CREATE TABLE IF NOT EXISTS user_character_difficulty (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    character_id TEXT NOT NULL,
    difficulty_level TEXT NOT NULL DEFAULT 'normal',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, character_id)
);

-- Index for faster lookups
CREATE INDEX IF NOT EXISTS idx_user_character_difficulty 
ON user_character_difficulty(user_id, character_id);

-- Add some example data for testing (optional, can be removed)
-- INSERT INTO user_character_difficulty (user_id, character_id, difficulty_level)
-- VALUES (1, 'ayako_minami_character', 'hard');
