import sqlite3
import logging
import threading

class Database:
    def __init__(self, db_name):
        self.db_name = db_name
        self.conn = None
        self.cursor = None
        self._lock = threading.Lock()  # Блокировка для потокобезопасности
        self.init_db()
    
    def init_db(self):
        """Инициализация базы данных"""
        try:
            with self._lock:
                self.conn = sqlite3.connect(self.db_name, check_same_thread=False)
                self.cursor = self.conn.cursor()
                
                # Таблица для прокси
                self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS proxies (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ip TEXT NOT NULL,
                    port INTEGER NOT NULL,
                    username TEXT,
                    password TEXT,
                    country TEXT,
                    is_valid INTEGER DEFAULT -1,  -- -1=не проверен, 0=невалидный, 1=валидный
                    last_checked TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    protocol TEXT DEFAULT 'http',  -- http, socks4, socks5
                    response_time REAL,
                    real_ip TEXT
                )
            ''')
                
                # Таблица для источников
                self.cursor.execute('''
                    CREATE TABLE IF NOT EXISTS sources (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        url TEXT NOT NULL,
                        name TEXT,
                        is_active INTEGER DEFAULT 1,
                        parser_type TEXT DEFAULT 'auto'
                    )
                ''')
                
                self.conn.commit()
                logging.info("База данных инициализирована успешно")
        except Exception as e:
            logging.error(f"Ошибка инициализации БД: {e}")
    
    def execute(self, query, params=()):
        """Выполнение запроса"""
        try:
            with self._lock:
                self.cursor.execute(query, params)
                self.conn.commit()
                affected_rows = self.cursor.rowcount
                logging.debug(f"Запрос выполнен: {query[:50]}... | Затронуто строк: {affected_rows}")
                return affected_rows
        except Exception as e:
            logging.error(f"Ошибка выполнения запроса: {e}")
            logging.error(f"Запрос: {query}")
            logging.error(f"Параметры: {params}")
            return 0
    
    def execute_many(self, query, params_list):
        """Выполнение множественных запросов"""
        try:
            with self._lock:
                self.cursor.executemany(query, params_list)
                self.conn.commit()
                affected_rows = self.cursor.rowcount
                logging.debug(f"Выполнено множественных запросов: {len(params_list)} | Затронуто строк: {affected_rows}")
                return affected_rows
        except Exception as e:
            logging.error(f"Ошибка выполнения множественных запросов: {e}")
            return 0
    
    def fetch_all(self, query, params=()):
        """Получение всех результатов"""
        try:
            with self._lock:
                self.cursor.execute(query, params)
                results = self.cursor.fetchall()
                logging.debug(f"Получено {len(results)} записей")
                return results
        except Exception as e:
            logging.error(f"Ошибка получения данных: {e}")
            return []
    
    def fetch_one(self, query, params=()):
        """Получение одной строки"""
        try:
            with self._lock:
                self.cursor.execute(query, params)
                result = self.cursor.fetchone()
                return result
        except Exception as e:
            logging.error(f"Ошибка получения данных: {e}")
            return None
    
    def close(self):
        """Закрытие соединения с БД"""
        if self.conn:
            self.conn.close()
            logging.info("Соединение с БД закрыто")