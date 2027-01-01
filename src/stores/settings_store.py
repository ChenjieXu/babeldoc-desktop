"""
设置状态管理
"""

from dataclasses import replace
from pathlib import Path
from threading import Lock
from PySide6.QtCore import QObject, Signal, SignalInstance
from typing import Optional, List, Dict, Any
from src.models.settings import Settings, Provider, ModelConfig
from src.services.settings_service import SettingsService, get_settings_service
from src.utils.config import settings_to_dict


class SettingsStore(QObject):
    """设置状态管理"""

    # 信号
    settings_changed = Signal(dict)  # 设置改变
    providers_changed = Signal(list)  # 服务商列表改变
    selected_model_changed = Signal(str)  # 选中模型改变
    translation_settings_changed = Signal(dict)  # 翻译设置改变
    pdf_settings_changed = Signal(dict)  # PDF 设置改变
    path_settings_changed = Signal(dict)  # 路径设置改变
    term_extraction_settings_changed = Signal(dict)  # 术语提取设置改变
    rpc_settings_changed = Signal(dict)  # RPC 设置改变

    def __init__(self, service: Optional[SettingsService] = None):
        super().__init__()
        self._service = service or get_settings_service()

    def load(self) -> Settings:
        return self._service.load()

    @property
    def recovery_backup(self) -> Path | None:
        return self._service.recovery_backup

    def save(self) -> None:
        settings = self.get_settings()
        self._service.save(settings)
        self.settings_changed.emit(settings_to_dict(self._public_snapshot()))

    def _public_snapshot(self) -> Settings:
        """Signal subscribers receive metadata. Only explicit lookups return keys."""
        settings = self.get_settings()
        providers = [
            replace(
                provider,
                models=[replace(model, api_key="") for model in provider.models],
            )
            for provider in settings.providers.providers
        ]
        return replace(
            settings,
            providers=replace(settings.providers, providers=providers),
            term_extraction=replace(settings.term_extraction, custom_api_key=""),
        )

    def replace_settings(self, settings: Settings) -> None:
        """Commit one complete settings snapshot and publish coherent signals."""
        self._service.save(settings)
        snapshot = self._public_snapshot()
        self.settings_changed.emit(settings_to_dict(snapshot))
        self.providers_changed.emit(snapshot.providers.providers)
        self.selected_model_changed.emit(settings.providers.selected_model_id)
        self.translation_settings_changed.emit({})
        self.pdf_settings_changed.emit({})
        self.path_settings_changed.emit({})
        self.term_extraction_settings_changed.emit({})
        self.rpc_settings_changed.emit({})

    def get_settings(self) -> Settings:
        return self._service.get_settings()

    def get_providers(self) -> List[Provider]:
        return self._service.get_providers()

    def get_provider(self, provider_id: str) -> Optional[Provider]:
        return self._service.get_provider(provider_id)

    def _publish_providers(self, changed: bool) -> bool:
        if changed:
            self.providers_changed.emit(self._public_snapshot().providers.providers)
        return changed

    def add_provider(self, provider: Provider) -> bool:
        """添加服务商"""
        return self._publish_providers(self._service.add_provider(provider))

    def update_provider(self, provider_id: str, provider: Provider) -> bool:
        """更新服务商"""
        return self._publish_providers(
            self._service.update_provider(provider_id, provider)
        )

    def remove_provider(self, provider_id: str) -> bool:
        """删除服务商"""
        return self._publish_providers(self._service.remove_provider(provider_id))

    # 模型相关方法
    def add_model(self, provider_id: str, model: ModelConfig) -> bool:
        """添加模型"""
        return self._publish_providers(self._service.add_model(provider_id, model))

    def update_model(self, provider_id: str, model_id: str, model: ModelConfig) -> bool:
        """更新模型"""
        return self._publish_providers(
            self._service.update_model(provider_id, model_id, model)
        )

    def remove_model(self, provider_id: str, model_id: str) -> bool:
        """删除模型"""
        return self._publish_providers(
            self._service.remove_model(provider_id, model_id)
        )

    def get_selected_model(self) -> Optional[ModelConfig]:
        """获取选中的模型"""
        return self._service.get_selected_model()

    def select_model(self, model_id: str) -> bool:
        """选中模型"""
        if self._service.select_model(model_id):
            self.selected_model_changed.emit(model_id)
            return True
        return False

    def get_all_models(self) -> List[Dict[str, Any]]:
        """获取所有模型（包含服务商信息）"""
        return self._service.get_all_models()

    def _publish_section(
        self, changed: bool, signal: SignalInstance, section, keys
    ) -> bool:
        if changed:
            signal.emit(
                {
                    name: getattr(section, name)
                    for name in keys
                    if name != "custom_api_key"
                }
            )
        return changed

    def update_translation_settings(self, **kwargs) -> bool:
        return self._publish_section(
            self._service.update_translation_settings(**kwargs),
            self.translation_settings_changed,
            self.get_settings().translation,
            kwargs,
        )

    def update_pdf_settings(self, **kwargs) -> bool:
        return self._publish_section(
            self._service.update_pdf_settings(**kwargs),
            self.pdf_settings_changed,
            self.get_settings().pdf,
            kwargs,
        )

    def update_path_settings(self, **kwargs) -> bool:
        return self._publish_section(
            self._service.update_path_settings(**kwargs),
            self.path_settings_changed,
            self.get_settings().paths,
            kwargs,
        )

    def update_term_extraction_settings(self, **kwargs) -> bool:
        return self._publish_section(
            self._service.update_term_extraction_settings(**kwargs),
            self.term_extraction_settings_changed,
            self.get_settings().term_extraction,
            kwargs,
        )

    def update_rpc_settings(self, **kwargs) -> bool:
        return self._publish_section(
            self._service.update_rpc_settings(**kwargs),
            self.rpc_settings_changed,
            self.get_settings().rpc,
            kwargs,
        )


# 全局单例
_settings_store: Optional[SettingsStore] = None
_store_lock = Lock()  # 单例线程安全锁


def get_settings_store() -> SettingsStore:
    """获取设置状态管理单例（线程安全）"""
    global _settings_store
    if _settings_store is None:
        with _store_lock:
            if _settings_store is None:
                _settings_store = SettingsStore()
    return _settings_store
