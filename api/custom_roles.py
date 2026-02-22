"""
API endpoints для управления кастомными ролями.
"""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
import logging

from custom_roles_system import get_custom_roles_manager
from custom_roles_system.custom_roles_ai_generator import get_role_ai_generator

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/custom-roles", tags=["custom_roles"])


# Pydantic модели для запросов/ответов
class CreateRoleRequest(BaseModel):
    """Запрос на создание роли"""
    user_id: int
    world_id: str
    name: str = Field(..., min_length=2, max_length=50)
    description: str = Field(..., min_length=10, max_length=500)
    user_name: Optional[str] = Field(None, min_length=2, max_length=50)
    emoji: Optional[str] = Field(None, max_length=10)
    tone: Optional[str] = Field(None, max_length=100)
    context_hints: Optional[str] = Field(None, max_length=200)


class UpdateRoleRequest(BaseModel):
    """Запрос на обновление роли"""
    name: Optional[str] = Field(None, min_length=2, max_length=50)
    description: Optional[str] = Field(None, min_length=10, max_length=500)
    user_name: Optional[str] = Field(None, min_length=2, max_length=50)
    emoji: Optional[str] = Field(None, max_length=10)
    tone: Optional[str] = Field(None, max_length=100)
    context_hints: Optional[str] = Field(None, max_length=200)


class RoleResponse(BaseModel):
    """Ответ с данными роли"""
    id: str
    user_id: int
    world_id: str
    name: str
    description: str
    user_name: Optional[str] = None
    emoji: Optional[str] = None
    tone: Optional[str] = None
    context_hints: Optional[str] = None
    is_active: bool
    created_at: str
    updated_at: str


class CreateRoleResponse(BaseModel):
    """Ответ на создание роли"""
    success: bool
    role_id: Optional[str] = None
    error: Optional[str] = None


class UpdateRoleResponse(BaseModel):
    """Ответ на обновление роли"""
    success: bool
    error: Optional[str] = None


class DeleteRoleResponse(BaseModel):
    """Ответ на удаление роли"""
    success: bool
    error: Optional[str] = None


class GenerateRoleDataRequest(BaseModel):
    """Запрос на генерацию данных роли через AI"""
    role_name: str = Field(..., min_length=2, max_length=50)
    world_id: Optional[str] = None
    world_name: Optional[str] = None
    language: Optional[str] = Field(default='ru', pattern='^(ru|en)$')


class GenerateRoleDataResponse(BaseModel):
    """Ответ с сгенерированными данными роли"""
    success: bool
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


# Endpoints

@router.post("/", response_model=CreateRoleResponse)
async def create_custom_role(request: CreateRoleRequest):
    """
    Создает новую кастомную роль.
    
    - **user_id**: ID пользователя
    - **world_id**: ID мира
    - **name**: Название роли (2-50 символов)
    - **description**: Описание роли (10-500 символов)
    - **emoji**: Эмодзи роли (опционально)
    - **tone**: Тон/стиль роли (опционально)
    - **context_hints**: Контекстные подсказки (опционально)
    """
    try:
        manager = get_custom_roles_manager()
        
        success, role_id, error = await manager.create_role(
            user_id=request.user_id,
            world_id=request.world_id,
            name=request.name,
            description=request.description,
            user_name=request.user_name,
            emoji=request.emoji,
            tone=request.tone,
            context_hints=request.context_hints
        )
        
        return CreateRoleResponse(
            success=success,
            role_id=role_id,
            error=error
        )
        
    except Exception as e:
        logger.error(f"Ошибка создания роли: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/user/{user_id}", response_model=List[RoleResponse])
async def get_user_custom_roles(
    user_id: int,
    world_id: Optional[str] = None
):
    """
    Получает список кастомных ролей пользователя.
    
    - **user_id**: ID пользователя
    - **world_id**: Фильтр по миру (опционально)
    """
    try:
        manager = get_custom_roles_manager()
        
        roles = await manager.get_user_roles(
            user_id=user_id,
            world_id=world_id
        )
        
        # Конвертируем в Pydantic модели
        return [
            RoleResponse(
                id=role['id'],
                user_id=role['user_id'],
                world_id=role['world_id'],
                name=role['name'],
                description=role['description'],
                user_name=role.get('user_name'),
                emoji=role.get('emoji'),
                tone=role.get('tone'),
                context_hints=role.get('context_hints'),
                is_active=role.get('is_active', True),
                created_at=str(role.get('created_at', '')),
                updated_at=str(role.get('updated_at', ''))
            )
            for role in roles
        ]
        
    except Exception as e:
        logger.error(f"Ошибка получения ролей: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{role_id}", response_model=RoleResponse)
async def get_custom_role(role_id: str):
    """
    Получает кастомную роль по ID.
    
    - **role_id**: ID роли
    """
    try:
        manager = get_custom_roles_manager()
        
        role = await manager.get_role(role_id)
        
        if not role:
            raise HTTPException(status_code=404, detail="Роль не найдена")
        
        return RoleResponse(
            id=role['id'],
            user_id=role['user_id'],
            world_id=role['world_id'],
            name=role['name'],
            description=role['description'],
            user_name=role.get('user_name'),
            emoji=role.get('emoji'),
            tone=role.get('tone'),
            context_hints=role.get('context_hints'),
            is_active=role.get('is_active', True),
            created_at=str(role.get('created_at', '')),
            updated_at=str(role.get('updated_at', ''))
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка получения роли {role_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/{role_id}", response_model=UpdateRoleResponse)
async def update_custom_role(role_id: str, request: UpdateRoleRequest):
    """
    Обновляет существующую кастомную роль.
    
    - **role_id**: ID роли
    - Все поля опциональны - обновляются только переданные
    """
    try:
        manager = get_custom_roles_manager()
        
        success, error = await manager.update_role(
            role_id=role_id,
            name=request.name,
            user_name=request.user_name,
            emoji=request.emoji,
            description=request.description,
            tone=request.tone,
            context_hints=request.context_hints
        )
        
        return UpdateRoleResponse(
            success=success,
            error=error
        )
        
    except Exception as e:
        logger.error(f"Ошибка обновления роли {role_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{role_id}", response_model=DeleteRoleResponse)
async def delete_custom_role(role_id: str):
    """
    Удаляет (деактивирует) кастомную роль.
    
    - **role_id**: ID роли
    """
    try:
        manager = get_custom_roles_manager()
        
        success, error = await manager.delete_role(role_id)
        
        if not success:
            raise HTTPException(status_code=400, detail=error or "Не удалось удалить роль")
        
        return DeleteRoleResponse(
            success=success,
            error=error
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка удаления роли {role_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/generate", response_model=GenerateRoleDataResponse)
async def generate_role_data(request: GenerateRoleDataRequest):
    """
    Генерирует данные для роли через AI на основе названия.
    
    - **role_name**: Название роли (2-50 символов)
    - **world_id**: ID мира (опционально)
    - **world_name**: Название мира (опционально)
    
    Возвращает сгенерированные данные:
    - description: Описание роли
    - user_name: Имя персонажа
    - emoji: Эмодзи роли
    - tone: Тон общения
    - context_hints: Контекстные подсказки
    """
    try:
        generator = get_role_ai_generator()
        
        # Генерируем данные через AI
        generated_data = await generator.generate_role_data(
            role_name=request.role_name,
            world_id=request.world_id,
            world_name=request.world_name,
            language=request.language or 'ru'
        )
        
        # Если AI не смог сгенерировать, используем fallback
        if not generated_data:
            generated_data = generator.create_fallback_data(request.role_name)
            logger.warning(f"Использованы fallback данные для роли '{request.role_name}'")
        
        return GenerateRoleDataResponse(
            success=True,
            data=generated_data,
            error=None
        )
        
    except Exception as e:
        logger.error(f"Ошибка генерации данных роли: {e}")
        # Возвращаем fallback данные даже при ошибке
        try:
            generator = get_role_ai_generator()
            fallback_data = generator.create_fallback_data(request.role_name)
            return GenerateRoleDataResponse(
                success=True,
                data=fallback_data,
                error=f"AI недоступен, использованы базовые данные: {str(e)}"
            )
        except Exception as fallback_error:
            logger.error(f"Критическая ошибка генерации: {fallback_error}")
            raise HTTPException(status_code=500, detail=str(e))
