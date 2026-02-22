-- Migration: Add psychological_profiles table for per-user character customization
-- Each user can customize psychological traits for each character

CREATE TABLE IF NOT EXISTS psychological_profiles (
    user_id INTEGER NOT NULL,
    character_id TEXT NOT NULL,
    archetype_id TEXT,
    empathy INTEGER DEFAULT 50,
    critical_thinking INTEGER DEFAULT 50,
    manipulativeness INTEGER DEFAULT 50,
    vulnerability INTEGER DEFAULT 50,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, character_id)
);

-- Index for faster lookups
CREATE INDEX IF NOT EXISTS idx_psychological_profiles_user 
ON psychological_profiles(user_id);

CREATE INDEX IF NOT EXISTS idx_psychological_profiles_character 
ON psychological_profiles(character_id);
