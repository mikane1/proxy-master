import requests
import tempfile
import time
import os
import glob

from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

def is_valid_ip(ip):
    """Проверка валидности IP адреса"""
    if not ip or not isinstance(ip, str):
        return False
    
    parts = ip.split('.')
    if len(parts) != 4:
        return False
    
    for part in parts:
        if not part.isdigit():
            return False
        num = int(part)
        if num < 0 or num > 255:
            return False
    
    return True

def is_valid_port(port):
    """Проверка валидности порта"""
    if not port or not isinstance(port, str):
        return False
    
    if not port.isdigit():
        return False
    
    port_num = int(port)
    return 1 <= port_num <= 65535


def parse_git():
    req = requests.get("https://cdn.jsdelivr.net/gh/proxifly/free-proxy-list@main/proxies/all/data.txt").text.replace("http://", "").replace("socks4://", "").replace("socks5://", "")
    return req



def parse_proxy_list_org_selenium():
    """Парсинг прокси с помощью Selenium"""
    mass = []
    
    # Настройки Chrome
    chrome_options = Options()
    chrome_options.add_argument("--headless=new")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--window-size=1920,1080")
    chrome_options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    
    driver = None
    try:
        # Автоматическая установка ChromeDriver
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=chrome_options)
        
        for i in range(10):
        
            driver.get(f"https://proxy-list.org/russian/index.php?p={i + 1}")
            time.sleep(1) 
            
            proxies = driver.find_elements(By.CLASS_NAME, "proxy")
            print(f"{i + 1}0%")
            for k in proxies:
                mass.append(k.text)    
        
    except Exception as e:
        print(f"Ошибка Selenium: {e}")
    finally:
        if driver:
            driver.quit()
            
    unique_mass = list(set(mass))
    if "Прокси" in unique_mass:
        unique_mass.remove("Прокси")       
    
    return unique_mass



def parse_proxy_compass():
    """Исправленная версия парсинга proxycompass.com"""
    mass = []
    
    # Настройки Chrome для автоматического скачивания
    chrome_options = Options()
    chrome_options.add_argument("--headless=new")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--window-size=1920,1080")
    chrome_options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    
    # Настройки для скачивания файлов
    download_dir = tempfile.gettempdir()
    prefs = {
        "download.default_directory": download_dir,
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "safebrowsing.enabled": True
    }
    chrome_options.add_experimental_option("prefs", prefs)
    
    driver = None
    try:
        # Автоматическая установка ChromeDriver
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=chrome_options)
        
        print("Загружаем страницу proxycompass.com...")
        driver.get("https://proxycompass.com/free-proxies/europe/russia/")
        time.sleep(3)
        
        # Получаем список файлов до скачивания
        existing_files = set(glob.glob(os.path.join(download_dir, "proxies*.txt")))
        
        print("Нажимаем кнопку Download TXT...")
        download_btn = driver.find_element(By.CSS_SELECTOR, "button.btn.download-btn[onclick*='downloadProxies'][onclick*='txt']")
        driver.execute_script("arguments[0].click();", download_btn)
        
        print("Ждем скачивания файла...")
        
        # Ждем появления нового файла (до 30 секунд)
        new_file = None
        for i in range(30):
            time.sleep(1)
            current_files = set(glob.glob(os.path.join(download_dir, "proxies*.txt")))
            new_files = current_files - existing_files
            
            if new_files:
                new_file = list(new_files)[0]
                print(f"Файл скачан: {new_file}")
                break
            
            if i % 5 == 0:
                print(f"Ожидание... {i+1} сек")
        
        if new_file and os.path.exists(new_file):
            # Даем файлу время полностью записаться
            time.sleep(2)
            
            # Читаем прокси из файла
            with open(new_file, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line and ':' in line and not line.startswith('#'):
                        mass.append(line)
                        print(f"Добавлен прокси: {line}")
            
            # Удаляем временный файл
            os.remove(new_file)
            print("Временный файл удален")
            
        
    except Exception as e:
        print(f"Ошибка: {e}")

    
    finally:
        if driver:
            driver.quit()
    
    print(f"Всего найдено прокси: {len(mass)}")
    return mass



def parse_geonode_api():
    """Парсинг прокси с API Geonode с автоматическим определением страниц"""
    all_proxies = []
    base_url = "https://proxylist.geonode.com/api/proxy-list"
    
    # Параметры по умолчанию
    params = {
        "limit": 100,  # Максимальное количество на странице
        "page": 1,
        "sort_by": "lastChecked",
        "sort_type": "desc"
    }
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json"
    }
    
    try:
        print("Начинаем парсинг Geonode API...")
        
        # Сначала получаем первую страницу чтобы узнать общее количество
        print("Получаем информацию о количестве прокси...")
        response = requests.get(base_url, params=params, headers=headers, timeout=30)
        response.raise_for_status()
        
        data = response.json()
        total_proxies = data.get("total", 0)
        limit = data.get("limit", 100)
        
        # Вычисляем общее количество страниц
        total_pages = (total_proxies + limit - 1) // limit  # Округление вверх
        print(f"Всего прокси: {total_proxies}")
        print(f"Всего страниц: {total_pages}")
        
        # Парсим все страницы
        for page in range(1, total_pages + 1):
            try:
                params["page"] = page
                
                print(f"Парсим страницу {page}/{total_pages}...")
                response = requests.get(base_url, params=params, headers=headers, timeout=30)
                response.raise_for_status()
                
                page_data = response.json()
                proxies = page_data.get("data", [])
                
                if not proxies:
                    print(f"Страница {page} пустая, завершаем парсинг")
                    break
                
                # Обрабатываем прокси с текущей страницы
                page_proxies_count = 0
                for proxy_data in proxies:
                    ip = proxy_data.get("ip")
                    port = proxy_data.get("port")
                    
                    if ip and port:
                        # Формируем строку прокси
                        proxy_str = f"{ip}:{port}"
                        all_proxies.append(proxy_str)
                        page_proxies_count += 1
                
                print(f"Страница {page}: добавлено {page_proxies_count} прокси")
                
                # Небольшая задержка чтобы не нагружать API
                if page < total_pages:
                    time.sleep(0.5)
                    
            except requests.exceptions.RequestException as e:
                print(f"Ошибка при парсинге страницы {page}: {e}")
                continue
            except Exception as e:
                print(f"Неожиданная ошибка на странице {page}: {e}")
                continue
        
        print(f"Успешно спарсено {len(all_proxies)} прокси из {total_proxies}")
        
    except Exception as e:
        print(f"Ошибка при работе с API: {e}")
    
    return all_proxies


def parse_ipspeed_info():
    """Альтернативный метод с использованием Selenium"""
    
    mass = []
    
    chrome_options = Options()
    chrome_options.add_argument("--headless=new")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
    
    driver = None
    try:
        print("Загружаем через Selenium...")
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=chrome_options)
        
        driver.get("https://ipspeed.info/free-proxy.php")
        
        # Ждем загрузки
        import time
        time.sleep(5)
        
        # Получаем HTML
        html = driver.page_source
        soup = BeautifulSoup(html, 'html.parser')
        
        # Ищем таблицы
        tables = soup.find_all('table')
        print(f"Найдено таблиц через Selenium: {len(tables)}")
        
        for table in tables:
            rows = table.find_all('tr')
            for row in rows:
                cells = row.find_all(['td', 'th'])
                if len(cells) >= 4:
                    # Ищем IP и порт
                    for i in range(len(cells)):
                        text = cells[i].get_text(strip=True)
                        if is_valid_ip(text):
                            # Следующая ячейка может быть портом
                            if i + 1 < len(cells):
                                port_text = cells[i + 1].get_text(strip=True)
                                if is_valid_port(port_text):
                                    proxy = f"{text}:{port_text}"
                                    if proxy not in mass:
                                        mass.append(proxy)
                                        print(f"Добавлен: {proxy}")
        
        print(f"Через Selenium найдено: {len(mass)} прокси")
        
    except Exception as e:
        print(f"Ошибка Selenium: {e}")
    finally:
        if driver:
            driver.quit()
    
    return mass

