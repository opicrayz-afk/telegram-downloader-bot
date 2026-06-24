"""
bot.py - Telegram Bot xử lý lệnh tải file Google Drive và YouTube.
"""

import os
import asyncio
import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from telegram.constants import ParseMode
from downloader import download_file, download_youtube, is_youtube_url

logger = logging.getLogger(__name__)

# Giới hạn file gửi qua Telegram (50MB)
MAX_TELEGRAM_FILE_SIZE = 50 * 1024 * 1024  # 50 MB

# Thư mục tải file mặc định
DOWNLOAD_DIR = os.getenv("DOWNLOAD_DIR", "./downloads")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Lệnh /start: Giới thiệu bot."""
    await update.message.reply_text(
        "🤖 *Multi Downloader Bot*\n\n"
        "Tải file từ Google Drive và YouTube!\n"
        "Gõ `/hd` để xem hướng dẫn chi tiết.\n\n"
        "*Lệnh nhanh:*\n"
        "• `/dl` - Tải Google Drive\n"
        "• `/mp3` - Tải MP3 YouTube\n"
        "• `/mp4` - Tải MP4 YouTube",
        parse_mode=ParseMode.MARKDOWN,
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Lệnh /hd: Hướng dẫn sử dụng chi tiết."""
    help_text = (
        "📌 *HƯỚNG DẪN SỬ DỤNG BOT*\n\n"
        
        "🔵 *TẢI TỪ GOOGLE DRIVE:*\n"
        "▪️ `/dl <link>` - Tải file từ link chia sẻ\n"
        "▪️ Hỗ trợ link chia sẻ hoặc file ID\n"
        "▪️ Google Docs/Sheets/Slides tự động xuất Office (docx, xlsx, pptx)\n"
        "▪️ File >50MB sẽ lưu trên server và thông báo đường dẫn\n\n"
        
        "🔴 *TẢI TỪ YOUTUBE:*\n"
        "▪️ `/mp4 <link>` - Tải video MP4 chất lượng cao\n"
        "▪️ `/mp3 <link>` - Tải audio MP3 (chất lượng 192kbps)\n"
        "▪️ Hỗ trợ: youtube.com/watch, youtu.be, youtube.com/shorts\n\n"
        
        "💡 *VÍ DỤ:*\n"
        "• `/dl https://drive.google.com/file/d/1abc123/view`\n"
        "• `/mp4 https://www.youtube.com/watch?v=dQw4w9WgXcQ`\n"
        "• `/mp3 https://youtu.be/dQw4w9WgXcQ`\n\n"
        
        "⚠️ *LƯU Ý:*\n"
        "• File Google Drive phải được chia sẻ công khai\n"
        "• Video YouTube phải không bị giới hạn độ tuổi\n"
        "• File >50MB không thể gửi qua Telegram Bot\n"
        "• MP3 yêu cầu ffmpeg (đã có sẵn trên Replit)\n\n"
        
        "🆘 *Cần hỗ trợ?* Liên hệ @admin"
    )
    await update.message.reply_text(help_text, parse_mode=ParseMode.MARKDOWN)


async def download_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Lệnh /dl: Tải file từ Google Drive."""
    user = update.effective_user
    message = update.message.text.strip()
    parts = message.split(maxsplit=1)

    if len(parts) < 2:
        await update.message.reply_text(
            "❌ Vui lòng cung cấp link Google Drive.\n"
            "Ví dụ: `/dl https://drive.google.com/file/d/...`\n"
            "Gõ `/hd` để xem hướng dẫn.",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    url = parts[1].strip()
    logger.info(f"User {user.id} yêu cầu tải Google Drive: {url}")

    status_msg = await update.message.reply_text("⏳ Đang kiểm tra link...")

    async def progress_callback(message_text: str):
        try:
            await status_msg.edit_text(message_text)
        except Exception:
            pass

    loop = asyncio.get_running_loop()
    file_path = await loop.run_in_executor(
        None,
        lambda: download_file(
            url,
            output_dir=DOWNLOAD_DIR,
            progress_callback=lambda msg: asyncio.run_coroutine_threadsafe(
                progress_callback(msg), loop
            ).result() if loop.is_running() else None,
        ),
    )

    if not file_path:
        await status_msg.edit_text("❌ Tải file thất bại. Kiểm tra link hoặc quyền truy cập.\nGõ `/hd` để được trợ giúp.")
        return

    await send_file_to_user(update, status_msg, file_path, user)


async def mp4_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Lệnh /mp4: Tải video từ YouTube."""
    await youtube_download_handler(update, context, "mp4")


async def mp3_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Lệnh /mp3: Tải audio từ YouTube."""
    await youtube_download_handler(update, context, "mp3")


async def youtube_download_handler(update: Update, context: ContextTypes.DEFAULT_TYPE, format_type: str) -> None:
    """Xử lý tải YouTube cho cả mp4 và mp3."""
    user = update.effective_user
    message = update.message.text.strip()
    parts = message.split(maxsplit=1)

    if len(parts) < 2:
        emoji = "🎬" if format_type == "mp4" else "🎵"
        await update.message.reply_text(
            f"❌ Vui lòng cung cấp link YouTube.\n"
            f"Ví dụ: `/{format_type} https://www.youtube.com/watch?v=...`\n"
            f"Gõ `/hd` để xem hướng dẫn.",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    url = parts[1].strip()
    
    # Kiểm tra URL YouTube
    if not is_youtube_url(url):
        await update.message.reply_text(
            "❌ Link không phải YouTube hợp lệ.\n"
            "Link hợp lệ: `youtube.com/watch?v=...` hoặc `youtu.be/...`",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    emoji = "🎬" if format_type == "mp4" else "🎵"
    logger.info(f"User {user.id} yêu cầu tải YouTube ({format_type}): {url}")
    status_msg = await update.message.reply_text(f"⏳ {emoji} Đang kết nối YouTube...")

    async def progress_callback(message_text: str):
        try:
            await status_msg.edit_text(message_text)
        except Exception:
            pass

    loop = asyncio.get_running_loop()
    file_path = await loop.run_in_executor(
        None,
        lambda: download_youtube(
            url,
            output_dir=DOWNLOAD_DIR,
            format_type=format_type,
            progress_callback=lambda msg: asyncio.run_coroutine_threadsafe(
                progress_callback(msg), loop
            ).result() if loop.is_running() else None,
        ),
    )

    if not file_path:
        await status_msg.edit_text(
            "❌ Tải thất bại. Có thể do:\n"
            "• Link không tồn tại hoặc video bị xóa\n"
            "• Video bị giới hạn độ tuổi\n"
            "• Định dạng không được hỗ trợ\n"
            "Gõ `/hd` để được trợ giúp."
        )
        return

    await send_file_to_user(update, status_msg, file_path, user)


async def send_file_to_user(update: Update, status_msg, file_path: str, user) -> None:
    """Gửi file cho user hoặc thông báo nếu file quá lớn."""
    try:
        file_size = os.path.getsize(file_path)
    except OSError:
        await status_msg.edit_text("❌ Không thể đọc file đã tải.")
        return

    if file_size <= MAX_TELEGRAM_FILE_SIZE:
        await status_msg.edit_text("📤 Đang gửi file...")
        try:
            with open(file_path, "rb") as f:
                await update.message.reply_document(
                    document=f,
                    filename=os.path.basename(file_path),
                    caption=f"✅ {os.path.basename(file_path)}",
                )
            await status_msg.delete()
            logger.info(f"Đã gửi file {file_path} cho user {user.id}")
        except Exception as e:
            logger.exception("Lỗi khi gửi file.")
            await status_msg.edit_text(f"❌ Lỗi khi gửi file: {e}")
    else:
        # File quá lớn
        file_size_mb = file_size / (1024 * 1024)
        await status_msg.edit_text(
            f"⚠️ *File quá lớn để gửi qua Telegram!*\n\n"
            f"📁 Tên file: `{os.path.basename(file_path)}`\n"
            f"📦 Kích thước: *{file_size_mb:.2f} MB*\n"
            f"⚠️ Giới hạn Telegram Bot: *50 MB*\n\n"
            f"💡 *Giải pháp:*\n"
            f"• Tải file có dung lượng nhỏ hơn\n"
            f"• Chia nhỏ file trước khi tải\n"
            f"• Liên hệ @admin để lấy file trực tiếp",
            parse_mode=ParseMode.MARKDOWN,
        )


def setup_bot(token: str) -> Application:
    """Khởi tạo và cấu hình bot."""
    app = Application.builder().token(token).build()

    # Đăng ký các handler
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("hd", help_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("dl", download_command))
    app.add_handler(CommandHandler("download", download_command))
    app.add_handler(CommandHandler("mp4", mp4_command))
    app.add_handler(CommandHandler("mp3", mp3_command))

    return app