"""Build typed translation requests from persisted settings and runtime overrides."""

from collections.abc import Iterable
import sys
from pathlib import Path
from typing import Optional

from src.models.settings import ModelConfig, Settings
from src.models.translation import RuntimeOverrides, TranslationConfig, UploadedFile


def validate_batch_destinations(
    requests: list[TranslationConfig], *, protected_paths: Iterable[str] = ()
) -> list[Path]:
    """BabelDOC names outputs using the source stem and target language."""

    def keys(path: Path) -> set[str | tuple[int, int]]:
        value = str(path.resolve())
        # macOS and Windows volumes are normally case insensitive.
        if sys.platform in ("darwin", "win32"):
            value = value.casefold()
        # resolve() follows symlinks, but hard links have distinct paths.
        try:
            info = path.stat()
        except FileNotFoundError:
            return {value}
        if info.st_ino:
            return {value, (info.st_dev, info.st_ino)}
        return {value}

    inputs = set()
    protected = set()
    for path in protected_paths:
        protected.update(keys(Path(path)))
    outputs = set()
    existing = []
    for request in requests:
        inputs.update(keys(Path(request.input_file)))
        if request.glossary_files:
            for path in request.glossary_files.split(","):
                if path.strip():
                    inputs.update(keys(Path(path.strip()).expanduser()))
    for request in requests:
        directory = Path(request.output_dir or ".")
        source = Path(request.input_file)
        # Split output and Both mode can use both variants of a name.
        suffixes = [""]
        if request.watermark_mode == "both" or request.max_pages_per_part:
            suffixes.append(".no_watermark")
        elif request.watermark_mode == "no_watermark":
            suffixes = [".no_watermark"]
        for suffix in suffixes:
            base = f"{source.stem}{suffix}.{request.lang_out}"
            for extension, enabled in (
                ("dual.pdf", request.output_dual),
                ("mono.pdf", request.output_mono),
                (
                    "glossary.csv",
                    request.auto_extract_glossary
                    and request.save_auto_extracted_glossary,
                ),
            ):
                if not enabled:
                    continue
                output = directory / f"{base}.{extension}"
                destination = keys(output)
                if destination & inputs:
                    raise ValueError(
                        f"输出将覆盖队列中的源文件 {output.name}，请更改输出目录。"
                    )
                if destination & protected:
                    raise ValueError(
                        f"输出 {output.name} 会覆盖待处理的文档或已有结果，请更改输出目录。"
                    )
                if destination & outputs:
                    raise ValueError(
                        f"文档 {source.name} 的输出与其他结果同名或指向同一文件。"
                        "请改为保存到各自的源文件目录，或分批翻译并更改输出目录。"
                    )
                outputs.update(destination)
                if output.exists():
                    existing.append(output)
    return existing


def _model_url(settings: Settings, model: ModelConfig) -> Optional[str]:
    if model.base_url:
        return model.base_url
    for provider in settings.providers.providers:
        if any(candidate.id == model.id for candidate in provider.models):
            return provider.default_base_url or None
    return None


def build_translation_request(
    *,
    settings: Settings,
    model: ModelConfig,
    file: UploadedFile,
    runtime: RuntimeOverrides,
    term_model: Optional[ModelConfig] = None,
) -> TranslationConfig:
    """Map settings and typed UI overrides to the complete BabelDOC contract."""
    trans = settings.translation
    pdf = settings.pdf
    paths = settings.paths
    term = settings.term_extraction
    target = paths.output_dir if runtime.output_dir is None else runtime.output_dir
    output_dir = (
        Path(target.strip()).expanduser()
        if target.strip()
        else Path(file.path).expanduser().absolute().parent
    )

    auto_extract = runtime.auto_extract_glossary
    if auto_extract is None:
        auto_extract = trans.auto_extract_glossary
    if (
        auto_extract
        and not pdf.only_parse_generate_pdf
        and term.use_separate_config
        and term.model_config_id
        and term_model is None
    ):
        raise ValueError("原术语模型已移除，请重新选择术语模型或关闭独立配置")

    return TranslationConfig(
        input_file=file.path,
        lang_in=runtime.lang_in,
        lang_out=runtime.lang_out,
        pages=runtime.pages,
        qps=runtime.qps,
        model=model.model_name,
        api_key=model.api_key,
        base_url=_model_url(settings, model),
        output_dir=str(output_dir),
        working_dir=paths.working_dir or None,
        glossary_files=(
            runtime.glossary_files
            if runtime.glossary_files is not None
            else paths.glossary_files or None
        ),
        output_dual=(
            runtime.output_dual if runtime.output_dual is not None else pdf.output_dual
        ),
        output_mono=(
            runtime.output_mono if runtime.output_mono is not None else pdf.output_mono
        ),
        watermark_mode=pdf.watermark_mode,
        enhance_compatibility=pdf.enhance_compatibility,
        skip_clean=pdf.skip_clean,
        ignore_cache=trans.ignore_cache,
        enable_json_mode=model.enable_json_mode,
        send_dashscope_header=model.send_dashscope_header,
        no_send_temperature=model.no_send_temperature,
        min_text_length=trans.min_text_length,
        pool_max_workers=trans.pool_max_workers,
        term_pool_max_workers=trans.term_pool_max_workers,
        custom_system_prompt=trans.custom_system_prompt,
        auto_extract_glossary=auto_extract,
        save_auto_extracted_glossary=trans.save_auto_extracted_glossary,
        add_formula_placehold_hint=trans.add_formula_placehold_hint,
        dual_translate_first=(
            runtime.dual_translate_first
            if runtime.dual_translate_first is not None
            else pdf.dual_translate_first
        ),
        disable_rich_text_translate=pdf.disable_rich_text_translate,
        use_alternating_pages_dual=(
            runtime.use_alternating_pages_dual
            if runtime.use_alternating_pages_dual is not None
            else pdf.use_alternating_pages_dual
        ),
        max_pages_per_part=pdf.max_pages_per_part,
        skip_scanned_detection=pdf.skip_scanned_detection,
        ocr_workaround=pdf.ocr_workaround,
        auto_enable_ocr_workaround=pdf.auto_enable_ocr_workaround,
        split_short_lines=pdf.split_short_lines,
        short_line_split_factor=pdf.short_line_split_factor,
        primary_font_family=pdf.primary_font_family,
        formular_font_pattern=pdf.formular_font_pattern or None,
        formular_char_pattern=pdf.formular_char_pattern or None,
        skip_form_render=pdf.skip_form_render,
        skip_curve_render=pdf.skip_curve_render,
        only_parse_generate_pdf=pdf.only_parse_generate_pdf,
        remove_non_formula_lines=pdf.remove_non_formula_lines,
        non_formula_line_iou_threshold=pdf.non_formula_line_iou_threshold,
        figure_table_protection_threshold=pdf.figure_table_protection_threshold,
        only_include_translated_page=pdf.only_include_translated_page,
        merge_alternating_line_numbers=pdf.merge_alternating_line_numbers,
        doclayout_host=settings.rpc.doclayout_host or None,
        term_extraction_use_separate_config=term.use_separate_config,
        term_extraction_model=(
            term_model.model_name if term_model else term.custom_model or None
        ),
        term_extraction_api_key=(
            term_model.api_key if term_model else term.custom_api_key or None
        ),
        term_extraction_base_url=(
            _model_url(settings, term_model)
            if term_model
            else term.custom_base_url or None
        ),
        term_extraction_reasoning=term.reasoning or None,
    )
