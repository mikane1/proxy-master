import requests
import hashlib
import json
import logging
from datetime import datetime, timedelta
import tkinter as tk
from tkinter import messagebox, ttk
from security_fix import SecurityManager
import os
import uuid
import platform

class LicenseManager:
    def __init__(self):
        # Конфигурация Keygen.sh - ВАШИ ДАННЫЕ
        self.ACCOUNT_ID = "8cf7d21b-e08f-48fa-8358-e0d4df8402a4"
        self.PRODUCT_ID = "3e2e2453-3d0a-41f9-805c-e0c46f431a9e" 
        self.API_TOKEN = "prod-3ff162f65dbdb46c46209c9a717a361d2da9c2f9bd3e3e1361874e99d86d7f23v3"
        self.POLICY_ID = "940eea4c-956c-4b3c-a10c-81bda50f7f0c"
        
        # Базовый URL согласно документации
        self.BASE_URL = f"https://api.keygen.sh/v1/accounts/{self.ACCOUNT_ID}"
        
        # Заголовки согласно официальной документации
        self.headers = {
            "Authorization": f"Bearer {self.API_TOKEN}",
            "Content-Type": "application/vnd.api+json",
            "Accept": "application/vnd.api+json",
            "Keygen-Version": "1.2"
        }
        
        self.license_file = "license.json"
        self.trial_file = "trial.json"
        self.machine_file = "machine.json"
        self.license_data = None
        self.is_valid = False
        self.is_trial = False
        self.trial_days_left = 0
        self.machine_id = None
        
        # Настройка логирования
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s'
        )
        
        self.security = SecurityManager()
    
    def get_machine_fingerprint(self):
        """Создает уникальный fingerprint устройства"""
        try:
            components = [
                platform.node(),
                platform.machine(), 
                platform.processor(),
                str(uuid.getnode()),
            ]
            
            fingerprint_string = "|".join(components)
            fingerprint = hashlib.sha256(fingerprint_string.encode()).hexdigest()
            return fingerprint
        except Exception as e:
            logging.error(f"Ошибка создания fingerprint: {e}")
            return str(uuid.uuid4())
    
    def get_license_id_by_key(self, license_key):
        """Получение License ID по License Key"""
        try:
            url = f"{self.BASE_URL}/licenses/actions/validate-key"
            
            data = {
                "meta": {
                    "key": license_key
                }
            }
            
            response = requests.post(
                url, 
                headers=self.headers,
                json=data,
                timeout=10
            )
            
            if response.status_code == 200:
                result = response.json()
                license_id = result.get('data', {}).get('id')
                if license_id:
                    logging.info(f"✅ Найден License ID: {license_id} для ключа: {license_key}")
                    return license_id
                else:
                    logging.error(f"❌ Не удалось получить License ID для ключа: {license_key}")
                    return None
            else:
                logging.error(f"❌ Ошибка получения License ID: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            logging.error(f"❌ Ошибка при получении License ID: {e}")
            return None
    
    def activate_machine(self, license_key, license_id):
        """Активация устройства для лицензии"""
        try:
            fingerprint = self.get_machine_fingerprint()
            
            # URL для активации машины
            url = f"{self.BASE_URL}/machines"
            
            data = {
                "data": {
                    "type": "machines",
                    "attributes": {
                        "fingerprint": fingerprint,
                        "name": f"Proxy Master - {platform.node()}",
                        "platform": platform.system()
                    },
                    "relationships": {
                        "license": {
                            "data": {
                                "type": "licenses",
                                "id": license_id
                            }
                        }
                    }
                }
            }
            
            logging.info(f"Активация устройства для лицензии: {license_key}")
            logging.info(f"License ID: {license_id}")
            logging.info(f"Fingerprint: {fingerprint}")
            
            response = requests.post(
                url, 
                headers=self.headers,
                json=data,
                timeout=10
            )
            
            logging.info(f"Статус ответа активации: {response.status_code}")
            
            if response.status_code == 201:
                result = response.json()
                self.machine_id = result['data']['id']
                
                # Сохраняем ID машины
                machine_data = {
                    'machine_id': self.machine_id,
                    'fingerprint': fingerprint,
                    'license_key': license_key,
                    'license_id': license_id,
                    'activated_at': datetime.now().isoformat()
                }
                
                with open(self.machine_file, 'w') as f:
                    json.dump(machine_data, f, indent=2)
                
                logging.info(f"✅ Устройство активировано! Machine ID: {self.machine_id}")
                return True
            elif response.status_code == 422:
                # Устройство уже активировано - это нормально
                logging.info("ℹ️ Устройство уже было активировано ранее")
                return True
            else:
                logging.error(f"❌ Ошибка активации устройства: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            logging.error(f"❌ Ошибка активации устройства: {e}")
            return False
    
    def load_machine_data(self):
        """Загрузка данных об активированном устройстве"""
        try:
            if os.path.exists(self.machine_file):
                with open(self.machine_file, 'r') as f:
                    return json.load(f)
            return None
        except Exception as e:
            logging.error(f"Ошибка загрузки данных устройства: {e}")
            return None
    
    def validate_license_online(self, license_key):
        """Онлайн проверка лицензии через Keygen.sh API с активацией устройства"""
        try:
            fingerprint = self.get_machine_fingerprint()
            
            # Сначала получаем License ID
            license_id = self.get_license_id_by_key(license_key)
            if not license_id:
                logging.error("❌ Не удалось получить License ID")
                return False
            
            # Проверяем, активировано ли уже устройство
            machine_data = self.load_machine_data()
            needs_activation = True
            
            if machine_data and machine_data.get('license_key') == license_key:
                if machine_data.get('fingerprint') == fingerprint:
                    self.machine_id = machine_data.get('machine_id')
                    needs_activation = False
                    logging.info(f"✅ Устройство уже активировано: {self.machine_id}")
            
            # Если устройство не активировано, активируем его
            if needs_activation:
                if not self.activate_machine(license_key, license_id):
                    logging.error("❌ Не удалось активировать устройство")
                    return False
            
            # Теперь проверяем лицензию с fingerprint
            url = f"{self.BASE_URL}/licenses/actions/validate-key"
            
            data = {
                "meta": {
                    "key": license_key,
                    "scope": {
                        "fingerprint": fingerprint
                    }
                }
            }
            
            logging.info(f"Финальная проверка лицензии: {license_key}")
            logging.info(f"Fingerprint: {fingerprint}")
            
            response = requests.post(
                url, 
                headers=self.headers,
                json=data,
                timeout=10
            )
            
            logging.info(f"Статус ответа: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                
                # Проверяем валидность
                if data.get('meta', {}).get('valid', False):
                    license_info = data.get('data', {})
                    attributes = license_info.get('attributes', {})
                    
                    self.license_data = {
                        'license_key': license_key,
                        'license_id': license_id,
                        'fingerprint': fingerprint,
                        'expiry_date': attributes.get('expiry'),
                        'status': attributes.get('status'),
                        'last_validated': datetime.now().isoformat(),
                        'machine_id': self.machine_id
                    }
                    
                    self._save_license_data()
                    self.is_valid = True
                    self.is_trial = False
                    
                    # Удаляем файл пробного периода, если он есть
                    if os.path.exists(self.trial_file):
                        os.remove(self.trial_file)
                    
                    logging.info("✅ Лицензия валидна и активирована!")
                    return True
                else:
                    error = data.get('meta', {}).get('detail', 'Неизвестная ошибка')
                    logging.error(f"❌ Лицензия не валидна: {error}")
                    return False
            else:
                error_msg = f"HTTP {response.status_code}"
                try:
                    error_data = response.json()
                    errors = error_data.get('errors', [{}])
                    if errors:
                        error_msg = errors[0].get('detail', error_msg)
                except:
                    pass
                
                logging.error(f"❌ Ошибка проверки лицензии: {error_msg}")
                return False
            
        except requests.exceptions.RequestException as e:
            logging.error(f"❌ Сетевая ошибка при проверке лицензии: {e}")
            return False
        except Exception as e:
            logging.error(f"❌ Неожиданная ошибка при проверке лицензии: {e}")
            return False
    
    def create_license_test(self):
        """Тестовый метод для создания лицензии (для разработки)"""
        try:
            url = f"{self.BASE_URL}/licenses"
            
            data = {
                "data": {
                    "type": "licenses",
                    "attributes": {
                        "name": "Test License - Proxy Master",
                        "metadata": {
                            "created_by": "proxy_master_app",
                            "created_at": datetime.now().isoformat()
                        }
                    },
                    "relationships": {
                        "policy": {
                            "data": {
                                "type": "policies", 
                                "id": self.POLICY_ID
                            }
                        }
                    }
                }
            }
            
            logging.info(f"Создание лицензии...")
            
            response = requests.post(url, headers=self.headers, json=data, timeout=10)
            
            if response.status_code == 201:
                result = response.json()
                license_key = result['data']['attributes']['key']
                license_id = result['data']['id']
                
                print("✅ Тестовая лицензия создана!")
                print(f"🔑 Ключ: {license_key}")
                print(f"📋 ID: {license_id}")
                
                return license_key
            else:
                print(f"❌ Ошибка создания: {response.status_code}")
                print(f"Ответ: {response.text}")
                return None
                
        except Exception as e:
            print(f"❌ Ошибка: {e}")
            return None
    
    def list_licenses(self):
        """Получить список всех лицензий (для администрирования)"""
        try:
            url = f"{self.BASE_URL}/licenses"
            
            response = requests.get(url, headers=self.headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                licenses = data.get('data', [])
                
                print(f"\n📋 Найдено лицензий: {len(licenses)}")
                
                for license in licenses:
                    attrs = license['attributes']
                    license_id = license['id']
                    print(f"🔑 {attrs['key']} | Статус: {attrs['status']} | ID: {license_id}")
                
                return licenses
            else:
                print(f"❌ Ошибка: {response.status_code}")
                return []
                
        except Exception as e:
            print(f"❌ Ошибка: {e}")
            return []
    
    def test_connection(self):
        """Тестирование подключения к Keygen.sh"""
        print("🔍 Тестирование подключения к Keygen.sh...")
        print(f"Account ID: {self.ACCOUNT_ID}")
        print(f"Product ID: {self.PRODUCT_ID}")
        print(f"API Token: {self.API_TOKEN[:10]}...")
        print()
        
        # 1. Получение списка лицензий
        print("1. Получение списка лицензий...")
        print("-" * 40)
        licenses = self.list_licenses()
        
        # 2. Создание тестовой лицензии
        print("\n2. Создание тестовой лицензии...")
        print("-" * 40)
        test_license = self.create_license_test()
        
        # 3. Проверка существующей лицензии
        print("\n3. Проверка существующей лицензии...")
        print("-" * 40)
        if licenses:
            existing_license = licenses[0]['attributes']['key']
            print(f"Проверка лицензии: {existing_license}")
            result = self.validate_license_online(existing_license)
            print(f"✅ Лицензия валидна: {result}")
    
    def _parse_datetime(self, datetime_str):
        """Парсинг datetime строки с учетом временных зон"""
        try:
            if not datetime_str:
                return None
            
            # Заменяем Z на +00:00 для корректного парсинга
            if datetime_str.endswith('Z'):
                datetime_str = datetime_str[:-1] + '+00:00'
            
            return datetime.fromisoformat(datetime_str)
        except Exception as e:
            logging.error(f"Ошибка парсинга даты {datetime_str}: {e}")
            return None
    
    def validate_license_offline(self):
        """Оффлайн проверка с безопасностью"""
        # Сначала проверяем безопасность файлов
        if not self.security.run_security_checks():
            logging.warning("❌ Обнаружена попытка взлома файлов лицензии!")
            return False
        
        # Затем выполняем обычную оффлайн проверку
        try:
            if not os.path.exists(self.license_file):
                return False
            
            # Загружаем данные через безопасный метод
            saved_data = self.security.load_secure_license()
            if not saved_data:
                return False
            
            current_fingerprint = self.get_machine_fingerprint()
            if saved_data.get('fingerprint') != current_fingerprint:
                logging.warning("Fingerprint устройства изменился")
                return False
            
            expiry_str = saved_data.get('expiry_date')
            if expiry_str:
                expiry_date = self._parse_datetime(expiry_str)
                if expiry_date:
                    now_utc = datetime.utcnow().replace(tzinfo=None)
                    expiry_date_naive = expiry_date.replace(tzinfo=None)
                    
                    if now_utc > expiry_date_naive:
                        logging.warning("Лицензия истекла")
                        return False
            
            last_validated_str = saved_data.get('last_validated')
            if last_validated_str:
                last_validated = self._parse_datetime(last_validated_str)
                if last_validated:
                    now_utc = datetime.utcnow().replace(tzinfo=None)
                    last_validated_naive = last_validated.replace(tzinfo=None)
                    
                    if now_utc - last_validated_naive > timedelta(days=7):
                        logging.warning("Требуется онлайн проверка (прошло более 7 дней)")
                        return False
            
            self.license_data = saved_data
            self.is_valid = True
            self.is_trial = False
            logging.info("✅ Оффлайн проверка лицензии успешна")
            return True
            
        except Exception as e:
            logging.error(f"Ошибка оффлайн проверки: {e}")
            return False
    
    def initialize_trial(self):
        """Инициализация пробного периода"""
        try:
            # Если есть активная лицензия, не используем пробный период
            if self.is_valid and not self.is_trial:
                return False
                
            if os.path.exists(self.trial_file):
                with open(self.trial_file, 'r') as f:
                    trial_data = json.load(f)
                
                start_date_str = trial_data['start_date']
                start_date = self._parse_datetime(start_date_str)
                if start_date:
                    now_utc = datetime.utcnow().replace(tzinfo=None)
                    start_date_naive = start_date.replace(tzinfo=None)
                    days_passed = (now_utc - start_date_naive).days
                    self.trial_days_left = max(0, 7 - days_passed)
                    
                    if self.trial_days_left > 0:
                        self.is_trial = True
                        self.is_valid = True
                        return True
                return False
            else:
                # Создаем новый пробный период только если нет лицензии
                if not os.path.exists(self.license_file):
                    trial_data = {
                        'start_date': datetime.now().isoformat(),
                        'fingerprint': self.get_machine_fingerprint(),
                        'trial_days': 7
                    }
                    with open(self.trial_file, 'w') as f:
                        json.dump(trial_data, f, indent=2)
                    
                    self.trial_days_left = 7
                    self.is_trial = True
                    self.is_valid = True
                    return True
                return False
                
        except Exception as e:
            logging.error(f"Ошибка инициализации пробного периода: {e}")
            return False
    
    def _save_license_data(self):
        """Сохранение с защитой"""
        if not self.security.save_secure_license(self.license_data):
            # Если не удалось сохранить безопасно, сохраняем обычным способом
            super()._save_license_data()
    
    def show_license_window(self, parent_window=None):
        """Окно управления лицензией"""
        license_window = tk.Toplevel()
        license_window.title("Управление лицензией - Proxy Master")
        license_window.geometry("700x600")
        license_window.resizable(False, False)
        
        if parent_window:
            license_window.transient(parent_window)
            license_window.grab_set()
        
        # Центрируем окно
        license_window.update_idletasks()
        x = (license_window.winfo_screenwidth() // 2) - (700 // 2)
        y = (license_window.winfo_screenheight() // 2) - (600 // 2)
        license_window.geometry(f"700x600+{x}+{y}")
        
        # Стили
        title_font = ("Arial", 18, "bold")
        section_font = ("Arial", 12, "bold")
        text_font = ("Arial", 10)
        button_font = ("Arial", 10, "bold")
        
        # Заголовок
        title_label = tk.Label(
            license_window, 
            text="🔐 Управление лицензией Proxy Master", 
            font=title_font,
            pady=20
        )
        title_label.pack()
        
        # Фрейм для статуса
        status_frame = tk.Frame(license_window, relief=tk.GROOVE, bd=2)
        status_frame.pack(pady=10, padx=20, fill=tk.X)
        
        # Текущий статус
        status_text = tk.Text(status_frame, height=4, width=70, font=text_font, wrap=tk.WORD)
        status_text.pack(pady=10, padx=10, fill=tk.BOTH)
        
        license_info = self.get_license_info()
        
        if license_info['valid']:
            if license_info['type'] == 'Лицензия':
                status_content = f"""
✅ ЛИЦЕНЗИЯ АКТИВИРОВАНА

• Тип: {license_info['type']}
• Срок действия: {license_info['expiry_date']}
• Осталось дней: {license_info['days_left']}
• Статус: Активна

🎉 Доступны все функции программы!
                """
            else:
                status_content = f"""
🆓 ПРОБНЫЙ ПЕРИОД

• Тип: {license_info['type']}
• Осталось дней: {license_info['days_left']}
• Истекает: {license_info['expiry_date']}

⚠️ Ограниченный доступ к функциям
                """
        else:
            status_content = """
❌ ЛИЦЕНЗИЯ НЕ АКТИВНА

• Статус: Не активирована
• Доступ: Пробный период истек

🔑 Для доступа ко всем функциям активируйте лицензию
            """
        
        status_text.insert(tk.END, status_content)
        status_text.config(state=tk.DISABLED)
        
        # Фрейм для активации
        activation_frame = tk.LabelFrame(license_window, text=" Активация лицензии ", font=section_font)
        activation_frame.pack(pady=15, padx=20, fill=tk.X)
        
        # Инструкция
        instruction_text = tk.Text(activation_frame, height=6, width=70, font=text_font, wrap=tk.WORD)
        instruction_text.pack(pady=10, padx=10, fill=tk.BOTH)
        
        instruction_content = f"""
Для активации программы:

1. Получите лицензионный ключ по email: kladmenandsofter@proton.me
2. Введите ключ в поле ниже
3. Нажмите "Активировать"

Система автоматически активирует ваше устройство.

🌐 Поддержка: kladmenandsofter@proton.me
📧 Ваш ID устройства: {self.get_machine_fingerprint()}
        """
        
        instruction_text.insert(tk.END, instruction_content)
        instruction_text.config(state=tk.DISABLED)
        
        # Поле для ввода ключа
        key_frame = tk.Frame(activation_frame)
        key_frame.pack(pady=15, padx=10, fill=tk.X)
        
        tk.Label(key_frame, text="Лицензионный ключ:", font=text_font).pack(anchor=tk.W)
        
        license_var = tk.StringVar()
        license_entry = tk.Entry(
            key_frame, 
            textvariable=license_var, 
            font=("Arial", 12), 
            width=50
        )
        license_entry.pack(pady=8, fill=tk.X, ipady=5)
        
        # Статус активации
        status_var = tk.StringVar(value="Введите лицензионный ключ")
        status_label = tk.Label(
            key_frame, 
            textvariable=status_var,
            font=("Arial", 9),
            fg="gray"
        )
        status_label.pack(anchor=tk.W)
        
        # Кнопки активации
        button_frame = tk.Frame(activation_frame)
        button_frame.pack(pady=10)
        
        def activate_license():
            license_key = license_var.get().strip()
            if not license_key:
                status_var.set("❌ Введите лицензионный ключ")
                return
            
            status_var.set("🔍 Активация устройства и проверка лицензии...")
            license_window.update()
            
            if self.validate_license_online(license_key):
                status_var.set("✅ Лицензия активирована!")
                messagebox.showinfo("Успех", 
                    "Программа успешно активирована!\n\n"
                    "Ваше устройство зарегистрировано.\n"
                    "Теперь доступны все функции:\n"
                    "• Неограниченное количество потоков\n"
                    "• Все парсеры\n"
                    "• Приоритетная поддержка")
                license_window.destroy()
            else:
                status_var.set("❌ Ошибка активации")
                messagebox.showerror("Ошибка", 
                    "Не удалось активировать лицензию!\n\n"
                    "Возможные причины:\n"
                    "• Неверный лицензионный ключ\n"
                    "• Лицензия уже используется на другом устройстве\n"
                    "• Проблемы с подключением к интернету\n"
                    "• Истек срок действия лицензии")
        
        activate_btn = tk.Button(
            button_frame, 
            text="🎯 Активировать лицензию", 
            command=activate_license,
            bg="#4CAF50",
            fg="white",
            font=button_font,
            width=20,
            height=2
        )
        activate_btn.pack(side=tk.LEFT, padx=5)
        
        # Фрейм с информацией о функциях
        features_frame = tk.LabelFrame(license_window, text=" Сравнение функций ", font=section_font)
        features_frame.pack(pady=15, padx=20, fill=tk.X)
        
        # Таблица сравнения
        tree = ttk.Treeview(features_frame, columns=('Feature', 'Trial', 'Full'), show='headings', height=8)
        tree.heading('Feature', text='Функция')
        tree.heading('Trial', text='Пробная версия')
        tree.heading('Full', text='Полная версия')
        
        tree.column('Feature', width=250)
        tree.column('Trial', width=150)
        tree.column('Full', width=150)
        
        features = [
            ('Проверка прокси', '✅ До 100', '✅ Без ограничений'),
            ('Количество потоков', '🔒 До 10', '✅ До 100'),
            ('Все парсеры', '🔒 0 из 5', '✅ Все парсеры'),
            ('Экспорт данных', '✅ Basic', '✅ Full'),
            ('Авто-проверка', '🔒 Ограничено', '✅ Полная'),
            ('Приоритетная поддержка', '❌ Нет', '✅ Да'),
        ]
        
        for feature in features:
            tree.insert('', tk.END, values=feature)
        
        tree.pack(pady=10, padx=10, fill=tk.BOTH)
        
        # Кнопка закрытия
        def close_window():
            license_window.destroy()
        
        close_btn = tk.Button(
            license_window, 
            text="Закрыть", 
            command=close_window,
            bg="#78909C",
            fg="white",
            font=button_font,
            width=15,
            height=1
        )
        close_btn.pack(pady=15)
        
        # Фокус на поле ввода
        license_entry.focus_set()
        license_window.bind('<Return>', lambda e: activate_license())
        
        # Ждем закрытия окна
        if parent_window:
            parent_window.wait_window(license_window)
        
        return self.is_valid
    
    def initialize_license(self):
        """Инициализация и проверка лицензии - ИСПРАВЛЕННАЯ ВЕРСИЯ"""
        logging.info("Проверка лицензии...")
        
        # Сначала пробуем оффлайн проверку лицензии
        if self.validate_license_offline():
            logging.info("✅ Лицензия валидна (оффлайн проверка)")
            self.is_valid = True
            self.is_trial = False
            return True
        
        # Если оффлайн проверка не удалась, пробуем онлайн проверку
        if os.path.exists(self.license_file):
            try:
                with open(self.license_file, 'r') as f:
                    saved_data = json.load(f)
                license_key = saved_data.get('license_key')
                if license_key:
                    logging.info("🔄 Пробуем онлайн проверку сохраненной лицензии...")
                    if self.validate_license_online(license_key):
                        logging.info("✅ Лицензия валидна (онлайн проверка)")
                        self.is_valid = True
                        self.is_trial = False
                        return True
            except Exception as e:
                logging.error(f"Ошибка при онлайн проверке сохраненной лицензии: {e}")
        
        # Пробуем пробный период только если нет активной лицензии
        if self.initialize_trial():
            logging.info(f"✅ Используется пробный период, осталось дней: {self.trial_days_left}")
            return True
        
        # Если ничего не работает, показываем окно лицензии
        logging.info("Требуется активация")
        result = self.show_license_window()
        if result:
            self.is_valid = True
            self.is_trial = False
        return result
    
    def get_license_info(self):
        """Получение информации о лицензии - ИСПРАВЛЕННАЯ ВЕРСИЯ"""
        if self.is_valid and self.license_data:
            expiry_str = self.license_data.get('expiry_date')
            if expiry_str:
                try:
                    expiry_date = self._parse_datetime(expiry_str)
                    if expiry_date:
                        now_utc = datetime.utcnow().replace(tzinfo=None)
                        expiry_date_naive = expiry_date.replace(tzinfo=None)
                        days_left = (expiry_date_naive - now_utc).days
                        
                        return {
                            'valid': True,
                            'type': 'Лицензия',
                            'expiry_date': expiry_date_naive.strftime('%d.%m.%Y'),
                            'days_left': max(0, days_left),
                            'status': self.license_data.get('status', 'active')
                        }
                except Exception as e:
                    logging.error(f"Ошибка при расчете дней лицензии: {e}")
            
            return {
                'valid': True,
                'type': 'Лицензия',
                'expiry_date': 'Неизвестно',
                'days_left': 0,
                'status': self.license_data.get('status', 'active')
            }
        
        # Проверяем пробный период
        if self.is_trial:
            return {
                'valid': True,
                'type': 'Пробный период',
                'expiry_date': (datetime.now() + timedelta(days=self.trial_days_left)).strftime('%d.%m.%Y'),
                'days_left': self.trial_days_left,
                'status': 'trial'
            }
        
        return {'valid': False}
    
    def is_feature_available(self, feature_name):
        """Проверка доступности функции"""
        license_info = self.get_license_info()
        
        if not license_info['valid']:
            return False
        
        # Для лицензии все функции доступны
        if license_info['type'] == 'Лицензия':
            return True
        
        # Для пробного периода ограничения
        if license_info['type'] == 'Пробный период':
            feature_limits = {
                'max_threads': 10,
                'max_proxies_check': 1000,
                'builtin_parsers': False,
                'advanced_parsers': False,
                'auto_validation': False,
                'export_full': False,
            }
            
            return feature_limits.get(feature_name, False)
        
        return False
