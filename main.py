import warnings
import urllib3

from gui import ProxyCheckerApp
from license_manager import LicenseManager
import logging
import os
import sys

warnings.filterwarnings('ignore', category=urllib3.exceptions.InsecureRequestWarning)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('proxy_master.log', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)

def main():
    logging.info("🚀 Запуск Proxy Master")
    
    try:
        # Инициализация менеджера лицензий
        license_manager = LicenseManager()
        
        # Проверка лицензии
        if not license_manager.initialize_license():
            logging.error("❌ Лицензия не действительна")
            sys.exit(1)
        
        # Запуск основного приложения
        logging.info("✅ Лицензия проверена, запуск GUI...")
        app = ProxyCheckerApp()
        
        # Инициализируем менеджер лицензий в GUI
        app.initialize_license_manager(license_manager)
        
        app.mainloop()
        
    except Exception as e:
        logging.error(f"❌ Критическая ошибка: {e}")
        sys.exit(1)
    finally:
        logging.info("🔚 Завершение работы Proxy Master")

if __name__ == "__main__":
    main()