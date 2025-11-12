import time
import logging
from .parsers.base_parser import BaseParser
from .parsers.custom_parser import CustomParser

import warnings
import urllib3
# Отключаем предупреждения о небезопасных HTTPS запросах
warnings.filterwarnings('ignore', category=urllib3.exceptions.InsecureRequestWarning)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class ProxyGrabber:
    def __init__(self, database):
        self.db = database
        self.base_parser = BaseParser()
        self.custom_parser = CustomParser()
        self.grabbed_count = 0
    
    def grab_from_sources(self, source_ids, progress_callback=None):
        """Граббинг прокси с источников"""
        total_grabbed = 0
        
        for source_id in source_ids:
            source = self.db.fetch_one("SELECT url, name, parser_type FROM sources WHERE id = ?", (source_id,))
            if not source:
                logging.warning(f"Источник с ID {source_id} не найден")
                continue
                
            url, name, parser_type = source
            
            if progress_callback:
                progress_callback(f"🌐 Загружаем прокси с: {name} ({url})")
            
            logging.info(f"Начинаем парсинг источника: {name} ({url}) с парсером: {parser_type}")
            
            grabbed = self._parse_source(url, parser_type, name)
            total_grabbed += grabbed
            
            if progress_callback:
                progress_callback(f"✅ С {name} получено {grabbed} прокси")
            
            logging.info(f"Завершен парсинг {name}: получено {grabbed} прокси")
            time.sleep(2)  # Задержка между запросами
        
        logging.info(f"Граббинг завершен. Всего получено: {total_grabbed} прокси")
        return total_grabbed
    
    def _parse_source(self, url, parser_type, source_name):
        """Парсинг источника в зависимости от типа"""
        try:
            logging.info(f"Парсим {url} с парсером {parser_type}")
            
            if parser_type == 'custom':
                # Используем умный кастомный парсер
                parsed_proxies = self.custom_parser.parse_example_site(url)
                logging.info(f"Кастомный парсер вернул {len(parsed_proxies)} прокси")
            else:
                # Для авто-парсера определяем тип сайта
                if any(site in url for site in ['geonode.com', '2ip.ru']):
                    # Для известных сайтов используем кастомный парсер
                    parsed_proxies = self.custom_parser.parse_example_site(url)
                    logging.info(f"Авто-определен кастомный парсер, найдено {len(parsed_proxies)} прокси")
                else:
                    # Для остальных используем базовый
                    proxy_strings = self.base_parser.parse_from_url(url)
                    logging.info(f"Базовый парсер нашел {len(proxy_strings)} строк прокси")
                    
                    parsed_proxies = []
                    for proxy_str in proxy_strings:
                        parsed = self.base_parser.parse_proxy(proxy_str)
                        if parsed:
                            parsed_proxies.append(parsed)
                    
                    logging.info(f"Успешно распарсено {len(parsed_proxies)} прокси из {len(proxy_strings)} строк")
            
            # Сохраняем прокси в БД
            count = self._save_proxies_to_db(parsed_proxies, source_name)
            return count
        
        except Exception as e:
            logging.error(f"Ошибка парсинга {url}: {e}")
            return 0
    
    def _save_proxies_to_db(self, parsed_proxies, source_name):
        """Сохранение распарсенных прокси в БД"""
        if not parsed_proxies:
            logging.warning(f"Нет прокси для сохранения из источника {source_name}")
            return 0
            
        count = 0
        saved_proxies = []
        
        for proxy_data in parsed_proxies:
            try:
                if len(proxy_data) == 4:  # ip, port, username, password
                    ip, port, username, password = proxy_data
                    
                    # Проверяем валидность данных
                    if not ip or not port:
                        continue
                    
                    # Проверяем, нет ли уже такого прокси
                    existing = self.db.fetch_one(
                        "SELECT id, is_valid FROM proxies WHERE ip = ? AND port = ?", 
                        (ip, port)
                    )
                    
                    if not existing:
                        # Сохраняем новый прокси как невалидный (будет проверен позже)
                        result = self.db.execute(
                            "INSERT INTO proxies (ip, port, username, password, is_valid) VALUES (?, ?, ?, ?, 0)",
                            (ip, port, username, password)
                        )
                        if result > 0:
                            count += 1
                            saved_proxies.append(f"{ip}:{port}")
                            logging.info(f"Добавлен прокси: {ip}:{port} из {source_name} (статус: не проверен)")
                        else:
                            logging.warning(f"Не удалось добавить прокси: {ip}:{port}")
                    else:
                        # Если прокси уже существует, обновляем его данные
                        existing_id, existing_valid = existing
                        if existing_valid == 0:
                            # Обновляем данные невалидного прокси
                            self.db.execute(
                                "UPDATE proxies SET username = ?, password = ?, last_checked = CURRENT_TIMESTAMP WHERE id = ?",
                                (username, password, existing_id)
                            )
                            logging.debug(f"Обновлен существующий прокси: {ip}:{port}")
                        else:
                            logging.debug(f"Прокси уже существует и валиден: {ip}:{port}")
            except Exception as e:
                logging.error(f"Ошибка сохранения прокси {proxy_data}: {e}")
                continue
        
        logging.info(f"Сохранено {count} новых прокси из {source_name}")
        if saved_proxies:
            logging.debug(f"Сохраненные прокси: {saved_proxies[:5]}{'...' if len(saved_proxies) > 5 else ''}")
        
        return count