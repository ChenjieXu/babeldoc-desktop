"""
配置管理工具
"""

import hashlib
import json
import os
import logging
import tempfile
import types
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from typing import Dict, Any, Literal, Optional, Union, get_args, get_origin
from dataclasses import asdict, fields
from uuid import uuid4

from src.models.settings import Settings, create_default_settings

logger = logging.getLogger(__name__)


def _restrict_permissions(path: Path, mode: int) -> None:
    """Best-effort POSIX permission hardening for settings and secrets."""
    if os.name != "posix":
        return
    try:
        path.chmod(mode)
    except OSError as exc:
        logger.warning("无法收紧配置权限 %s: %s", path, exc)


def _to_camel_case(key: str) -> str:
    """The JSON schema is the camel-case spelling of each dataclass field."""
    first, *rest = key.split("_")
    return first + "".join(word.capitalize() for word in rest)


def get_config_dir() -> Path:
    """获取配置目录"""
    if os.name == "nt":
        appdata = os.environ.get("APPDATA", "")
        if appdata and Path(appdata).is_absolute():
            config_dir = Path(appdata) / "babeldoc-desktop"
        else:
            config_dir = Path.home() / "AppData" / "Roaming" / "babeldoc-desktop"
    elif os.name == "posix":
        config_dir = Path.home() / ".config" / "babeldoc-desktop"
    else:
        config_dir = Path.home() / ".babeldoc-desktop"

    try:
        config_dir.mkdir(parents=True, exist_ok=True)
    except (PermissionError, OSError) as e:
        logger.error(f"无法创建配置目录: {e}")
        config_dir = Path.home() / ".babeldoc-desktop"
        config_dir.mkdir(parents=True, exist_ok=True)

    _restrict_permissions(config_dir, 0o700)

    return config_dir


def get_settings_path() -> Path:
    """获取设置文件路径"""
    return get_config_dir() / "settings.json"


# The path matters when a previously unavailable main directory becomes writable.
SettingsRevision = tuple[Path, bytes | None]


@contextmanager
def _locked_settings(path: Path, expected: SettingsRevision | None):
    """Serialize cooperating writers and reject edits based on an old snapshot."""
    from PySide6.QtCore import QLockFile

    lock = QLockFile(str(path) + ".lock")
    if not lock.tryLock(0):
        raise OSError("无法锁定设置文件，请检查目录权限或稍后重试。")
    try:
        if expected is not None:
            try:
                actual = hashlib.sha256(path.read_bytes()).digest()
            except FileNotFoundError:
                actual = None
            if expected != (path, actual):
                raise OSError("设置文件已发生变化。请退出其他实例，重新启动后再编辑。")
        yield
    finally:
        lock.unlock()


def _sync_directory(directory: Path) -> None:
    """Best effort after rename. A completed replacement cannot be rolled back."""
    if os.name != "posix":
        return
    try:
        descriptor = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    except OSError:
        logger.warning("设置已更新，但文件系统未确认配置目录已同步。")


def load_settings() -> Dict[str, Any]:
    return load_settings_snapshot()[0]


def load_settings_snapshot() -> tuple[Dict[str, Any], SettingsRevision, Path | None]:
    """Keep the revision of the bytes actually parsed, not a subsequent read."""
    path = get_settings_path()
    try:
        with open(path, "rb") as stream:
            _restrict_permissions(path, 0o600)
            raw = stream.read()
    except FileNotFoundError:
        return settings_to_dict(create_default_settings()), (path, None), None
    except OSError as exc:
        raise OSError(f"无法读取设置，请检查文件权限。原文件保留在 {path}") from exc

    revision = (path, hashlib.sha256(raw).digest())
    try:
        data = json.loads(raw.decode("utf-8-sig"))
        if isinstance(data, dict):
            return data, revision, None
    except (ValueError, RecursionError):
        pass

    # Do not move a newly restored file if another writer won the race.
    with _locked_settings(path, revision):
        backup = path.with_suffix(".json.bak")
        if backup.exists() or backup.is_symlink():
            backup = path.with_suffix(f".json.bak.{uuid4().hex}")
        try:
            path.rename(backup)
        except OSError as exc:
            raise OSError(
                f"无法备份损坏的设置，请检查目录权限。原文件保留在 {path}"
            ) from exc
        _sync_directory(path.parent)
    logger.warning("已备份损坏的配置文件到 %s，将使用默认设置", backup)
    return settings_to_dict(create_default_settings()), (path, None), backup


def save_settings(
    settings: Dict[str, Any], *, expected: SettingsRevision | None = None
) -> SettingsRevision:
    """Write the exact bytes used for the next optimistic revision check."""
    settings_path = get_settings_path()
    config_dir = settings_path.parent
    temp_path: Optional[Path] = None

    try:
        config_dir.mkdir(parents=True, exist_ok=True)
        _restrict_permissions(config_dir, 0o700)
        raw = json.dumps(settings, indent=2, ensure_ascii=False).encode("utf-8")

        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=config_dir,
            prefix=f".{settings_path.name}.",
            suffix=".tmp",
            delete=False,
        ) as file_handle:
            temp_path = Path(file_handle.name)
            if os.name == "posix":
                os.fchmod(file_handle.fileno(), 0o600)
            file_handle.write(raw)
            file_handle.flush()
            os.fsync(file_handle.fileno())

        with _locked_settings(settings_path, expected):
            os.replace(temp_path, settings_path)
            temp_path = None
            _restrict_permissions(settings_path, 0o600)
            _sync_directory(config_dir)
        return settings_path, hashlib.sha256(raw).digest()
    except Exception:
        logger.exception("保存配置文件失败: %s", settings_path)
        raise
    finally:
        if temp_path is not None:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass


def settings_to_dict(settings: Settings) -> Dict[str, Any]:
    """将 Settings 对象转换为字典（使用映射后的字段名）"""

    return asdict(
        settings,
        dict_factory=lambda pairs: {
            _to_camel_case(name): value for name, value in pairs
        },
    )


def dict_to_settings(data: Dict[str, Any]) -> Settings:
    """Recover a valid Settings object from current, legacy, or partial JSON."""
    from src.models.settings import (
        Settings,
        ProviderSettings,
        Provider,
        ModelConfig,
        TermExtractionSettings,
        TranslationSettings,
        PDFSettings,
        RPCSettings,
        PathSettings,
    )

    defaults = create_default_settings()
    if not isinstance(data, dict):
        logger.warning("配置根节点不是对象，已恢复默认设置")
        return defaults

    def as_mapping(value: Any, section: str) -> Dict[str, Any]:
        if isinstance(value, dict):
            return value
        if value is not None:
            logger.warning("忽略类型错误的配置段: %s", section)
        return {}

    def value_matches(value: Any, annotation: Any) -> bool:
        if annotation is Any:
            return True
        origin = get_origin(annotation)
        args = get_args(annotation)
        if origin is Literal:
            return value in args
        if origin in (Union, types.UnionType):
            return any(value_matches(value, option) for option in args)
        if origin is list:
            return isinstance(value, list) and (
                not args or all(value_matches(item, args[0]) for item in value)
            )
        if annotation is float:
            return isinstance(value, (int, float)) and not isinstance(value, bool)
        if annotation is int:
            return isinstance(value, int) and not isinstance(value, bool)
        if isinstance(annotation, type):
            return isinstance(value, annotation)
        return True

    def build_section(obj_class, raw: Any, default_obj, section: str):
        raw_mapping = as_mapping(raw, section)
        values = {
            field.name: deepcopy(getattr(default_obj, field.name))
            for field in fields(obj_class)
        }
        for field in fields(obj_class):
            json_key = _to_camel_case(field.name)
            if json_key in raw_mapping:
                candidate = raw_mapping[json_key]
            elif field.name in raw_mapping:
                candidate = raw_mapping[field.name]
            else:
                continue
            if candidate is None and field.type is str:
                # Older UI versions serialized empty path/pattern fields as null.
                candidate = ""
            if value_matches(candidate, field.type):
                values[field.name] = candidate
            else:
                logger.warning("忽略类型错误的配置字段: %s.%s", section, json_key)
        return obj_class(**values)

    providers_data = as_mapping(data.get("providers"), "providers")
    raw_providers = providers_data.get("providers")
    default_by_id = {
        provider.id: deepcopy(provider) for provider in defaults.providers.providers
    }
    parsed_by_id: Dict[str, Provider] = {}

    if isinstance(raw_providers, list):
        for index, raw_provider in enumerate(raw_providers):
            if not isinstance(raw_provider, dict):
                logger.warning("忽略无效服务商配置: providers[%s]", index)
                continue
            provider_id = raw_provider.get("id")
            if not isinstance(provider_id, str) or not provider_id:
                logger.warning("忽略缺少 id 的服务商配置: providers[%s]", index)
                continue

            base = default_by_id.get(provider_id)
            name = raw_provider.get("name", base.name if base else None)
            default_url = raw_provider.get(
                "defaultBaseUrl",
                raw_provider.get(
                    "default_base_url", base.default_base_url if base else None
                ),
            )
            if not isinstance(name, str) or not isinstance(default_url, str):
                logger.warning("忽略缺少名称或 URL 的服务商: %s", provider_id)
                continue

            raw_models = raw_provider.get("models", [])
            models = []
            if isinstance(raw_models, list):
                for model_index, raw_model in enumerate(raw_models):
                    if not isinstance(raw_model, dict):
                        logger.warning(
                            "忽略无效模型配置: %s.models[%s]",
                            provider_id,
                            model_index,
                        )
                        continue
                    model_id = raw_model.get("id")
                    model_name = raw_model.get("modelName", raw_model.get("model_name"))
                    if not isinstance(model_id, str) or not isinstance(model_name, str):
                        logger.warning(
                            "忽略缺少 id 或 modelName 的模型: %s.models[%s]",
                            provider_id,
                            model_index,
                        )
                        continue
                    model_defaults = ModelConfig(
                        id=model_id,
                        display_name=model_name,
                        model_name=model_name,
                        api_key="",
                        base_url=default_url,
                    )
                    models.append(
                        build_section(
                            ModelConfig,
                            raw_model,
                            model_defaults,
                            f"providers.{provider_id}.models[{model_index}]",
                        )
                    )
            else:
                logger.warning("忽略类型错误的模型列表: %s.models", provider_id)

            builtin = raw_provider.get("isBuiltin", raw_provider.get("is_builtin"))
            icon = raw_provider.get("icon")
            parsed_by_id[provider_id] = Provider(
                id=provider_id,
                name=name,
                default_base_url=default_url,
                is_builtin=builtin if isinstance(builtin, bool) else base is not None,
                icon=icon
                if isinstance(icon, str)
                else (base.icon if base else "auto_awesome"),
                models=models,
            )
    elif raw_providers is not None:
        logger.warning("忽略类型错误的服务商列表")

    providers = [
        parsed_by_id.get(provider.id, provider)
        for provider in defaults.providers.providers
    ]
    providers.extend(p for key, p in parsed_by_id.items() if key not in default_by_id)
    model_ids = {model.id for provider in providers for model in provider.models}
    selected_model_id = providers_data.get(
        "selectedModelId", providers_data.get("selected_model_id", "")
    )
    if not isinstance(selected_model_id, str) or selected_model_id not in model_ids:
        selected_model_id = ""
    provider_settings = ProviderSettings(providers, selected_model_id)

    term_settings = build_section(
        TermExtractionSettings,
        data.get("termExtraction", data.get("term_extraction")),
        defaults.term_extraction,
        "termExtraction",
    )
    translation_settings = build_section(
        TranslationSettings,
        data.get("translation"),
        defaults.translation,
        "translation",
    )
    pdf_settings = build_section(PDFSettings, data.get("pdf"), defaults.pdf, "pdf")
    rpc_settings = build_section(RPCSettings, data.get("rpc"), defaults.rpc, "rpc")
    path_settings = build_section(
        PathSettings, data.get("paths"), defaults.paths, "paths"
    )

    return Settings(
        providers=provider_settings,
        term_extraction=term_settings,
        translation=translation_settings,
        pdf=pdf_settings,
        rpc=rpc_settings,
        paths=path_settings,
    )
