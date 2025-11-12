import requests
from requests.adapters import HTTPAdapter
import re
import json
from bs4 import BeautifulSoup
import logging
from utils.anti_block import AntiBlockManager, random_delay

import warnings
import urllib3
# Отключаем предупреждения о небезопасных HTTPS запросах
warnings.filterwarnings('ignore', category=urllib3.exceptions.InsecureRequestWarning)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class BaseParser:
    def __init__(self):
        self.anti_block = AntiBlockManager()
        self.session = requests.Session()
        
        # Настраиваем повторные попытки
        retry_strategy = self.anti_block.setup_retry_strategy()
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        
        # Случайные заголовки
        self.session.headers.update(self.anti_block.get_random_headers())
    
    def parse_proxy(self, proxy_str):
        """Парсит строку прокси в формате ip:port или ip:port:user:pass"""
        try:
            # Убираем лишние пробелы и символы
            proxy_str = str(proxy_str).strip()
            
            # Разные форматы прокси
            patterns = [
                # ip:port:user:pass
                r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}):(\d+):([^:\s]+):([^:\s]+)',
                # ip:port
                r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}):(\d+)',
                # ip port (разделенные пробелом)
                r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})\s+(\d+)',
                # JSON формат с отдельными полями
                r'{"ip":\s*"([^"]+)",\s*"port":\s*"?(\d+)"?',
            ]
            
            for pattern in patterns:
                match = re.search(pattern, proxy_str)
                if match:
                    groups = match.groups()
                    ip = groups[0]
                    port = int(groups[1])
                    username = groups[2] if len(groups) > 2 else None
                    password = groups[3] if len(groups) > 3 else None
                    
                    # Валидация IP
                    if not self._is_valid_ip(ip):
                        continue
                        
                    # Валидация порта
                    if not (1 <= port <= 65535):
                        continue
                        
                    return ip, port, username, password
                    
        except Exception as e:
            logging.debug(f"Ошибка парсинга прокси '{proxy_str}': {e}")
        
        return None
    
    def _is_valid_ip(self, ip):
        """Проверка валидности IP адреса"""
        parts = ip.split('.')
        if len(parts) != 4:
            return False
        for part in parts:
            try:
                num = int(part)
                if num < 0 or num > 255:
                    return False
            except ValueError:
                return False
        return True
    
    def parse_from_url(self, url):
        """Умный парсинг прокси с URL с защитой от блокировок"""
        try:
            logging.info(f"Парсим URL: {url}")
            
            # Случайная задержка
            random_delay(1, 2)
            
            # Обновляем заголовки
            self.session.headers.update(self.anti_block.get_random_headers())
            
            response = self.session.get(url, timeout=30, verify=False)
            
            # Проверяем статус
            if response.status_code != 200:
                logging.warning(f"Сайт {url} вернул статус {response.status_code}")
                return []
            
            # Определяем тип контента
            content_type = response.headers.get('content-type', '').lower()
            
            if 'application/json' in content_type or 'api' in url:
                return self._parse_json_proxies(url, response.text)
            elif '2ip.ru' in url:
                return self.custom_parser.parse_2ip(url) if hasattr(self, 'custom_parser') else []
            else:
                return self._parse_html_proxies(response.text)
            
        except Exception as e:
            logging.error(f"Ошибка парсинга {url}: {e}")
            return []
    
    def _parse_json_proxies(self, url):
        """Парсинг JSON API с прокси"""
        try:
            response = self.session.get(url, timeout=30, verify=True)
            response.raise_for_status()
            
            data = response.json()
            proxies_found = set()
            
            # Разные форматы JSON API
            if 'data' in data:
                # Формат Geonode и подобные
                for proxy in data['data']:
                    if 'ip' in proxy and 'port' in proxy:
                        ip = proxy['ip']
                        port = proxy['port']
                        if self._is_valid_ip(ip) and 1 <= port <= 65535:
                            proxies_found.add(f"{ip}:{port}")
            
            elif isinstance(data, list):
                # Простой список прокси
                for proxy in data:
                    if isinstance(proxy, dict) and 'ip' in proxy and 'port' in proxy:
                        ip = proxy['ip']
                        port = proxy['port']
                        if self._is_valid_ip(ip) and 1 <= port <= 65535:
                            proxies_found.add(f"{ip}:{port}")
                    elif isinstance(proxy, str):
                        # Строковый формат
                        parsed = self.parse_proxy(proxy)
                        if parsed:
                            ip, port, _, _ = parsed
                            proxies_found.add(f"{ip}:{port}")
            
            # Также ищем прокси в текстовом виде в JSON (на всякий случай)
            json_text = json.dumps(data)
            text_proxies = self._extract_proxies_from_text(json_text)
            proxies_found.update(text_proxies)
            
            logging.info(f"JSON парсер нашел {len(proxies_found)} прокси")
            return list(proxies_found)
            
        except Exception as e:
            logging.error(f"Ошибка JSON парсинга {url}: {e}")
            return []
    
    def _parse_2ip_proxies(self, url):
        """Специальный парсер для 2ip.ru"""
        try:
            response = self.session.get(url, timeout=30, verify=False)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            proxies_found = set()
            
            # Ищем таблицу с прокси
            tables = soup.find_all('table')
            for table in tables:
                rows = table.find_all('tr')
                for row in rows[1:]:  # пропускаем заголовок
                    cells = row.find_all('td')
                    if len(cells) >= 2:
                        try:
                            # 2ip.ru обычно имеет IP в первом столбце, порт во втором
                            ip_cell = cells[0].get_text().strip()
                            port_cell = cells[1].get_text().strip()
                            
                            # Извлекаем IP и порт
                            ip_match = re.search(r'(\d+\.\d+\.\d+\.\d+)', ip_cell)
                            port_match = re.search(r'(\d+)', port_cell)
                            
                            if ip_match and port_match:
                                ip = ip_match.group(1)
                                port = int(port_match.group(1))
                                
                                if self._is_valid_ip(ip) and 1 <= port <= 65535:
                                    proxies_found.add(f"{ip}:{port}")
                        except (ValueError, IndexError) as e:
                            continue
            
            # Также ищем в тексте страницы
            text_proxies = self._extract_proxies_from_text(response.text)
            proxies_found.update(text_proxies)
            
            logging.info(f"2ip парсер нашел {len(proxies_found)} прокси")
            return list(proxies_found)
            
        except Exception as e:
            logging.error(f"Ошибка парсинга 2ip.ru {url}: {e}")
            return []
    
    def _parse_html_proxies(self, url):
        """Парсинг HTML страниц с прокси"""
        try:
            response = self.session.get(url, timeout=30, verify=False)
            response.raise_for_status()
            
            # Пробуем разные кодировки
            encodings = ['utf-8', 'windows-1251', 'cp1251', 'iso-8859-1', 'latin-1']
            content = None
            
            for encoding in encodings:
                try:
                    content = response.content.decode(encoding)
                    break
                except UnicodeDecodeError:
                    continue
            
            if content is None:
                content = response.text
            
            proxies_found = self._extract_proxies_from_text(content)
            
            # Дополнительный поиск в таблицах
            soup = BeautifulSoup(content, 'html.parser')
            
            # Ищем прокси в таблицах
            tables = soup.find_all('table')
            for table in tables:
                rows = table.find_all('tr')
                for row in rows:
                    text = row.get_text()
                    table_proxies = self._extract_proxies_from_text(text)
                    proxies_found.update(table_proxies)
            
            # Ищем в div и других контейнерах
            containers = soup.find_all(['div', 'pre', 'code', 'textarea'])
            for container in containers:
                text = container.get_text()
                container_proxies = self._extract_proxies_from_text(text)
                proxies_found.update(container_proxies)
            
            logging.info(f"HTML парсер нашел {len(proxies_found)} прокси")
            return list(proxies_found)
            
        except Exception as e:
            logging.error(f"Ошибка HTML парсинга {url}: {e}")
            return []
    
    def _extract_proxies_from_text(self, text):
        """Извлечение прокси из текста с улучшенными регулярками"""
        proxies = set()
        
        # Регулярные выражения для поиска прокси
        patterns = [
            r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}:\d{1,5}\b',  # ip:port
            r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}:\d{1,5}:\S+:\S+\b',  # ip:port:user:pass
            r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\s+\d{1,5}\b',  # ip port
            r'"ip":\s*"(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})",\s*"port":\s*"?(\d{1,5})"?',  # JSON формат
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, text)
            for match in matches:
                if isinstance(match, tuple):
                    # Если найдено несколько групп (ip и port отдельно)
                    if len(match) >= 2:
                        ip, port = match[0], match[1]
                        proxy_str = f"{ip}:{port}"
                    else:
                        continue
                else:
                    # Если найдена одна строка
                    proxy_str = match
                
                # Нормализуем формат
                if ' ' in proxy_str:  # ip port -> ip:port
                    parts = proxy_str.split()
                    if len(parts) >= 2:
                        ip, port = parts[0], parts[1]
                        proxy_str = f"{ip}:{port}"
                    else:
                        continue
                
                # Проверяем валидность перед добавлением
                parsed = self.parse_proxy(proxy_str)
                if parsed:
                    proxies.add(proxy_str)
        
        return list(proxies)