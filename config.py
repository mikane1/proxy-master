# Конфигурация приложения
class Config:
    DB_NAME = 'proxy_database.db'
    REQUEST_TIMEOUT = 5
    MAX_THREADS = 10
    MAX_GRAB_THREADS = 5
    THEME = "dark"
    COLOR_THEME = "blue"
    
    # URL для проверки прокси
    TEST_URLS = [
        {'url': 'http://httpbin.org/ip', 'type': 'json'},
        {'url': 'http://api.ipify.org?format=json', 'type': 'json'},
        {'url': 'https://api.myip.com', 'type': 'json'},
        {'url': 'http://ip-api.com/json', 'type': 'json'},
        {'url': 'https://www.google.com/favicon.ico', 'type': 'binary'}
    ]