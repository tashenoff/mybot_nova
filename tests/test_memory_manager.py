import pytest
import asyncio
from unittest.mock import Mock, patch, AsyncMock
import logging
from ai_service_modules.memory_manager import MemoryManager, LRUCache
from models import ChatHistory
from ai_service_modules.memory_manager import db  # For patching

import pytest_asyncio

class TestLRUCache:
    def setup_method(self):
        self.lru = LRUCache(max_size=3)  # Small size for testing

    def test_set_and_get(self):
        """Test basic set and get, with move_to_end."""
        self.lru.set("key1", "value1")
        assert self.lru.get("key1") == "value1"
        assert len(self.lru.cache) == 1

        # Access again to move to end
        self.lru.get("key1")
        assert list(self.lru.cache.keys()) == ["key1"]  # Still only one

    def test_eviction(self):
        """Test eviction when exceeding max_size."""
        self.lru.set("key1", "value1")
        self.lru.set("key2", "value2")
        self.lru.set("key3", "value3")
        assert len(self.lru.cache) == 3

        # Add fourth to evict oldest (key1)
        self.lru.set("key4", "value4")
        assert len(self.lru.cache) == 3
        assert "key1" not in self.lru.cache
        assert self.lru.get("key2") == "value2"  # Not evicted if accessed, but here LRU evicts oldest unused

        # Now access key2 (move to end), add key5 -> evict key3
        self.lru.get("key2")
        self.lru.set("key5", "value5")
        assert len(self.lru.cache) == 3
        assert "key3" not in self.lru.cache
        assert "key2" in self.lru.cache  # Recently used

    def test_clear_full(self):
        """Test full clear."""
        self.lru.set("key1", "value1")
        self.lru.set("key2", "value2")
        self.lru.clear()
        assert len(self.lru.cache) == 0
        assert self.lru.get("key1") is None

    def test_clear_by_chat_id(self):
        """Test clear by chat_id prefix."""
        self.lru.set("123_char1", "value1")
        self.lru.set("123_char2", "value2")
        self.lru.set("456_char1", "value3")
        self.lru.clear(chat_id=123)
        assert len(self.lru.cache) == 1
        assert "456_char1" in self.lru.cache
        assert self.lru.get("123_char1") is None

class TestMemoryManagerLRUIntegration:
    def setup_method(self):
        self.mm = MemoryManager()
        self.mm.memory_cache.max_size = 2  # Small for test

    def test_get_or_create_memory_eviction(self):
        """Test that _get_or_create_memory uses LRU and evicts correctly."""
        # Create two memories
        mem1 = self.mm._get_or_create_memory(123, "char1", "AI1")
        mem2 = self.mm._get_or_create_memory(456, "char2", "AI2")
        assert len(self.mm.memory_cache.cache) == 2

        # Create third -> evict first (LRU: mem1 oldest)
        mem3 = self.mm._get_or_create_memory(789, "char3", "AI3")
        assert len(self.mm.memory_cache.cache) == 2
        assert self.mm.memory_cache.get(f"123_char1") is None
        assert self.mm._get_or_create_memory(123, "char1", "AI1") is not None  # Recreate

    def test_clear_old_caches_by_chat(self):
        """Test clear_old_caches integration."""
        self.mm.memory_cache.max_size = 5  # Temp allow 3 without eviction
        self.mm._get_or_create_memory(123, "char1", "AI")
        self.mm._get_or_create_memory(123, "char2", "AI")
        self.mm._get_or_create_memory(456, "char1", "AI")
        assert len(self.mm.memory_cache.cache) == 3

        self.mm.clear_old_caches(chat_id=123)
        assert len(self.mm.memory_cache.cache) == 1
        assert f"456_char1" in self.mm.memory_cache.cache
        self.mm.memory_cache.max_size = 2  # Restore

    def test_clear_old_caches_full(self):
        """Test full clear."""
        self.mm._get_or_create_memory(123, "char1", "AI")
        self.mm.clear_old_caches()
        assert len(self.mm.memory_cache.cache) == 0


class TestExtractUserName:
    """Tests for extract_user_name_from_memory method."""

    @pytest.fixture
    def memory_manager(self):
        mm = MemoryManager()
        mm.client = Mock()  # Set client for API
        return mm

    @pytest.fixture
    def chat_history(self):
        # Mock ChatHistory with no user_name
        ch = Mock(spec=ChatHistory)
        ch.user_name = None
        ch.active_character = {"id": "test_char", "name": "TestAI"}
        ch.memory_states = {}
        ch.chat_id = 123
        return ch

    @patch('ai_service_modules.memory_manager.db.get_chat_history')
    @patch('ai_service_modules.memory_manager.db.save_chat_history')
    def test_cached_name_returns_immediately(self, mock_save, mock_get_history, memory_manager, chat_history):
        """Test that cached name is returned without extraction."""
        cached_name = "John"
        chat_history.user_name = cached_name
        mock_get_history.return_value = chat_history

        result = asyncio.run(memory_manager.extract_user_name_from_memory(123, "test_char"))

        assert result == cached_name
        mock_get_history.assert_called_once()
        mock_save.assert_not_called()

    @pytest.mark.asyncio
    @patch('ai_service_modules.memory_manager.db.get_chat_history')
    @patch('ai_service_modules.memory_manager.db.save_chat_history')
    @patch.object(MemoryManager, '_make_api_request', new_callable=AsyncMock)
    async def test_regex_extracts_name(self, mock_api, mock_save, mock_get_history, memory_manager, chat_history):
        """Test regex fallback extracts name before API."""
        snippet = "Привет, я Иван"
        chat_history.memory_states["test_char"] = {
            "messages": [{"type": "human", "content": snippet}]
        }
        mock_get_history.return_value = chat_history

        result = await memory_manager.extract_user_name_from_memory(123, "test_char")
        await asyncio.sleep(6)

        assert result == "Иван"
        mock_save.assert_called_once()
        mock_api.assert_not_called()

    @pytest.mark.asyncio
    @patch('ai_service_modules.memory_manager.db.get_chat_history')
    @patch('ai_service_modules.memory_manager.db.save_chat_history')
    @patch.object(MemoryManager, '_make_api_request', new_callable=AsyncMock)
    async def test_api_extracts_when_regex_fails(self, mock_api, mock_save, mock_get_history, memory_manager, chat_history):
        """Test API fallback when regex doesn't match."""
        snippet = "Hi, my name is Alex"
        chat_history.memory_states["test_char"] = {
            "messages": [{"type": "human", "content": snippet}]
        }
        mock_get_history.return_value = chat_history
        mock_api.return_value = '{"name": "Alex", "confidence": true, "reason": "introduced"}'

        result = await memory_manager.extract_user_name_from_memory(123, "test_char")
        await asyncio.sleep(6)

        assert result == "Alex"
        mock_api.assert_called_once()
        mock_save.assert_called_once()

    @patch('ai_service_modules.memory_manager.db.get_chat_history')
    @patch('ai_service_modules.memory_manager.db.save_chat_history')
    @patch.object(MemoryManager, '_make_api_request', new_callable=AsyncMock)
    def test_no_name_extracted(self, mock_api, mock_save, mock_get_history, memory_manager, chat_history):
        """Test returns None when no name found by regex or API."""
        snippet = "Привет, как дела?"
        chat_history.memory_states["test_char"] = {
            "messages": [{"type": "human", "content": snippet}]
        }
        mock_get_history.return_value = chat_history
        mock_api.return_value = '{"name": null, "confidence": false, "reason": "no name"}'

        result = asyncio.run(memory_manager.extract_user_name_from_memory(123, "test_char"))

        assert result is None
        mock_api.assert_called_once()
        mock_save.assert_not_called()

    @patch('ai_service_modules.memory_manager.db.get_chat_history')
    def test_no_human_messages(self, mock_get_history, memory_manager, chat_history):
        """Test returns None if no human messages."""
        chat_history.memory_states["test_char"] = {
            "messages": [{"type": "ai", "content": "Hello"}]
        }
        mock_get_history.return_value = chat_history

        result = asyncio.run(memory_manager.extract_user_name_from_memory(123, "test_char"))

        assert result is None

    @patch('ai_service_modules.memory_manager.db.save_chat_history')
    @patch('ai_service_modules.memory_manager.db.get_chat_history')
    def test_error_handling(self, mock_get_history, mock_save, memory_manager, chat_history):
        """Test error logging and None return on exception."""
        mock_get_history.side_effect = Exception("DB error")
        result = asyncio.run(memory_manager.extract_user_name_from_memory(123, "test_char"))
        assert result is None


class TestDebouncedSave:
    """Tests for debounced save mechanism."""

    @pytest.fixture
    def memory_manager(self):
        mm = MemoryManager()
        mm.client = Mock()
        return mm

    @pytest.mark.asyncio
    @patch('ai_service_modules.memory_manager.db.save_chat_history')
    async def test_single_schedule_save(self, mock_save, memory_manager):
        """Test single schedule_save triggers one save after interval."""
        mock_save.return_value = None
        chat_history = ChatHistory(
            chat_id=123,
            messages=[],
            style="test",
            active_character={"id": "test", "name": "Test"},
            memory_states={}
        )
        await memory_manager.schedule_save(123, chat_history)
        # Wait longer than interval
        await asyncio.sleep(6)
        mock_save.assert_called_once_with(chat_history)
        assert 123 not in memory_manager.pending_histories

    @pytest.mark.asyncio
    @patch('ai_service_modules.memory_manager.db.save_chat_history')
    async def test_multiple_schedules_one_save(self, mock_save, memory_manager):
        """Test multiple schedules for same chat trigger one save."""
        mock_save.return_value = None
        chat_history = ChatHistory(
            chat_id=123,
            messages=[],
            style="test",
            active_character={"id": "test", "name": "Test"},
            memory_states={}
        )
        for _ in range(3):
            await memory_manager.schedule_save(123, chat_history)
        await asyncio.sleep(6)
        mock_save.assert_called_once_with(chat_history)

    @pytest.mark.asyncio
    @patch('ai_service_modules.memory_manager.db.save_chat_history')
    async def test_different_chats_multiple_saves(self, mock_save, memory_manager):
        """Test schedules for different chats trigger separate saves."""
        mock_save.return_value = None
        ch1 = ChatHistory(
            chat_id=123,
            messages=[],
            style="test",
            active_character={"id": "test", "name": "Test"},
            memory_states={}
        )
        ch2 = ChatHistory(
            chat_id=456,
            messages=[],
            style="test",
            active_character={"id": "test", "name": "Test"},
            memory_states={}
        )
        await memory_manager.schedule_save(123, ch1)
        await memory_manager.schedule_save(456, ch2)
        await asyncio.sleep(6)
        assert mock_save.call_count == 2
        mock_save.assert_any_call(ch1)
        mock_save.assert_any_call(ch2)

    @pytest.mark.asyncio
    @patch('ai_service_modules.memory_manager.db.save_chat_history')
    async def test_save_error_removes_from_pending(self, mock_save, memory_manager):
        """Test that error in save removes chat from pending."""
        mock_save.side_effect = Exception("Save error")
        chat_history = ChatHistory(
            chat_id=123,
            messages=[],
            style="test",
            active_character={"id": "test", "name": "Test"},
            memory_states={}
        )
        await memory_manager.schedule_save(123, chat_history)
        await asyncio.sleep(6)
        mock_save.assert_called_once()
        assert 123 not in memory_manager.pending_histories

    @patch('ai_service_modules.memory_manager.db.save_chat_history')
    async def test_single_schedule_save(self, mock_save, memory_manager):
        """Test single schedule_save triggers one save after interval."""
        mock_save.return_value = None
        chat_history = ChatHistory(
            chat_id=123,
            messages=[],
            style="test",
            active_character={"id": "test", "name": "Test"},
            memory_states={}
        )
        await memory_manager.schedule_save(123, chat_history)
        # Wait longer than interval
        await asyncio.sleep(6)
        mock_save.assert_called_once_with(chat_history)
        assert 123 not in memory_manager.pending_histories

    @patch('ai_service_modules.memory_manager.db.save_chat_history')
    async def test_multiple_schedules_one_save(self, mock_save, memory_manager):
        """Test multiple schedules for same chat trigger one save."""
        mock_save.return_value = None
        chat_history = ChatHistory(
            chat_id=123,
            messages=[],
            style="test",
            active_character={"id": "test", "name": "Test"},
            memory_states={}
        )
        for _ in range(3):
            await memory_manager.schedule_save(123, chat_history)
        await asyncio.sleep(6)
        mock_save.assert_called_once_with(chat_history)

    @patch('ai_service_modules.memory_manager.db.save_chat_history')
    async def test_different_chats_multiple_saves(self, mock_save, memory_manager):
        """Test schedules for different chats trigger separate saves."""
        mock_save.return_value = None
        ch1 = ChatHistory(
            chat_id=123,
            messages=[],
            style="test",
            active_character={"id": "test", "name": "Test"},
            memory_states={}
        )
        ch2 = ChatHistory(
            chat_id=456,
            messages=[],
            style="test",
            active_character={"id": "test", "name": "Test"},
            memory_states={}
        )
        await memory_manager.schedule_save(123, ch1)
        await memory_manager.schedule_save(456, ch2)
        await asyncio.sleep(6)
        assert mock_save.call_count == 2
        mock_save.assert_any_call(ch1)
        mock_save.assert_any_call(ch2)

    @patch('ai_service_modules.memory_manager.db.save_chat_history')
    async def test_save_error_removes_from_pending(self, mock_save, memory_manager):
        """Test that error in save removes chat from pending."""
        mock_save.side_effect = Exception("Save error")
        chat_history = ChatHistory(
            chat_id=123,
            messages=[],
            style="test",
            active_character={"id": "test", "name": "Test"},
            memory_states={}
        )
        await memory_manager.schedule_save(123, chat_history)
        await asyncio.sleep(6)
        mock_save.assert_called_once()
        assert 123 not in memory_manager.pending_histories
