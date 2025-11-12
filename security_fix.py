# security_fix.py
import hashlib
import json
import os
import logging
from datetime import datetime, timedelta

class SecurityManager:
    def __init__(self):
        self.license_file = "license.json"
        self.trial_file = "trial.json" 
        self.machine_file = "machine.json"
        # ИЗМЕНИТЕ ЭТОТ КЛЮЧ НА СВОЙ СЕКРЕТНЫЙ!
        self.salt = "milk"
    
    def _parse_datetime(self, datetime_str):
        """Парсинг datetime строки"""
        try:
            if not datetime_str:
                return None
            
            if datetime_str.endswith('Z'):
                datetime_str = datetime_str[:-1] + '+00:00'
            
            return datetime.fromisoformat(datetime_str)
        except Exception as e:
            logging.error(f"Ошибка парсинга даты {datetime_str}: {e}")
            return None
    
    def validate_license_file(self):
        """Проверяет целостность license.json"""
        if not os.path.exists(self.license_file):
            return True
        
        try:
            with open(self.license_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Если файл уже зашифрован (содержит хеш), пропускаем проверку
            if '_integrity_hash' in data:
                return True
            
            # Проверяем обязательные поля
            required_fields = ['license_key', 'fingerprint', 'last_validated']
            for field in required_fields:
                if field not in data:
                    logging.warning(f"Отсутствует обязательное поле: {field}")
                    return False
            
            # Проверяем дату истечения (не больше 2 лет)
            if 'expiry_date' in data:
                expiry_str = data['expiry_date']
                expiry_date = self._parse_datetime(expiry_str)
                if expiry_date:
                    max_allowed_date = datetime.utcnow().replace(tzinfo=None) + timedelta(days=365*2)
                    if expiry_date.replace(tzinfo=None) > max_allowed_date:
                        logging.warning("Срок лицензии подозрительно большой")
                        return False
            
            return True
            
        except Exception as e:
            logging.error(f"Ошибка проверки license.json: {e}")
            return False
    
    def validate_trial_file(self):
        """Проверяет целостность trial.json"""
        if not os.path.exists(self.trial_file):
            return True
        
        try:
            with open(self.trial_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Если файл уже зашифрован, пропускаем проверку
            if '_integrity_hash' in data:
                return True
            
            # Проверяем разумность trial_days (не больше 30 дней)
            if 'trial_days' in data and data['trial_days'] > 30:
                logging.warning("Пробный период подозрительно большой")
                return False
            
            # Проверяем дату начала (не раньше года назад)
            if 'start_date' in data:
                start_str = data['start_date']
                start_date = self._parse_datetime(start_str)
                if start_date:
                    min_allowed_date = datetime.now() - timedelta(days=365)
                    if start_date < min_allowed_date:
                        logging.warning("Дата начала пробного периода подозрительно старая")
                        return False
            
            return True
            
        except Exception as e:
            logging.error(f"Ошибка проверки trial.json: {e}")
            return False
    
    def encrypt_data(self, data):
        """Простое шифрование данных"""
        try:
            key = self.salt
            encrypted = {}
            for k, v in data.items():
                if isinstance(v, str):
                    # Простое XOR-шифрование
                    encrypted_str = ''.join(chr(ord(c) ^ ord(key[i % len(key)])) for i, c in enumerate(v))
                    encrypted[k] = encrypted_str
                else:
                    encrypted[k] = v
            return encrypted
        except Exception as e:
            logging.error(f"Ошибка шифрования: {e}")
            return data
    
    def decrypt_data(self, data):
        """Расшифровка данных"""
        try:
            key = self.salt
            decrypted = {}
            for k, v in data.items():
                if isinstance(v, str):
                    # XOR-расшифрование
                    decrypted_str = ''.join(chr(ord(c) ^ ord(key[i % len(key)])) for i, c in enumerate(v))
                    decrypted[k] = decrypted_str
                else:
                    decrypted[k] = v
            return decrypted
        except Exception as e:
            logging.error(f"Ошибка расшифровки: {e}")
            return data
    
    def save_secure_license(self, license_data):
        """Сохраняет лицензию с защитой"""
        try:
            # Шифруем чувствительные данные
            encrypted_data = self.encrypt_data(license_data)
            
            # Добавляем хеш для проверки целостности
            content_str = json.dumps(encrypted_data, sort_keys=True)
            content_hash = hashlib.sha256((content_str + self.salt).encode()).hexdigest()
            encrypted_data['_integrity_hash'] = content_hash
            
            with open(self.license_file, 'w', encoding='utf-8') as f:
                json.dump(encrypted_data, f, indent=2)
            
            logging.info("✅ Лицензия сохранена с защитой")
            return True
        except Exception as e:
            logging.error(f"Ошибка безопасного сохранения лицензии: {e}")
            return False
    
    def load_secure_license(self):
        """Загружает и проверяет лицензию"""
        if not os.path.exists(self.license_file):
            return None
        
        try:
            with open(self.license_file, 'r', encoding='utf-8') as f:
                encrypted_data = json.load(f)
            
            # Если файл не зашифрован, возвращаем как есть
            if '_integrity_hash' not in encrypted_data:
                return encrypted_data
            
            # Проверяем целостность
            stored_hash = encrypted_data.pop('_integrity_hash')
            content_str = json.dumps(encrypted_data, sort_keys=True)
            content_hash = hashlib.sha256((content_str + self.salt).encode()).hexdigest()
            
            if stored_hash != content_hash:
                logging.warning("❌ Обнаружено повреждение файла лицензии!")
                return None
            
            # Расшифровываем данные
            decrypted_data = self.decrypt_data(encrypted_data)
            return decrypted_data
            
        except Exception as e:
            logging.error(f"Ошибка загрузки защищенной лицензии: {e}")
            return None
    
    def run_security_checks(self):
        """Запускает все проверки безопасности"""
        try:
            checks = [
                self.validate_license_file(),
                self.validate_trial_file()
            ]
            
            if not all(checks):
                logging.warning("🚨 Обнаружена попытка взлома! Файлы будут удалены.")
                # Удаляем поврежденные файлы
                for file in [self.license_file, self.trial_file]:
                    if os.path.exists(file):
                        os.remove(file)
                        logging.info(f"Удален поврежденный файл: {file}")
                return False
            
            return True
        except Exception as e:
            logging.error(f"Ошибка проверки безопасности: {e}")
            return False