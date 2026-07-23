"""
DeskNotes — Image OCR service using Windows built-in OCR (WinRT)
DeskNotes — 使用 Windows 内置 OCR（WinRT）的图片文字识别服务

Extracts text from images using Windows.Media.Ocr (Windows 10+).
No external dependencies needed — works offline on Windows 10/11.
使用 Windows.Media.Ocr 从图片中提取文字（Windows 10+），
无需外部依赖，离线可用。

Auto-rotates images based on EXIF orientation, and falls back to
multi-orientation scanning when the initial result is too short.
自动根据 EXIF 方向旋转图片，当初始结果太短时，
会尝试多角度回退扫描。
"""
import os
import tempfile
import uuid

from backend.logger import get_logger

_log = get_logger()

# Minimum character count to consider OCR result "good enough"
# Below this threshold, other orientations will be tried
# 认为 OCR 结果"足够好"的最小字符数，低于此值会尝试其他方向
_MIN_CONFIDENT_CHARS = 15

# EXIF orientation → BitmapRotation mapping
# EXIF 方向值 → BitmapRotation 映射
# Orientation values: 1=Normal, 3=180°, 6=90°CW, 8=90°CCW (270°CW)
_ORIENTATION_MAP = {
    3: "CLOCKWISE180_DEGREES",
    6: "CLOCKWISE90_DEGREES",
    8: "CLOCKWISE270_DEGREES",
}

# All rotations to try when doing multi-orientation fallback
# (original already tried first, then these in order)
# 多方向回退扫描时的旋转顺序（原始方向已尝试过）
_FALLBACK_ROTATIONS = ["CLOCKWISE90_DEGREES", "CLOCKWISE180_DEGREES", "CLOCKWISE270_DEGREES"]


def is_available() -> bool:
    """Check if Windows OCR is available (Windows 10+)."""
    """检查 Windows OCR 是否可用（需要 Windows 10+）。"""
    try:
        import winrt.windows.media.ocr as ocr
        engine = ocr.OcrEngine.try_create_from_user_profile_languages()
        return engine is not None
    except Exception:
        return False


def _get_exif_orientation(decoder):
    """Read EXIF orientation from decoder's bitmap properties.
    从解码器的位图属性中读取 EXIF 方向值。

    Returns:
        int orientation value (1-8), or 1 (Normal) if not found/readable.
        方向值（1-8），如果未找到则返回 1（正常）。
    """
    try:
        props = decoder.bitmap_properties
        if props is None:
            return 1
        # EXIF orientation property key for Windows Imaging Component
        # WIC 的 EXIF 方向属性键："{14B81DA1-0135-4CC7-B1FD-89D7F09B3B6C}, 1" = System.Photo.Orientation
        if props.has_key("{14B81DA1-0135-4CC7-B1FD-89D7F09B3B6C}, 1"):
            val = props.lookup("{14B81DA1-0135-4CC7-B1FD-89D7F09B3B6C}, 1")
            orientation = val.value
            _log.info(f"EXIF orientation: {orientation}")
            return int(orientation)
    except Exception as e:
        _log.debug(f"Could not read EXIF orientation: {e}")
    return 1  # Default: Normal


async def _rotate_software_bitmap(bitmap, rotation, imaging, streams):
    """Rotate a SoftwareBitmap by the given rotation using WinRT encoder.
    使用 WinRT 编码器按指定旋转角度旋转 SoftwareBitmap。
    """
    rot_enum = getattr(imaging.BitmapRotation, rotation)
    out_stream = streams.InMemoryRandomAccessStream()
    try:
        encoder = await imaging.BitmapEncoder.create_async(
            imaging.BitmapEncoder.get_png_encoder_id(), out_stream)
        encoder.set_software_bitmap(bitmap)
        encoder.bitmap_transform.rotation = rot_enum
        await encoder.flush_async()
        out_stream.seek(0)
        decoder = await imaging.BitmapDecoder.create_async(out_stream)
        rotated = await decoder.get_software_bitmap_async()
        return rotated
    finally:
        out_stream.close()


async def _ocr_single_bitmap(bitmap, ocr, gl):
    """Run OCR on a single SoftwareBitmap.
    对单个 SoftwareBitmap 执行 OCR 识别。
    """
    lang = gl.Language("zh-CN")  # 首选中文简体
    engine = ocr.OcrEngine.try_create_from_language(lang)
    if not engine:
        engine = ocr.OcrEngine.try_create_from_user_profile_languages()
    if not engine:
        return ""

    result = await engine.recognize_async(bitmap)
    lines = []
    for line in result.lines:
        words = [word.text for word in line.words]
        lines.append("".join(words))
    return "\n".join(lines)


def _count_meaningful(text):
    """Count meaningful characters (non-whitespace, non-punctuation).
    统计有意义的字符数（排除空白和标点）。
    """
    count = 0
    for ch in text.strip():
        if ch.isalnum() or '\u4e00' <= ch <= '\u9fff' or '\u3000' <= ch <= '\u303f':
            count += 1
    return count


def recognize(image_data: bytes, filename: str = "image.png") -> str:
    """
    Recognize text from image bytes using Windows built-in OCR.
    使用 Windows 内置 OCR 从图片字节数据中识别文字。

    Automatically detects and corrects image orientation using EXIF data,
    and falls back to multi-orientation scanning when the result is
    too short or appears nonsensical.
    自动检测并纠正图片方向，当结果太短时回退到多角度扫描。
    """
    ext = os.path.splitext(filename)[1] or ".png"
    tmp_dir = os.path.join(tempfile.gettempdir(), "DeskNotes_ocr")
    os.makedirs(tmp_dir, exist_ok=True)
    tmp_path = os.path.join(tmp_dir, f"{uuid.uuid4().hex}{ext}")
    try:
        with open(tmp_path, "wb") as f:
            f.write(image_data)

        _log.info(f"OCR starting: {filename} ({len(image_data)} bytes)")

        # Import winrt inside function to avoid import issues
        # 在函数内导入 winrt 以避免模块导入问题
        from winrt.windows.storage import StorageFile
        import winrt.windows.graphics.imaging as imaging
        import winrt.windows.media.ocr as ocr
        import winrt.windows.globalization as gl
        import winrt.windows.storage.streams as streams

        import asyncio

        async def _run_ocr():
            file = await StorageFile.get_file_from_path_async(tmp_path)
            stream = await file.open_read_async()
            try:
                decoder = await imaging.BitmapDecoder.create_async(stream)

                # --- Step 1: ensure BGRA8 format / 确保 BGRA8 格式 ---
                bitmap = await decoder.get_software_bitmap_async()
                if bitmap.bitmap_pixel_format != imaging.BitmapPixelFormat.BGRA8:
                    bitmap = imaging.SoftwareBitmap.convert(
                        bitmap, imaging.BitmapPixelFormat.BGRA8)

                # --- Step 2: apply EXIF orientation correction / 应用 EXIF 方向校正 ---
                exif_orientation = _get_exif_orientation(decoder)
                if exif_orientation in _ORIENTATION_MAP:
                    rotation_name = _ORIENTATION_MAP[exif_orientation]
                    _log.info(f"Applying EXIF rotation: {rotation_name}")
                    rotated = await _rotate_software_bitmap(
                        bitmap, rotation_name, imaging, streams)
                    if rotated:
                        # Ensure rotated bitmap is also BGRA8
                        if rotated.bitmap_pixel_format != imaging.BitmapPixelFormat.BGRA8:
                            rotated = imaging.SoftwareBitmap.convert(
                                rotated, imaging.BitmapPixelFormat.BGRA8)
                        bitmap = rotated

                # --- Step 3: OCR on the (corrected) bitmap / 对（校正后的）位图执行 OCR ---
                best_text = await _ocr_single_bitmap(bitmap, ocr, gl)
                best_count = _count_meaningful(best_text)
                best_rotation = "NONE"
                _log.info(f"OCR (0°): {best_count} meaningful chars")

                # --- Step 4: if result is too short, try other orientations ---
                # 如果结果太短，尝试其他方向
                if best_count < _MIN_CONFIDENT_CHARS:
                    for rot_name in _FALLBACK_ROTATIONS:
                        try:
                            rotated = await _rotate_software_bitmap(
                                bitmap, rot_name, imaging, streams)
                            if not rotated:
                                continue
                            if rotated.bitmap_pixel_format != imaging.BitmapPixelFormat.BGRA8:
                                rotated = imaging.SoftwareBitmap.convert(
                                    rotated, imaging.BitmapPixelFormat.BGRA8)
                            text = await _ocr_single_bitmap(rotated, ocr, gl)
                            count = _count_meaningful(text)
                            _log.info(f"OCR ({rot_name}): {count} meaningful chars")
                            if count > best_count:
                                best_text = text
                                best_count = count
                                best_rotation = rot_name
                        except Exception as e:
                            _log.debug(f"Rotation {rot_name} failed: {e}")
                            continue

                if best_rotation != "NONE":
                    _log.info(f"Best orientation: {best_rotation} ({best_count} chars)")

                if not best_text:
                    return ""
                return best_text

            finally:
                stream.close()

        loop = asyncio.new_event_loop()
        try:
            text = loop.run_until_complete(_run_ocr())
        finally:
            loop.close()

        if text is None:
            return "[OCR_ERROR] Windows OCR 引擎不可用（需要 Windows 10+）"

        text = text.strip()
        _log.info(f"OCR final: {len(text)} characters")
        return text if text else "(未识别到文字)"

    except Exception as e:
        _log.error(f"OCR failed: {e}")
        import traceback
        _log.error(traceback.format_exc())
        return f"[OCR_ERROR] 识别失败: {str(e)}"
    finally:
        try:
            os.unlink(tmp_path)  # 清理临时文件
        except Exception:
            pass
