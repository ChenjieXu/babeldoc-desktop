"""Compatibility adjustments for BabelDOC 0.5.22, imported only in the worker."""

from contextlib import contextmanager
from io import BytesIO
from pathlib import Path

from babeldoc.format.pdf.translation_config import (
    TranslationConfig,
    WatermarkOutputMode,
)


class DesktopTranslationConfig(TranslationConfig):
    def get_output_file_path(self, filename: str) -> Path:
        # ResultMerger uses this constant for *every* split document in Both mode.
        # Mirror its other document-scoped names before the engine writes the PDF.
        if (
            filename == "merged_no_watermark_dual.pdf"
            and self.split_strategy is not None
            and self.watermark_output_mode == WatermarkOutputMode.Both
            and not self.no_dual
        ):
            filename = (
                f"{Path(self.input_file).stem}.no_watermark.{self.lang_out}.dual.pdf"
            )
        return super().get_output_file_path(filename)


def _merge_watermark(
    plain: Path, first_pages: BytesIO, translation_config: TranslationConfig
) -> Path:
    """Replace the first spread, keeping the source stem and all later pages."""
    import pymupdf
    from babeldoc.format.pdf.document_il.backend.pdf_creater import PDFCreater

    # 0.5.22 strips *all* occurrences, including those in the source stem.
    stem, marker, suffix = plain.name.rpartition(".no_watermark.")
    if not marker or not stem:
        raise ValueError("无法识别无水印版本的文件名")
    output = plain.with_name(f"{stem}.{suffix}")
    with (
        pymupdf.open(plain) as document,
        pymupdf.open(stream=first_pages, filetype="pdf") as first,
    ):
        # Alternating output puts the watermark on the translated page. It
        # can be the second page when the user selected original-first.
        if first.page_count not in (1, 2) or first.page_count > document.page_count:
            raise ValueError("水印页数与译文不符")
        document.delete_pages(0, first.page_count - 1)
        document.insert_pdf(first, start_at=0)
        PDFCreater.save_pdf_with_timeout(
            document,
            output.as_posix(),
            translation_config=translation_config,
            clean=not translation_config.skip_clean,
        )
    return output


@contextmanager
def watermark_compatibility(high_level):
    """0.5.22 calls a misspelled method when rendering the extra first page.

    The service serializes PDF jobs. Only the Both job temporarily substitutes
    the two module bindings. Leave the SDK class and installed sources alone.
    """
    from babeldoc.const import __version__

    original = getattr(high_level, "Typesetting", None)
    if (
        __version__ != "0.5.22"
        or original is None
        or hasattr(original, "typsetting_document")
    ):
        yield
        return

    class TypesettingCompat(original):
        typsetting_document = original.typesetting_document

    original_merge = getattr(high_level, "merge_watermark_doc", None)
    high_level.Typesetting = TypesettingCompat
    if original_merge:
        high_level.merge_watermark_doc = _merge_watermark
    try:
        yield
    finally:
        high_level.Typesetting = original
        if original_merge:
            high_level.merge_watermark_doc = original_merge
