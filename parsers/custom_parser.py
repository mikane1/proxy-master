from .base_parser import BaseParser
import requests
import logging
import json
import re

import warnings
import urllib3
# Отключаем предупреждения о небезопасных HTTPS запросах
warnings.filterwarnings('ignore', category=urllib3.exceptions.InsecureRequestWarning)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class CustomParser(BaseParser):
    """
    Кастомные парсеры для конкретных сайтов
    """
    
    def parse_geonode(self, url):
        """Специальный парсер для Geonode.com"""
        try:
            logging.info(f"Используем кастомный парсер Geonode для: {url}")
            
            response = self.session.get(url, timeout=30, verify=False)
            response.raise_for_status()
            
            # Проверяем, что ответ действительно JSON
            content_type = response.headers.get('content-type', '').lower()
            if 'application/json' not in content_type:
                logging.warning(f"Geonode вернул не JSON: {content_type}")
                # Пробуем распарсить как текст
                return self._parse_geonode_text(response.text)
            
            data = response.json()
            proxies = []
            
            # Разные возможные структуры Geonode
            if 'data' in data:
                # Новый формат Geonode
                for proxy in data['data']:
                    proxies.extend(self._extract_proxy_from_geonode_item(proxy))
            elif isinstance(data, list):
                # Старый формат Geonode
                for proxy in data:
                    proxies.extend(self._extract_proxy_from_geonode_item(proxy))
            else:
                # Пробуем найти прокси в любых полях
                logging.warning(f"Неизвестная структура Geonode JSON: {list(data.keys())}")
                proxies.extend(self._search_proxies_in_dict(data))
            
            logging.info(f"Geonode парсер вернул {len(proxies)} прокси")
            return proxies
            
        except json.JSONDecodeError as e:
            logging.error(f"Geonode: Ошибка декодирования JSON: {e}")
            # Пробуем распарсить как текст
            return self._parse_geonode_text(response.text)
        except Exception as e:
            logging.error(f"Ошибка в Geonode парсере: {e}")
            return []

    def _extract_proxy_from_geonode_item(self, proxy_item):
        """Извлечение прокси из элемента Geonode"""
        proxies = []
        try:
            # Пробуем разные возможные ключи
            ip = None
            port = None
            
            if 'ip' in proxy_item:
                ip = proxy_item['ip']
            elif 'IP' in proxy_item:
                ip = proxy_item['IP']
            
            if 'port' in proxy_item:
                port = proxy_item['port']
            elif 'Port' in proxy_item:
                port = proxy_item['Port']
            
            # Если нашли IP и порт
            if ip and port:
                if isinstance(port, str):
                    try:
                        port = int(port)
                    except ValueError:
                        return proxies
                
                if self._is_valid_ip(ip) and 1 <= port <= 65535:
                    proxies.append((ip, port, None, None))
                    logging.debug(f"Geonode: найден прокси {ip}:{port}")
            
        except Exception as e:
            logging.debug(f"Ошибка обработки элемента Geonode: {e}")
        
        return proxies

    def _parse_geonode_text(self, text):
        """Парсинг Geonode как текста"""
        proxies = []
        try:
            # Ищем прокси в текстовом формате
            proxy_strings = self._extract_proxies_from_text(text)
            for proxy_str in proxy_strings:
                parsed = self.parse_proxy(proxy_str)
                if parsed:
                    proxies.append(parsed)
            
            logging.info(f"Geonode текстовый парсер нашел {len(proxies)} прокси")
        except Exception as e:
            logging.error(f"Ошибка текстового парсинга Geonode: {e}")
        
        return proxies

    def _search_proxies_in_dict(self, data):
        """Рекурсивный поиск прокси в словаре"""
        proxies = []
        
        def search_recursive(obj):
            if isinstance(obj, dict):
                # Проверяем, есть ли IP и port в этом словаре
                if 'ip' in obj and 'port' in obj:
                    ip = obj['ip']
                    port = obj['port']
                    if self._is_valid_ip(ip) and 1 <= port <= 65535:
                        proxies.append((ip, port, None, None))
                
                # Рекурсивно ищем в значениях
                for value in obj.values():
                    search_recursive(value)
                    
            elif isinstance(obj, list):
                for item in obj:
                    search_recursive(item)
        
        search_recursive(data)
        return proxies
    
    def parse_2ip(self, url):
        """Специальный парсер для 2ip.ru с обходом блокировок"""
        try:
            logging.info(f"Используем кастомный парсер 2ip для: {url}")
            
            # Добавляем дополнительные заголовки для обхода блокировок
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                'Accept-Language': 'ru-RU,ru;q=0.8,en-US;q=0.5,en;q=0.3',
                'Accept-Encoding': 'gzip, deflate, br',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
                'Sec-Fetch-Dest': 'document',
                'Sec-Fetch-Mode': 'navigate',
                'Sec-Fetch-Site': 'none',
                'Cache-Control': 'max-age=0',
            }
            
            response = self.session.get(url, timeout=30, verify=False, headers=headers)
            
            # Если получили 503, пробуем с другой стратегией
            if response.status_code == 503:
                logging.warning("2ip вернул 503, пробуем альтернативный подход...")
                return self._parse_2ip_alternative()
            
            response.raise_for_status()
            
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(response.content, 'html.parser')
            proxies = []
            
            # Ищем в разных возможных местах
            proxies.extend(self._parse_2ip_table(soup))
            proxies.extend(self._parse_2ip_text(soup))
            
            logging.info(f"2ip парсер вернул {len(proxies)} прокси")
            return proxies
            
        except Exception as e:
            logging.error(f"Ошибка в 2ip парсере: {e}")
            return []

    def _parse_2ip_table(self, soup):
        """Парсинг таблиц 2ip"""
        proxies = []
        
        # Пробуем разные селекторы таблиц
        table_selectors = [
            'table.proxy__t',
            'table.proxy-tbl',
            'table',
            '.proxy-list table',
            '.proxylist table'
        ]
        
        for selector in table_selectors:
            tables = soup.select(selector)
            for table in tables:
                rows = table.find_all('tr')
                for row in rows[1:]:  # пропускаем заголовок
                    cells = row.find_all('td')
                    if len(cells) >= 2:
                        try:
                            ip_text = cells[0].get_text().strip()
                            port_text = cells[1].get_text().strip()
                            
                            # Извлекаем IP
                            ip_match = re.search(r'(\d+\.\d+\.\d+\.\d+)', ip_text)
                            if ip_match:
                                ip = ip_match.group(1)
                                
                                # Извлекаем порт
                                port_match = re.search(r'(\d+)', port_text)
                                if port_match:
                                    port = int(port_match.group(1))
                                    
                                    if self._is_valid_ip(ip) and 1 <= port <= 65535:
                                        proxies.append((ip, port, None, None))
                                        logging.debug(f"2ip таблица: найден прокси {ip}:{port}")
                        except Exception as e:
                            logging.debug(f"Ошибка обработки строки 2ip таблицы: {e}")
                            continue
        
        return proxies

    def _parse_2ip_text(self, soup):
        """Парсинг текста 2ip"""
        proxies = []
        
        # Ищем прокси в тексте страницы
        text = soup.get_text()
        proxy_strings = self._extract_proxies_from_text(text)
        
        for proxy_str in proxy_strings:
            parsed = self.parse_proxy(proxy_str)
            if parsed:
                proxies.append(parsed)
        
        return proxies

    def _parse_2ip_alternative(self):
        """Альтернативный метод для 2ip когда основной не работает"""
        try:
            # Пробуем другие URL 2ip
            alternative_urls = [
                'https://2ip.ru/proxy/',
                'https://2ip.io/proxy/',
                'https://2ip.ua/proxy/'
            ]
            
            for alt_url in alternative_urls:
                try:
                    response = self.session.get(alt_url, timeout=10, verify=False)
                    if response.status_code == 200:
                        from bs4 import BeautifulSoup
                        soup = BeautifulSoup(response.content, 'html.parser')
                        proxies = self._parse_2ip_table(soup)
                        if proxies:
                            logging.info(f"Альтернативный 2ip URL {alt_url} вернул {len(proxies)} прокси")
                            return proxies
                except:
                    continue
            
            return []
        except Exception as e:
            logging.error(f"Ошибка альтернативного парсинга 2ip: {e}")
            return []
    
    def parse_example_site(self, url):
        """
        Умный парсер который определяет сайт автоматически
        """
        try:
            if 'geonode.com' in url:
                return self.parse_geonode(url)
            elif '2ip.ru' in url:
                return self.parse_2ip(url)
            else:
                # Для остальных используем базовый парсер
                proxy_strings = self.parse_from_url(url)
                parsed_proxies = []
                for proxy_str in proxy_strings:
                    parsed = self.parse_proxy(proxy_str)
                    if parsed:
                        parsed_proxies.append(parsed)
                return parsed_proxies
                
        except Exception as e:
            logging.error(f"Ошибка в кастомном парсере для {url}: {e}")
            return []
    
    # ДОБАВЛЯЙТЕ ВАШИ МЕТОДЫ ПАРСИНГА ЗДЕСЬ
    # def parse_freeproxylist(self, url):
    #     # ваш парсер для freeproxylist
    #     pass
    
    # def parse_proxyscrape(self, url):
    #     # ваш парсер для proxyscrape
    #     pass