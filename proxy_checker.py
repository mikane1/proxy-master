import requests
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from config import Config

import warnings
import urllib3
# Отключаем предупреждения о небезопасных HTTPS запросах
warnings.filterwarnings('ignore', category=urllib3.exceptions.InsecureRequestWarning)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class ProxyChecker:
    def __init__(self, timeout=10):
        self.timeout = timeout
        self.test_urls = Config.TEST_URLS
    
    def detect_proxy_type(self, ip, port):
        """Автоматическое определение типа прокси"""
        proxy_types = ['http', 'socks5', 'socks4']
        
        for proxy_type in proxy_types:
            try:
                if self._test_proxy_type(ip, port, proxy_type):
                    return proxy_type
            except:
                continue
        
        return 'http'  # По умолчанию HTTP
    
    def _test_proxy_type(self, ip, port, proxy_type):
        """Тестирование конкретного типа прокси"""
        try:
            if proxy_type == 'http':
                proxy_str = f"http://{ip}:{port}"
                proxies = {'http': proxy_str, 'https': proxy_str}
            elif proxy_type == 'socks5':
                proxy_str = f"socks5://{ip}:{port}"
                proxies = {'http': proxy_str, 'https': proxy_str}
            elif proxy_type == 'socks4':
                proxy_str = f"socks4://{ip}:{port}"
                proxies = {'http': proxy_str, 'https': proxy_str}
            
            test_url = 'http://httpbin.org/ip'
            response = requests.get(
                test_url, 
                proxies=proxies, 
                timeout=5,
                verify=False
            )
            
            return response.status_code == 200
        except:
            return False
    
    def check_proxy(self, proxy_data):
        """Проверяет валидность прокси с автоопределением типа"""
        ip, port, username, password = proxy_data
        
        # Автоматически определяем тип прокси
        proxy_type = self.detect_proxy_type(ip, port)
        
        # Формируем прокси строку в зависимости от типа и авторизации
        if username and password:
            if proxy_type == 'http':
                proxy_str = f"http://{username}:{password}@{ip}:{port}"
            else:
                proxy_str = f"{proxy_type}://{username}:{password}@{ip}:{port}"
        else:
            if proxy_type == 'http':
                proxy_str = f"http://{ip}:{port}"
            else:
                proxy_str = f"{proxy_type}://{ip}:{port}"
        
        proxies = {
            'http': proxy_str,
            'https': proxy_str
        }
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        
        for test in self.test_urls:
            try:
                start_time = time.time()
                
                if test['type'] == 'json':
                    response = requests.get(
                        test['url'], 
                        proxies=proxies, 
                        timeout=self.timeout,
                        headers=headers,
                        verify=False
                    )
                    
                    if response.status_code == 200:
                        data = response.json()
                        response_time = round((time.time() - start_time) * 1000, 2)
                        
                        # Получаем реальный IP
                        real_ip = self._extract_ip(data, test['url'])
                        if real_ip:
                            return proxy_data, True, real_ip, response_time, proxy_type
                
                elif test['type'] == 'binary':
                    response = requests.get(
                        test['url'],
                        proxies=proxies,
                        timeout=self.timeout,
                        headers=headers,
                        verify=False
                    )
                    
                    if response.status_code == 200:
                        response_time = round((time.time() - start_time) * 1000, 2)
                        return proxy_data, True, ip, response_time, proxy_type
                        
            except Exception as e:
                continue
        
        return proxy_data, False, None, None, proxy_type
    
    def _extract_ip(self, data, url):
        """Извлекает IP из JSON ответа"""
        try:
            if 'httpbin.org' in url and 'origin' in data:
                return data['origin']
            elif 'ipify.org' in url and 'ip' in data:
                return data['ip']
            elif 'myip.com' in url and 'ip' in data:
                return data['ip']
            elif 'ip-api.com' in url and 'query' in data:
                return data['query']
        except:
            pass
        return None
    
    def check_batch(self, proxies, max_workers=20, callback=None):
        """Проверка списка прокси"""
        valid_proxies = []
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_proxy = {executor.submit(self.check_proxy, proxy): proxy for proxy in proxies}
            
            for future in as_completed(future_to_proxy):
                # Теперь получаем 5 значений
                proxy_data, is_valid, real_ip, response_time, proxy_type = future.result()
                
                if callback:
                    # Передаем 5 аргументов в callback
                    callback(proxy_data, is_valid, real_ip, response_time, proxy_type)
                
                if is_valid:
                    valid_proxies.append((proxy_data, real_ip, response_time, proxy_type))
        
        return valid_proxies