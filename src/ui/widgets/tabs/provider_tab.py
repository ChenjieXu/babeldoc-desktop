"""
服务商管理 Tab
"""

from uuid import uuid4

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.models.settings import ModelConfig
from src.utils.constants import PROVIDER_DEFAULT_MODELS, PROVIDER_DEFAULT_OPTIONS


class ProviderTab(QWidget):
    """服务商管理 Tab"""

    def __init__(self, settings_store):
        super().__init__()
        self.settings_store = settings_store
        self.current_provider = None
        self.setup_ui()
        self.load_providers()

    def setup_ui(self):
        """设置 UI"""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(20)

        # 左侧：服务商列表
        left_panel = self._create_left_panel()
        layout.addWidget(left_panel, 1)

        # 右侧：模型配置
        right_panel = self._create_right_panel()
        layout.addWidget(right_panel, 2)

    def _create_left_panel(self) -> QWidget:
        """创建左侧面板"""
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        # 标题
        title = QLabel("服务商列表")
        title.setObjectName("h2")
        layout.addWidget(title)

        # 服务商列表
        self.provider_list = QListWidget()
        self.provider_list.currentItemChanged.connect(self._on_provider_selected)
        layout.addWidget(self.provider_list)

        # 添加模型按钮
        self.add_model_button = QPushButton("新建模型")
        self.add_model_button.setObjectName("secondary_button")
        self.add_model_button.clicked.connect(self._on_add_model)
        layout.addWidget(self.add_model_button)

        return panel

    def _create_right_panel(self) -> QWidget:
        """创建右侧面板"""
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        # 标题
        self.editor_title = QLabel()
        self.editor_title.setObjectName("compact_section_title")
        self.editor_title.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.editor_title)

        # 表单
        form_layout = QFormLayout()
        form_layout.setSpacing(10)

        # 模型名称
        self.model_name_input = QComboBox()
        self.model_name_input.setEditable(True)
        self.model_name_input.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.model_name_input.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.model_name_input.setToolTip("可选择预设，也可输入服务商提供的模型名称")
        form_layout.addRow("模型名称", self.model_name_input)

        # 显示名称
        self.display_name_input = QLineEdit()
        self.display_name_input.setPlaceholderText("留空时使用模型名称")
        form_layout.addRow("显示名称", self.display_name_input)

        # API Key
        self.api_key_input = QLineEdit()
        self.api_key_input.setPlaceholderText("输入密钥或 env:MY_API_KEY")
        self.api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        form_layout.addRow("API Key", self.api_key_input)
        privacy = QLabel("直接输入会以明文存到本机。使用 env:变量名 可只保存引用。")
        privacy.setWordWrap(True)
        privacy.setObjectName("settings_hint")
        form_layout.addRow("", privacy)

        # Base URL
        self.base_url_input = QLineEdit()
        self.base_url_input.setPlaceholderText("例如: https://api.openai.com/v1")
        form_layout.addRow("Base URL", self.base_url_input)

        # 选项
        options_layout = QVBoxLayout()

        self.enable_json_mode = QCheckBox("启用 JSON 模式")
        options_layout.addWidget(self.enable_json_mode)

        self.send_dashscope_header = QCheckBox("发送 Dashscope Header")
        options_layout.addWidget(self.send_dashscope_header)

        self.no_send_temperature = QCheckBox("不发送温度参数")
        options_layout.addWidget(self.no_send_temperature)

        form_layout.addRow("选项", options_layout)

        layout.addLayout(form_layout)

        self.hint = QLabel()
        self.hint.setWordWrap(True)
        self.hint.setObjectName("settings_hint")
        layout.addWidget(self.hint)
        layout.addStretch()

        # 按钮栏
        buttons_layout = QHBoxLayout()
        buttons_layout.addStretch()

        self.save_button = QPushButton()
        self.save_button.setObjectName("secondary_button")
        self.save_button.clicked.connect(self._on_save_model)
        buttons_layout.addWidget(self.save_button)

        self.delete_button = QPushButton("删除")
        self.delete_button.setObjectName("error")
        self.delete_button.clicked.connect(self._on_delete_model)
        buttons_layout.addWidget(self.delete_button)

        layout.addLayout(buttons_layout)

        return panel

    def load_providers(self, model_id=None, provider_id=None):
        """重建列表时只加载一次表单，优先显示工作台当前使用的模型。"""
        settings = self.settings_store.get_settings().providers
        if model_id is None and provider_id is None:
            model_id = settings.selected_model_id

        target = None
        first_model = None
        with QSignalBlocker(self.provider_list):
            self.provider_list.clear()
            for provider in self.settings_store.get_providers():
                item = QListWidgetItem(provider.name, self.provider_list)
                item.setData(Qt.ItemDataRole.UserRole, provider)
                if provider.id == provider_id:
                    target = item
                for model in provider.models:
                    entry = QListWidgetItem(
                        f"     {model.display_name}", self.provider_list
                    )
                    entry.setData(Qt.ItemDataRole.UserRole, (provider, model))
                    entry.setToolTip(model.model_name)
                    if first_model is None:
                        first_model = entry
                    if model.id == model_id:
                        target = entry

        target = target or first_model or self.provider_list.item(0)
        self.setEnabled(target is not None)
        if target is not None:
            self.provider_list.setCurrentItem(target)
        else:
            self.current_provider = None
            self.api_key_input.clear()

    def _on_provider_selected(self, item, previous):
        if item is None:
            return
        if previous is not None and self._read_form() != self._initial_form:
            reply = QMessageBox.question(
                self,
                "切换模型",
                "当前编辑尚未暂存。放弃这些修改并切换吗？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                with QSignalBlocker(self.provider_list):
                    self.provider_list.setCurrentItem(previous)
                return

        data = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(data, (tuple, list)):
            self.current_provider, model = data
        else:
            self.current_provider, model = data, None
        self._update_model_options()
        self._model_id = model.id if model else ""
        if model:
            self._load_model_config(model)
        else:
            self._apply_default_config()
        self._initial_form = self._read_form()
        action = "编辑模型" if model else "新建模型"
        self.editor_title.setText(f"{self.current_provider.name} · {action}")
        self.delete_button.setEnabled(model is not None)
        self.delete_button.setVisible(model is not None)
        self.add_model_button.setVisible(model is not None)
        self.save_button.setText("暂存修改" if model else "加入列表")
        self.hint.setText(
            "点击「保存设置」即可生效。如需配置多个模型，请先点击「暂存修改」。"
            if model
            else "填写后点击「保存设置」即可生效。如需配置多个模型，请先点击「加入列表」。"
        )

    def _update_model_options(self):
        """根据当前服务商更新模型下拉框选项"""
        if not self.current_provider or not hasattr(self.current_provider, "id"):
            return

        # 获取当前服务商对应的默认模型列表
        provider_id = self.current_provider.id
        default_models = PROVIDER_DEFAULT_MODELS.get(provider_id, ["custom-model"])

        # 更新模型名称下拉框
        self.model_name_input.clear()
        self.model_name_input.addItems(default_models)

    def _apply_default_config(self):
        """应用当前服务商的默认配置"""
        if not self.current_provider:
            return

        provider_id = self.current_provider.id
        default_options = PROVIDER_DEFAULT_OPTIONS.get(provider_id, {})
        default_models = PROVIDER_DEFAULT_MODELS.get(provider_id, ["custom-model"])

        if default_models:
            self.model_name_input.setCurrentText(default_models[0])

        self.display_name_input.clear()
        self.api_key_input.clear()
        self.base_url_input.setText(self.current_provider.default_base_url)
        self.enable_json_mode.setChecked(default_options.get("enable_json_mode", False))
        self.send_dashscope_header.setChecked(
            default_options.get("send_dashscope_header", False)
        )
        self.no_send_temperature.setChecked(
            default_options.get("no_send_temperature", False)
        )

    def _set_model_config(
        self,
        model_name: str,
        display_name: str,
        api_key: str,
        enable_json: bool,
        send_header: bool,
        no_temp: bool,
    ):
        """设置模型配置"""
        self.model_name_input.setCurrentText(model_name)
        self.display_name_input.setText(display_name)
        self.api_key_input.setText(api_key)
        self.enable_json_mode.setChecked(enable_json)
        self.send_dashscope_header.setChecked(send_header)
        self.no_send_temperature.setChecked(no_temp)

    def _load_model_config(self, model: ModelConfig):
        """加载模型配置"""
        if not model or not hasattr(model, "model_name"):
            return
        if not self.current_provider or not hasattr(
            self.current_provider, "default_base_url"
        ):
            return

        self._set_model_config(
            model.model_name,
            model.display_name,
            model.api_key,
            model.enable_json_mode,
            model.send_dashscope_header,
            model.no_send_temperature,
        )
        self.base_url_input.setText(
            model.base_url or self.current_provider.default_base_url
        )

    def _on_add_model(self):
        for row in range(self.provider_list.count()):
            item = self.provider_list.item(row)
            if item.data(Qt.ItemDataRole.UserRole) == self.current_provider:
                self.provider_list.setCurrentItem(item)
                break

    def _read_form(self) -> ModelConfig:
        if self.current_provider is None:
            raise ValueError("请选择服务商。")
        return ModelConfig(
            id=self._model_id,
            display_name=self.display_name_input.text().strip(),
            model_name=self.model_name_input.currentText().strip(),
            api_key=self.api_key_input.text().strip(),
            base_url=self.base_url_input.text().strip()
            or self.current_provider.default_base_url,
            enable_json_mode=self.enable_json_mode.isChecked(),
            send_dashscope_header=self.send_dashscope_header.isChecked(),
            no_send_temperature=self.no_send_temperature.isChecked(),
        )

    def save_settings(self):
        """保存设置时收取尚未暂存的编辑，未触碰的预设不生成模型。"""
        if self.current_provider and self._read_form() != self._initial_form:
            self._stage_model()

    def _on_save_model(self):
        try:
            self._stage_model()
        except ValueError as error:
            QMessageBox.warning(self, "模型配置", str(error))

    def _stage_model(self):
        if self.current_provider is None:
            return
        model = self._read_form()
        if not model.model_name:
            self.model_name_input.setFocus()
            raise ValueError("请在「模型与服务」中选择或输入模型名称。")
        if not model.display_name:
            model.display_name = model.model_name
        provider_id = self.current_provider.id
        if model.id:
            saved = self.settings_store.update_model(provider_id, model.id, model)
        else:
            model.id = str(uuid4())
            saved = self.settings_store.add_model(provider_id, model)
        if not saved:
            raise ValueError("无法更新模型列表，请检查服务商和模型。")
        self.load_providers(model_id=model.id)
        self.hint.setText("模型已暂存。点击「应用」或「保存设置」后生效。")

    def _on_delete_model(self):
        if self.current_provider is None or not self._model_id:
            return
        reply = QMessageBox.question(
            self,
            "确认删除",
            f"确定从列表移除「{self._initial_form.display_name}」及其当前编辑吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            provider_id = self.current_provider.id
            if self.settings_store.remove_model(provider_id, self._model_id):
                self.load_providers(provider_id=provider_id)
                self.hint.setText("模型已移出列表。点击「应用」或「保存设置」后生效。")
            else:
                QMessageBox.warning(self, "删除失败", "无法移除该模型。")
