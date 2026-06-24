import os
import sys
import logging
from dotenv import load_dotenv
from bot import setup_bot

def configure_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )

def main():
    load_dotenv()
    configure_logging()
    logger = logging.getLogger(__name__)
    
    token = os.getenv("BOT_TOKEN")
    if not token:
        logger.critical("Thiếu BOT_TOKEN!")
        sys.exit(1)
    
    app = setup_bot(token)
    logger.info("🤖 Bot đang khởi động...")
    app.run_polling(allowed_updates=["message"])

if __name__ == "__main__":
    main()