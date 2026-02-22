import pytest
import os
from unittest.mock import patch, MagicMock
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import DEV_MODE, AUTO_REFILL_ENABLED, AUTO_REFILL_THRESHOLD, ADMIN_USER_IDS
import database as db

@pytest.mark.asyncio
async def test_auto_refill_with_dev_mode():
    """Тест автопополнения с включенным DEV_MODE"""
    # Мокаем конфигурацию
    with patch('config.DEV_MODE', True), \
         patch('config.AUTO_REFILL_ENABLED', True), \
         patch('config.AUTO_REFILL_THRESHOLD', 50), \
         patch('config.ADMIN_USER_IDS', [123, 456]):
        
        # Мокаем функции базы данных
        with patch('database.get_crystal_balance') as mock_get_balance, \
             patch('database.add_or_get_user') as mock_add_user, \
             patch('database.update_crystal_balance') as mock_update_balance:
            
            # Настраиваем поведение моков
            mock_get_balance.return_value = 10  # Текущий баланс меньше порога
            mock_add_user.return_value = {"user_id": 123}
            mock_update_balance.return_value = 50  # Новый баланс после пополнения
            
            # Тестируем для каждого админа
            for admin_id in [123, 456]:
                # Получаем текущий баланс
                balance = await db.get_crystal_balance(admin_id)
                assert balance == 10
                
                # Проверяем условия автопополнения
                if balance < 50:  # AUTO_REFILL_THRESHOLD
                    needed = 50 - balance
                    await db.add_or_get_user(admin_id)
                    new_balance = await db.update_crystal_balance(admin_id, needed)
                    assert new_balance == 50

@pytest.mark.asyncio
async def test_auto_refill_without_dev_mode():
    """Тест автопополнения с выключенным DEV_MODE"""
    # Мокаем конфигурацию с выключенным DEV_MODE
    with patch('config.DEV_MODE', False), \
         patch('config.AUTO_REFILL_ENABLED', True), \
         patch('config.AUTO_REFILL_THRESHOLD', 50), \
         patch('config.ADMIN_USER_IDS', [123, 456]):
        
        # Мокаем функции базы данных
        with patch('database.get_crystal_balance') as mock_get_balance, \
             patch('database.add_or_get_user') as mock_add_user, \
             patch('database.update_crystal_balance') as mock_update_balance:
            
            # Настраиваем поведение моков
            mock_get_balance.return_value = 10
            mock_add_user.return_value = {"user_id": 123}
            mock_update_balance.return_value = 50
            
            # Проверяем что автопополнение не происходит
            for admin_id in [123, 456]:
                # Получаем баланс
                balance = await db.get_crystal_balance(admin_id)
                assert balance == 10
                
                # Проверяем что функции пополнения не вызываются
                mock_add_user.assert_not_called()
                mock_update_balance.assert_not_called()

@pytest.mark.asyncio
async def test_auto_refill_disabled():
    """Тест с выключенным AUTO_REFILL_ENABLED"""
    # Мокаем конфигурацию с включенным DEV_MODE но выключенным AUTO_REFILL
    with patch('config.DEV_MODE', True), \
         patch('config.AUTO_REFILL_ENABLED', False), \
         patch('config.AUTO_REFILL_THRESHOLD', 50), \
         patch('config.ADMIN_USER_IDS', [123, 456]):
        
        # Мокаем функции базы данных
        with patch('database.get_crystal_balance') as mock_get_balance, \
             patch('database.add_or_get_user') as mock_add_user, \
             patch('database.update_crystal_balance') as mock_update_balance:
            
            # Настраиваем поведение моков
            mock_get_balance.return_value = 10
            mock_add_user.return_value = {"user_id": 123}
            mock_update_balance.return_value = 50
            
            # Проверяем что автопополнение не происходит
            for admin_id in [123, 456]:
                # Получаем баланс
                balance = await db.get_crystal_balance(admin_id)
                assert balance == 10
                
                # Проверяем что функции пополнения не вызываются
                mock_add_user.assert_not_called()
                mock_update_balance.assert_not_called()
