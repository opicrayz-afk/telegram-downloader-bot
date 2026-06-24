"""
downloader.py - Module xử lý tải file từ Google Drive và YouTube.
"""

import re
import logging
import os
import subprocess
from typing import Optional, Callable
import gdown
from pytubefix import YouTube
from pytubefix.cli import on_progress

logger = logging.getLogger(__name__)

# Map loại Google Workspace sang định dạng xuất mặc định
GOOGLE_WORKSPACE_EXPORT_MAP = {
    "document": "docx",
    "spreadsheets": "xlsx",
    "presentation": "pptx",
}


def is_google_workspace_url(url: str) -> Optional[str]:
    """Kiểm tra URL có phải là Google Docs, Sheets hay Slides không."""
    patterns = {
        "document": r"https?://docs\.google\.com/document/d/([a-zA-Z0-9-_]+)",
        "spreadsheets": r"https?://docs\.google\.com/spreadsheets/d/([a-zA-Z0-9-_]+)",
        "presentation": r"https?://docs\.google\.com/presentation/d/([a-zA-Z0-9-_]+)",
    }
    for file_type, pattern in patterns.items():
        match = re.search(pattern, url)
        if match:
            return file_type
    return None


def is_youtube_url(url: str) -> bool:
    """Kiểm tra URL có phải là link YouTube không."""
    youtube_patterns = [
        r"https?://(?:www\.)?youtube\.com/watch\?v=[\w-]+",
        r"https?://(?:www\.)?youtube\.com/shorts/[\w-]+",
        r"https?://youtu\.be/[\w-]+",
        r"https?://(?:www\.)?youtube\.com/playlist\?list=[\w-]+",
    ]
    for pattern in youtube_patterns:
        if re.search(pattern, url):
            return True
    return False


def build_export_url(file_id: str, file_type: str, export_format: str) -> str:
    """Tạo URL xuất file Google Workspace."""
    base = f"https://docs.google.com/{file_type}/d/{file_id}"
    return f"{base}/export?format={export_format}"


def extract_file_id(url: str) -> Optional[str]:
    """Trích xuất file ID từ URL Google Drive hoặc trả về chính nó nếu đã là ID."""
    if re.fullmatch(r"[a-zA-Z0-9-_]+", url):
        return url

    patterns = [
        r"/file/d/([a-zA-Z0-9-_]+)",
        r"/d/([a-zA-Z0-9-_]+)",
        r"id=([a-zA-Z0-9-_]+)",
        r"folders/([a-zA-Z0-9-_]+)",
        r"document/d/([a-zA-Z0-9-_]+)",
        r"spreadsheets/d/([a-zA-Z0-9-_]+)",
        r"presentation/d/([a-zA-Z0-9-_]+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


def download_file(
    url: str,
    output_dir: str = "./downloads",
    progress_callback: Optional[Callable[[str], None]] = None,
) -> Optional[str]:
    """
    Tải file từ Google Drive về thư mục chỉ định.
    """
    os.makedirs(output_dir, exist_ok=True)

    # Kiểm tra Google Workspace
    file_type = is_google_workspace_url(url)
    if file_type:
        file_id = extract_file_id(url)
        if not file_id:
            logger.error("Không thể trích xuất file ID từ URL Workspace.")
            if progress_callback:
                progress_callback("❌ Không tìm thấy file ID.")
            return None

        export_format = GOOGLE_WORKSPACE_EXPORT_MAP.get(file_type)
        if progress_callback:
            progress_callback(
                f"📄 Phát hiện Google {file_type.capitalize()} -> Xuất sang .{export_format}"
            )
        download_url = build_export_url(file_id, file_type, export_format)
        output_file = os.path.join(output_dir, f"{file_id}.{export_format}")
    else:
        # File thông thường
        file_id = extract_file_id(url)
        if not file_id:
            logger.error("Không thể trích xuất file ID.")
            if progress_callback:
                progress_callback("❌ Link không hợp lệ hoặc không tìm thấy file ID.")
            return None
        download_url = url
        output_file = os.path.join(output_dir, file_id)

    if progress_callback:
        progress_callback(f"⬇️ Đang tải file từ Google Drive...")

    try:
        gdown.download(download_url, output=output_file, quiet=True)
        logger.info(f"Đã tải file: {output_file}")

        if not os.path.exists(output_file):
            # Tìm file được tạo với tên khác
            for f in os.listdir(output_dir):
                if f.startswith(file_id) or file_id in f:
                    output_file = os.path.join(output_dir, f)
                    break
            else:
                raise FileNotFoundError("File không được tạo sau khi tải.")

        if progress_callback:
            progress_callback("✅ Tải thành công!")

        return output_file

    except Exception as e:
        logger.exception("Lỗi khi tải file.")
        if progress_callback:
            progress_callback(f"❌ Lỗi: {str(e)}")
        return None


def download_youtube(
    url: str,
    output_dir: str = "./downloads",
    format_type: str = "mp4",
    progress_callback: Optional[Callable[[str], None]] = None,
) -> Optional[str]:
    """
    Tải video/audio từ YouTube.
    """
    os.makedirs(output_dir, exist_ok=True)

    try:
        if progress_callback:
            progress_callback("🔍 Đang lấy thông tin video YouTube...")

        # Tạo đối tượng YouTube
        yt = YouTube(url, on_progress_callback=on_progress)
        
        # Lấy thông tin video
        title = yt.title
        # Làm sạch tên file (xóa ký tự đặc biệt)
        safe_title = re.sub(r'[<>:"/\\|?*]', '', title)
        safe_title = safe_title.strip()[:100]

        if format_type == "mp3":
            if progress_callback:
                progress_callback(f"🎵 Đang tải audio: {title}")

            # Tải audio stream chất lượng cao nhất
            audio_stream = yt.streams.filter(only_audio=True).order_by('abr').desc().first()
            
            if not audio_stream:
                raise Exception("Không tìm thấy audio stream.")
            
            # Tải file tạm
            temp_file = os.path.join(output_dir, f"temp_{safe_title}.mp4")
            audio_stream.download(output_path=output_dir, filename=f"temp_{safe_title}.mp4")
            
            if progress_callback:
                progress_callback("🔄 Đang chuyển đổi sang MP3...")
            
            # Chuyển đổi sang MP3
            mp3_file = os.path.join(output_dir, f"{safe_title}.mp3")
            
            cmd = [
                'ffmpeg', '-i', temp_file,
                '-vn',
                '-acodec', 'libmp3lame',
                '-ab', '192k',
                '-ar', '44100',
                '-y',
                mp3_file
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            # Xóa file tạm
            if os.path.exists(temp_file):
                os.remove(temp_file)
            
            if result.returncode != 0:
                raise Exception(f"FFmpeg error: {result.stderr}")
            
            output_file = mp3_file

        else:  # mp4
            if progress_callback:
                progress_callback(f"🎬 Đang tải video: {title}")

            # Tải video stream chất lượng cao nhất
            video_stream = yt.streams.filter(progressive=True, file_extension='mp4').order_by('resolution').desc().first()
            
            if not video_stream:
                # Thử tải stream khác
                video_stream = yt.streams.filter(file_extension='mp4').first()
            
            if not video_stream:
                raise Exception("Không tìm thấy video stream.")
            
            output_file = os.path.join(output_dir, f"{safe_title}.mp4")
            video_stream.download(output_path=output_dir, filename=f"{safe_title}.mp4")

        # Kiểm tra file đã tải
        if not os.path.exists(output_file):
            raise FileNotFoundError("File không được tạo sau khi tải.")

        file_size = os.path.getsize(output_file)
        if progress_callback:
            progress_callback(f"✅ Tải thành công! ({file_size / (1024*1024):.1f} MB)")

        logger.info(f"Đã tải YouTube: {output_file}")
        return output_file

    except Exception as e:
        logger.exception("Lỗi khi tải YouTube.")
        if progress_callback:
            progress_callback(f"❌ Lỗi: {str(e)}")
        return None