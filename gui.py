import customtkinter as ctk
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading
from datetime import datetime
import requests
import re
from database import Database
from proxy_checker import ProxyChecker
from proxy_grabber import ProxyGrabber
from config import Config
import logging

class ProxyCheckerApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        # Инициализация менеджера лицензий (будет установлен позже)
        self.license_manager = None
        
        self.title("Proxy Master - Ultimate Proxy Tool | by kladmenandsofter@proton.me")
        self.geometry("1600x900")
        self.minsize(1600, 900)
        
        # Убираем полноэкранный режим
        self.resizable(True, True)
        
        # Инициализация компонентов
        self.db = Database(Config.DB_NAME)
        self.checker = ProxyChecker()
        self.grabber = ProxyGrabber(self.db)
        
        # Переменные для отслеживания прогресса
        self.checking = False
        self.grabbing = False
        self.total_proxies = 0
        self.checked_count = 0
        self.valid_count = 0
        self.invalid_count = 0
        
        # Создание интерфейса
        self.create_widgets()
        self.create_faq_window()
        
    def create_widgets(self):
        """Создание интерфейса"""
        # Создание вкладок
        self.tabview = ctk.CTkTabview(self)
        self.tabview.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Вкладки
        self.tab1 = self.tabview.add("🔍 Checker")
        self.tab2 = self.tabview.add("🌐 Grabber") 
        self.tab3 = self.tabview.add("📊 Valid Proxies")
        self.tab4 = self.tabview.add("⚙ Settings")
        
        self.setup_tab1()
        self.setup_tab2()
        self.setup_tab3()
        self.setup_tab4()
        
        # Кнопка FAQ в главном окне
        self.faq_btn = ctk.CTkButton(
            self, 
            text="❓ FAQ", 
            command=self.show_faq,
            fg_color="transparent", 
            border_width=2, 
            text_color=("gray10", "#DCE4EE"),
            width=80
        )
        self.faq_btn.place(x=20, y=20)
        
    def initialize_license_manager(self, license_manager):
        """Инициализация менеджера лицензий после создания GUI"""
        self.license_manager = license_manager
        self.setup_license_ui()
        self.apply_license_restrictions()
        
    def setup_license_ui(self):
        """Настройка UI элементов лицензии"""
        # Добавляем кнопку лицензии в главное окно (рядом с FAQ)
        self.license_btn = ctk.CTkButton(
            self, 
            text="🔐 Лицензия", 
            command=self.show_license_info,
            fg_color="transparent", 
            border_width=2,
            text_color=("gray10", "#DCE4EE"),
            width=100
        )
        # Размещаем кнопку лицензии справа от кнопки FAQ
        self.license_btn.place(x=110, y=20)
        
        # Если менеджер лицензий не загружен, делаем кнопку неактивной
        if not hasattr(self, 'license_manager') or self.license_manager is None:
            self.license_btn.configure(state="disabled", text="🔐 Лицензия (ошибка)")

    def show_license_info(self):
        """Показать информацию о лицензии"""
        if hasattr(self, 'license_manager') and self.license_manager is not None:
            # Передаем self как родительское окно
            self.license_manager.show_license_window(self)
            # Обновляем ограничения после активации
            self.apply_license_restrictions()
        else:
            messagebox.showerror("Ошибка", "Менеджер лицензий не загружен")

    def apply_license_restrictions(self):
        """Применяет ограничения в зависимости от лицензии"""
        # Безопасная проверка
        if not hasattr(self, 'license_manager') or self.license_manager is None:
            return
        
        license_info = self.license_manager.get_license_info()
        
        if license_info['valid']:
            if license_info['type'] == 'Пробный период':
                # Ограничения для пробного периода
                if hasattr(self, 'threads_var'):
                    self.threads_var.set("10")  # Макс 10 потоков
                if hasattr(self, 'threads_combo'):
                    self.threads_combo.configure(state="disabled")
                
                # ❌ ПОЛНАЯ БЛОКИРОВКА ВСТРОЕННЫХ ПАРСЕРОВ
                if hasattr(self, 'parse_all_btn'):
                    self.parse_all_btn.configure(
                        state="disabled",
                        text="🔒 Запустить все парсеры",
                        fg_color="gray"
                    )
                
                # Обновляем статус парсеров
                if hasattr(self, 'parsers_status'):
                    self.parsers_status.configure(
                        text="🔒 Доступно только в полной версии",
                        text_color="red"
                    )
                
                # Показываем уведомление о пробном периоде
                self.show_trial_notification(license_info['days_left'])
            else:
                # Полная версия - снимаем все ограничения
                if hasattr(self, 'threads_combo'):
                    self.threads_combo.configure(state="normal")
                if hasattr(self, 'parse_all_btn'):
                    self.parse_all_btn.configure(
                        state="normal", 
                        text="🎯 Запустить все парсеры",
                        fg_color="#9b59b6"
                    )
                
                # Обновляем статус парсеров
                if hasattr(self, 'parsers_status'):
                    self.parsers_status.configure(
                        text="✅ Все парсеры разблокированы!",
                        text_color="green"
                    )

    def show_trial_notification(self, days_left):
        """Показывает уведомление о пробном периоде"""
        if days_left <= 3:
            messagebox.showwarning(
                "Пробный период истекает",
                f"Пробный период закончится через {days_left} дней!\n\n"
                "Для продолжения работы активируйте полную версию."
            )

    def check_license_for_action(self, action_name, show_warning=True):
        """Проверяет доступность действия по лицензии"""
        # Безопасная проверка
        if not hasattr(self, 'license_manager') or self.license_manager is None:
            if show_warning:
                messagebox.showerror("Ошибка", "Система лицензирования не загружена")
            return False
        
        license_info = self.license_manager.get_license_info()
        
        if not license_info['valid']:
            if show_warning:
                messagebox.showerror(
                    "Лицензия не активна",
                    "Для использования этой функции требуется активация программы."
                )
            return False
        
        if license_info['type'] == 'Пробный период':
            # Проверяем конкретные ограничения
            if action_name == "many_threads" and hasattr(self, 'threads_var') and int(self.threads_var.get()) > 10:
                if show_warning:
                    messagebox.showwarning(
                        "Ограничение пробной версии",
                        "Пробная версия ограничена 10 потоками.\n\n"
                        "Активируйте полную версию для снятия ограничений."
                    )
                    self.threads_var.set("10")
                return False
            
            elif action_name == "builtin_parsers":
                if show_warning:
                    messagebox.showwarning(
                        "Премиум функция", 
                        "🚫 Встроенные парсеры доступны только в полной версии!\n\n"
                        "В пробной версии вы можете:\n"
                        "• Использовать базовые парсеры (Geonode, 2IP)\n"  
                        "• Добавлять свои источники\n"
                        "• Проверять прокси\n\n"
                        "Активируйте лицензию для разблокировки всех парсеров!"
                    )
                return False
            
            elif action_name == "advanced_parsers":
                if show_warning:
                    messagebox.showwarning(
                        "Ограничение пробной версии", 
                        "Расширенные парсеры доступны только в полной версии."
                    )
                return False
        
        return True
        
    def check_database_state(self):
        """Проверка состояния базы данных"""
        try:
            # Проверяем общее количество прокси
            total_proxies = self.db.fetch_one("SELECT COUNT(*) FROM proxies")[0]
            valid_proxies = self.db.fetch_one("SELECT COUNT(*) FROM proxies WHERE is_valid = 1")[0]
            invalid_proxies = self.db.fetch_one("SELECT COUNT(*) FROM proxies WHERE is_valid = 0")[0]
            
            # Обновляем список стран и таблицу
            self.load_country_list()
            self.refresh_proxy_table()
            
            message = (f"📊 Состояние БД:\n"
                    f"• Всего прокси: {total_proxies}\n"
                    f"• Валидных: {valid_proxies}\n"
                    f"• Невалидных: {invalid_proxies}\n"
                    f"\nТаблица и фильтры обновлены!")
            
            messagebox.showinfo("Состояние БД", message)
            
            return total_proxies
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось проверить БД: {str(e)}")
            return 0
        
    def copy_valid_proxies(self):
        """Копирование только валидных прокси"""
        try:
            proxies = self.db.fetch_all("SELECT ip, port, username, password FROM proxies WHERE is_valid = 1")
            
            proxy_texts = []
            for proxy in proxies:
                ip, port, username, password = proxy
                if username and password:
                    proxy_texts.append(f"{ip}:{port}:{username}:{password}")
                else:
                    proxy_texts.append(f"{ip}:{port}")
            
            if proxy_texts:
                self.clipboard_clear()
                self.clipboard_append('\n'.join(proxy_texts))
                messagebox.showinfo("Успех", f"Скопировано {len(proxy_texts)} валидных прокси")
            else:
                messagebox.showwarning("Внимание", "Нет валидных прокси для копирования")
                
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось скопировать прокси: {str(e)}")

    def export_valid_proxies(self):
        """Экспорт только валидных прокси"""
        try:
            from tkinter import filedialog
            file_path = filedialog.asksaveasfilename(
                title="Экспорт валидных прокси",
                defaultextension=".txt",
                filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
            )
            
            if file_path:
                proxies = self.db.fetch_all("SELECT ip, port, username, password FROM proxies WHERE is_valid = 1")
                
                with open(file_path, 'w', encoding='utf-8') as f:
                    for proxy in proxies:
                        ip, port, username, password = proxy
                        if username and password:
                            f.write(f"{ip}:{port}:{username}:{password}\n")
                        else:
                            f.write(f"{ip}:{port}\n")
                
                messagebox.showinfo("Успех", f"Экспортировано {len(proxies)} валидных прокси")
                
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось экспортировать прокси: {str(e)}")
        
    def setup_tab1(self):
        """Настройка вкладки Proxy Checker"""
        # Левая панель - ввод данных
        left_frame = ctk.CTkFrame(self.tab1)
        left_frame.pack(side="left", fill="both", expand=True, padx=10, pady=10)
        
        ctk.CTkLabel(left_frame, text="Proxy Checker", font=ctk.CTkFont(size=20, weight="bold")).pack(pady=10)
        
        # Область для ввода прокси
        ctk.CTkLabel(left_frame, text="Введите прокси (каждый с новой строки):").pack(anchor="w", pady=(10,5))
        self.proxy_text = scrolledtext.ScrolledText(left_frame, height=10, font=("Consolas", 10))
        self.proxy_text.pack(fill="both", expand=True, pady=5)
        
        # Кнопка загрузки из файла
        self.load_btn = ctk.CTkButton(left_frame, text="📁 Загрузить из файла", command=self.load_from_file)
        self.load_btn.pack(pady=5)
        
        # Настройки проверки
        settings_frame = ctk.CTkFrame(left_frame)
        settings_frame.pack(fill="x", pady=10)
        
        ctk.CTkLabel(settings_frame, text="Настройки проверки:", font=ctk.CTkFont(weight="bold")).pack(anchor="w", pady=5)
        
        # Выбор источника проверки
        self.check_source = ctk.StringVar(value="text")
        ctk.CTkRadioButton(settings_frame, text="Только из текста", variable=self.check_source, value="text").pack(anchor="w")
        ctk.CTkRadioButton(settings_frame, text="Только из БД", variable=self.check_source, value="db").pack(anchor="w")
        ctk.CTkRadioButton(settings_frame, text="Текст + БД", variable=self.check_source, value="both").pack(anchor="w")
        
        # Таймаут
        timeout_frame = ctk.CTkFrame(settings_frame)
        timeout_frame.pack(fill="x", pady=5)
        ctk.CTkLabel(timeout_frame, text="Таймаут (сек):").pack(side="left")
        self.timeout_var = ctk.StringVar(value="10")
        timeout_combo = ctk.CTkComboBox(timeout_frame, values=["5", "10", "15", "20"], variable=self.timeout_var)
        timeout_combo.pack(side="left", padx=5)
        
        # Количество потоков
        threads_frame = ctk.CTkFrame(settings_frame)
        threads_frame.pack(fill="x", pady=5)
        ctk.CTkLabel(threads_frame, text="Потоки:").pack(side="left")
        self.threads_var = ctk.StringVar(value="20")
        threads_combo = ctk.CTkComboBox(threads_frame, values=[str(i) for i in range(1, 101)], variable=self.threads_var)
        threads_combo.pack(side="left", padx=5)
        
        # Правая панель - прогресс и управление
        right_frame = ctk.CTkFrame(self.tab1)
        right_frame.pack(side="right", fill="both", expand=True, padx=10, pady=10)
        
        # Статистика
        self.stats_frame = ctk.CTkFrame(right_frame)
        self.stats_frame.pack(fill="x", pady=10)
        
        self.total_label = ctk.CTkLabel(self.stats_frame, text="Всего: 0")
        self.total_label.pack()
        self.checked_label = ctk.CTkLabel(self.stats_frame, text="Проверено: 0")
        self.checked_label.pack()
        self.valid_label = ctk.CTkLabel(self.stats_frame, text="Валидных: 0")
        self.valid_label.pack()
        self.invalid_label = ctk.CTkLabel(self.stats_frame, text="Невалидных: 0")
        self.invalid_label.pack()
        
        # Прогресс бар
        self.progress = ctk.CTkProgressBar(right_frame)
        self.progress.pack(fill="x", pady=10)
        self.progress.set(0)
        
        self.progress_label = ctk.CTkLabel(right_frame, text="0%")
        self.progress_label.pack()
        
        # Лог
        ctk.CTkLabel(right_frame, text="Лог проверки:").pack(anchor="w", pady=(10,5))
        self.log_text = scrolledtext.ScrolledText(right_frame, height=15, font=("Consolas", 9))
        self.log_text.pack(fill="both", expand=True)
        
        # Кнопки управления
        btn_frame = ctk.CTkFrame(right_frame)
        btn_frame.pack(fill="x", pady=10)
        
        self.start_btn = ctk.CTkButton(btn_frame, text="🚀 Начать проверку", command=self.start_checking, fg_color="#00b894")
        self.start_btn.pack(side="left", padx=5)
        
        self.stop_btn = ctk.CTkButton(btn_frame, text="⏹️ Остановить", command=self.stop_checking, fg_color="#e17055", state="disabled")
        self.stop_btn.pack(side="left", padx=5)
        
        self.check_unchecked_btn = ctk.CTkButton(btn_frame, text="🔍 Проверить непроверенные", 
                                       command=self.check_unchecked_proxies, fg_color="#f39c12")
        self.check_unchecked_btn.pack(side="left", padx=2)
        
        # Тест одного прокси
        self.test_single_btn = ctk.CTkButton(btn_frame, text="🧪 Тест одного", command=self.test_single_proxy, fg_color="#0984e3")
        self.test_single_btn.pack(side="left", padx=5)
        
    def check_unchecked_proxies(self):
        """Проверка только непроверенных прокси"""
        if self.checking:
            return
            
        # Устанавливаем проверку только из БД
        self.check_source.set("db")
        
        # Очищаем текстовое поле
        self.proxy_text.delete("1.0", tk.END)
        
        self.log("🔍 Запускаем проверку непроверенных прокси...")
        self.start_checking()
        
    def setup_tab2(self):
        """Настройка вкладки Proxy Grabber"""
        # Левая панель - управление источниками
        left_frame = ctk.CTkFrame(self.tab2)
        left_frame.pack(side="left", fill="both", expand=True, padx=10, pady=10)
        
        ctk.CTkLabel(left_frame, text="Управление источниками", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=10)
        
        # Добавление нового источника
        add_frame = ctk.CTkFrame(left_frame)
        add_frame.pack(fill="x", pady=10)
        
        ctk.CTkLabel(add_frame, text="URL источника:").pack(anchor="w", pady=(5,0))
        self.source_url = ctk.CTkEntry(add_frame, placeholder_text="https://example.com/proxies")
        self.source_url.pack(fill="x", pady=5)
        
        ctk.CTkLabel(add_frame, text="Название:").pack(anchor="w", pady=(5,0))
        self.source_name = ctk.CTkEntry(add_frame, placeholder_text="My Proxy Source")
        self.source_name.pack(fill="x", pady=5)
        
        # Выбор типа парсера
        parser_frame = ctk.CTkFrame(add_frame)
        parser_frame.pack(fill="x", pady=5)
        
        ctk.CTkLabel(parser_frame, text="Тип парсера:").pack(side="left")
        self.parser_type = ctk.StringVar(value="auto")
        ctk.CTkRadioButton(parser_frame, text="Авто", variable=self.parser_type, value="auto").pack(side="left", padx=10)
        ctk.CTkRadioButton(parser_frame, text="Кастомный", variable=self.parser_type, value="custom").pack(side="left", padx=10)
        
        ctk.CTkButton(add_frame, text="➕ Добавить источник", command=self.add_source).pack(pady=10)
        
        # Список источников
        ctk.CTkLabel(left_frame, text="Мои источники:").pack(anchor="w", pady=(10,5))
        
        # Фрейм для списка и кнопок управления
        sources_management = ctk.CTkFrame(left_frame)
        sources_management.pack(fill="both", expand=True)
        
        # Treeview для источников
        columns = ("id", "name", "url", "parser", "status")
        self.sources_tree = ttk.Treeview(sources_management, columns=columns, show="headings", height=10)
        self.sources_tree.heading("id", text="ID")
        self.sources_tree.heading("name", text="Название")
        self.sources_tree.heading("url", text="URL")
        self.sources_tree.heading("parser", text="Парсер")
        self.sources_tree.heading("status", text="Статус")
        
        self.sources_tree.column("id", width=50)
        self.sources_tree.column("name", width=150)
        self.sources_tree.column("url", width=200)
        self.sources_tree.column("parser", width=80)
        self.sources_tree.column("status", width=80)
        
        scrollbar = ttk.Scrollbar(sources_management, orient="vertical", command=self.sources_tree.yview)
        self.sources_tree.configure(yscrollcommand=scrollbar.set)
        
        self.sources_tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Кнопки управления источниками
        source_btn_frame = ctk.CTkFrame(left_frame)
        source_btn_frame.pack(fill="x", pady=5)
        
        ctk.CTkButton(source_btn_frame, text="🔄 Обновить список", command=self.load_sources).pack(side="left", padx=2)
        ctk.CTkButton(source_btn_frame, text="🗑️ Удалить", command=self.delete_source).pack(side="left", padx=2)
        
        # Правая панель - граббинг
        right_frame = ctk.CTkFrame(self.tab2)
        right_frame.pack(side="right", fill="both", expand=True, padx=10, pady=10)
        
        ctk.CTkLabel(right_frame, text="Proxy Grabber", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=10)
        
        # Настройки граббинга
        grab_settings = ctk.CTkFrame(right_frame)
        grab_settings.pack(fill="x", pady=10)
        
        ctk.CTkLabel(grab_settings, text="Потоки для граббинга:").pack(anchor="w")
        self.grab_threads_var = ctk.StringVar(value="5")
        ctk.CTkComboBox(grab_settings, values=[str(i) for i in range(1, 21)], variable=self.grab_threads_var).pack(anchor="w", pady=5)
        
        # Кнопки граббинга
        grab_btn_frame = ctk.CTkFrame(right_frame)
        grab_btn_frame.pack(fill="x", pady=10)
        
        ctk.CTkButton(grab_btn_frame, text="🌐 Загрузить с выбранных", command=self.grab_from_selected, fg_color="#00b894").pack(side="left", padx=2)
        ctk.CTkButton(grab_btn_frame, text="🌍 Загрузить со всех", command=self.grab_from_all, fg_color="#0984e3").pack(side="left", padx=2)
        ctk.CTkButton(grab_btn_frame, text="⏹️ Остановить", command=self.stop_grabbing, fg_color="#e17055").pack(side="left", padx=2)
        
         # Добавляем новую секцию для встроенных парсеров
        builtin_parsers_frame = ctk.CTkFrame(left_frame)
        builtin_parsers_frame.pack(fill="x", pady=10)
        
        ctk.CTkLabel(builtin_parsers_frame, text="Встроенные парсеры", 
                    font=ctk.CTkFont(weight="bold")).pack(anchor="w", pady=5)
        
        # Кнопка для запуска всех парсеров
        self.parse_all_btn = ctk.CTkButton(
            builtin_parsers_frame, 
            text="🎯 Запустить все парсеры", 
            command=self.run_all_parsers,
            fg_color="#9b59b6"
        )
        self.parse_all_btn.pack(pady=5)
        
        # Информация о доступности
        self.parsers_status = ctk.CTkLabel(
            builtin_parsers_frame, 
            text="🔒 Доступно только в полной версии",
            text_color="red",
            font=ctk.CTkFont(size=12)
        )
        self.parsers_status.pack(pady=5)
        
        # Дополнительная информация
        info_text = """
    Встроенные парсеры включают:
    • GitHub Proxy List
    • Proxy List Org  
    • Proxy Compass
    • Geonode API
    • IPSpeed Info

    Для доступа активируйте полную версию
    """
        info_label = ctk.CTkLabel(
            builtin_parsers_frame, 
            text=info_text,
            text_color="gray",
            justify="left",
            font=ctk.CTkFont(size=11)
        )
        info_label.pack(pady=5)
        
        # Прогресс парсинга (изначально скрыт)
        self.parser_progress = ctk.CTkProgressBar(builtin_parsers_frame)
        self.parser_progress.pack(fill="x", pady=5)
        self.parser_progress.set(0)
        
        self.parser_status = ctk.CTkLabel(builtin_parsers_frame, text="")
        self.parser_status.pack()
        
        # Лог граббинга
        ctk.CTkLabel(right_frame, text="Лог граббинга:").pack(anchor="w", pady=(10,5))
        self.grab_log = scrolledtext.ScrolledText(right_frame, height=20, font=("Consolas", 9))
        self.grab_log.pack(fill="both", expand=True)
        
        # Загружаем источники при старте
        self.load_sources()
        
    def refresh_proxy_table(self):
        """Обновление таблицы прокси в зависимости от выбранного режима и фильтров"""
        try:
            # Обновляем список стран (на случай если добавились новые)
            self.load_country_list()
            
            if self.view_mode.get() == "valid":
                self.load_valid_proxies()
            else:
                self.load_all_proxies()
        except Exception as e:
            logging.error(f"Ошибка обновления таблицы: {e}")
            messagebox.showerror("Ошибка", f"Не удалось обновить таблицу: {e}")
    
    def run_all_parsers(self):
        """Запуск всех встроенных парсеров"""
        # ЖЕСТКАЯ ПРОВЕРКА ЛИЦЕНЗИИ ДЛЯ ПАРСЕРОВ
        if not self.check_license_for_action("builtin_parsers", show_warning=True):
            # Показываем окно активации
            if hasattr(self, 'license_manager'):
                self.license_manager.show_license_window()
                # После закрытия окна активации проверяем снова
                if not self.check_license_for_action("builtin_parsers", show_warning=False):
                    return
            else:
                return
        
        if self.checking or self.grabbing:
            messagebox.showwarning("Внимание", "Дождитесь завершения текущих операций")
            return
            
        threading.Thread(target=self._run_parsers_thread, daemon=True).start()

    def _run_parsers_thread(self):
        """Поток для запуска парсеров"""
        # Двойная проверка лицензии
        if not self.check_license_for_action("builtin_parsers", show_warning=False):
            self.log_grab("❌ Доступ к парсерам запрещен. Требуется активация.")
            return
        
        try:
            self.grabbing = True
            self.parse_all_btn.configure(state="disabled")
            self.parser_progress.set(0)
            self.parser_status.configure(text="Запуск парсеров...")
            
            all_proxies = []
            parsers = [
                ("GitHub Proxy List", self._parse_git),
                ("Proxy List Org", self._parse_proxy_list_org),
                ("Proxy Compass", self._parse_proxy_compass),
                ("Geonode API", self._parse_geonode_api),
                ("IPSpeed Info", self._parse_ipspeed_info)
            ]
            
            total_parsers = len(parsers)
            
            for i, (name, parser_func) in enumerate(parsers):
                if not self.grabbing:
                    break
                    
                self.parser_status.configure(text=f"Парсим: {name}...")
                self.log_grab(f"🎯 Запускаем парсер: {name}")
                
                try:
                    proxies = parser_func()
                    all_proxies.extend(proxies)
                    self.log_grab(f"✅ {name}: найдено {len(proxies)} прокси")
                except Exception as e:
                    self.log_grab(f"❌ Ошибка в {name}: {str(e)}")
                
                # Обновляем прогресс
                progress = (i + 1) / total_parsers
                self.parser_progress.set(progress)
                self.parser_status.configure(text=f"Завершено: {i+1}/{total_parsers}")
                
                # Небольшая задержка между парсерами
                import time
                time.sleep(1)
            
            if all_proxies and self.grabbing:
                # Убираем дубликаты
                unique_proxies = list(set(all_proxies))
                self.log_grab(f"🎉 Всего собрано {len(unique_proxies)} уникальных прокси")
                
                # Сохраняем в БД
                saved_count = self._save_parsed_proxies(unique_proxies)
                self.log_grab(f"💾 Сохранено в БД: {saved_count} прокси")
                
                # Запускаем проверку
                self.after(0, self._start_checking_parsed_proxies)
            else:
                self.log_grab("ℹ️ Парсеры не нашли прокси или операция прервана")
                
        except Exception as e:
            self.log_grab(f"❌ Ошибка при работе парсеров: {str(e)}")
        finally:
            self.grabbing = False
            self.parse_all_btn.configure(state="normal")
            self.parser_status.configure(text="Готов к работе")

    def _parse_git(self):
        """Парсер GitHub"""
        from .parsers.parse_proxies import parse_git
        result = parse_git()
        return result.split('\n') if result else []

    def _parse_proxy_list_org(self):
        """Парсер Proxy List Org"""
        from .parsers.parse_proxies import parse_proxy_list_org_selenium
        return parse_proxy_list_org_selenium()

    def _parse_proxy_compass(self):
        """Парсер Proxy Compass"""
        from .parsers.parse_proxies import parse_proxy_compass
        return parse_proxy_compass()

    def _parse_geonode_api(self):
        """Парсер Geonode API"""
        from .parsers.parse_proxies import parse_geonode_api
        return parse_geonode_api()

    def _parse_ipspeed_info(self):
        """Парсер IPSpeed Info"""
        from .parsers.parse_proxies import parse_ipspeed_info
        return parse_ipspeed_info()

    def _save_parsed_proxies(self, proxies):
        """Сохранение спарсенных прокси в БД"""
        count = 0
        for proxy_str in proxies:
            if proxy_str.strip():
                parsed = self.parse_proxy(proxy_str)
                if parsed:
                    ip, port, username, password = parsed
                    
                    # Проверяем существование
                    existing = self.db.fetch_one(
                        "SELECT id FROM proxies WHERE ip = ? AND port = ?", 
                        (ip, port)
                    )
                    
                    if not existing:
                        self.db.execute(
                            "INSERT INTO proxies (ip, port, username, password, is_valid) VALUES (?, ?, ?, ?, 0)",
                            (ip, port, username, password)
                        )
                        count += 1
        
        return count

    def _start_checking_parsed_proxies(self):
        """Запуск проверки после парсинга"""
        # Очищаем текстовое поле и добавляем найденные прокси
        self.proxy_text.delete("1.0", tk.END)
        
        # Получаем непроверенные прокси из БД
        unchecked = self.db.fetch_all(
            "SELECT ip, port, username, password FROM proxies WHERE is_valid = 0"
        )
        
        for proxy in unchecked:
            ip, port, username, password = proxy
            if username and password:
                self.proxy_text.insert(tk.END, f"{ip}:{port}:{username}:{password}\n")
            else:
                self.proxy_text.insert(tk.END, f"{ip}:{port}\n")
        
        # Устанавливаем проверку из БД и запускаем
        self.check_source.set("db")
        self.start_checking()
    
        
    def setup_tab3(self):
        """Настройка вкладки Valid Proxies"""
        main_frame = ctk.CTkFrame(self.tab3)
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        # Заголовок с количеством
        self.tab3_title = ctk.CTkLabel(main_frame, text="Прокси", font=ctk.CTkFont(size=20, weight="bold"))
        self.tab3_title.pack(pady=10)
        
        # Панель управления с фильтрами
        control_frame = ctk.CTkFrame(main_frame)
        control_frame.pack(fill="x", pady=10)
        
        # Левая часть - переключатель режимов
        view_frame = ctk.CTkFrame(control_frame)
        view_frame.pack(side="left", padx=5)
        
        ctk.CTkLabel(view_frame, text="Режим:").pack(side="left", padx=5)
        self.view_mode = ctk.StringVar(value="valid")
        
        ctk.CTkRadioButton(view_frame, text="Только валидные", variable=self.view_mode, 
                        value="valid", command=self.refresh_proxy_table).pack(side="left", padx=5)
        ctk.CTkRadioButton(view_frame, text="Все прокси", variable=self.view_mode, 
                        value="all", command=self.refresh_proxy_table).pack(side="left", padx=5)
        
        # Правая часть - фильтры и экспорт
        filter_frame = ctk.CTkFrame(control_frame)
        filter_frame.pack(side="right", padx=5)
        
        # Фильтр по странам
        ctk.CTkLabel(filter_frame, text="Страна:").pack(side="left", padx=5)
        self.country_filter = ctk.StringVar(value="Все страны")
        self.country_combo = ctk.CTkComboBox(filter_frame, variable=self.country_filter, 
                                        values=["Все страны"], width=150,
                                        command=self.on_country_filter_change)
        self.country_combo.pack(side="left", padx=5)
        
        # Кнопки экспорта
        ctk.CTkButton(filter_frame, text="📋 Копировать", command=self.copy_filtered_proxies).pack(side="left", padx=2)
        ctk.CTkButton(filter_frame, text="💾 Экспорт", command=self.export_filtered_proxies).pack(side="left", padx=2)
        
        # Центральная часть - основные кнопки
        center_frame = ctk.CTkFrame(control_frame)
        center_frame.pack(side="left", padx=20)
        
        ctk.CTkButton(center_frame, text="🔄 Обновить", command=self.refresh_proxy_table).pack(side="left", padx=2)
        ctk.CTkButton(center_frame, text="🗑️ Удалить невалидные", command=self.delete_invalid_proxies).pack(side="left", padx=2)
        ctk.CTkButton(center_frame, text="📊 Проверить БД", command=self.check_database_state).pack(side="left", padx=2)
        
        # Treeview для прокси
        columns = ("id", "ip", "port", "username", "password", "country", "protocol", "response_time", "status")
        self.proxy_tree = ttk.Treeview(main_frame, columns=columns, show="headings", height=20)
        
        # Настраиваем заголовки
        self.proxy_tree.heading("id", text="ID")
        self.proxy_tree.heading("ip", text="IP")
        self.proxy_tree.heading("port", text="Port")
        self.proxy_tree.heading("username", text="Username")
        self.proxy_tree.heading("password", text="Password") 
        self.proxy_tree.heading("country", text="Country")
        self.proxy_tree.heading("protocol", text="Protocol")
        self.proxy_tree.heading("response_time", text="Response Time")
        self.proxy_tree.heading("status", text="Status")
        
        # Настраиваем ширину колонок
        self.proxy_tree.column("id", width=50)
        self.proxy_tree.column("ip", width=120)
        self.proxy_tree.column("port", width=80)
        self.proxy_tree.column("username", width=100)
        self.proxy_tree.column("password", width=80)
        self.proxy_tree.column("country", width=120)
        self.proxy_tree.column("protocol", width=80)
        self.proxy_tree.column("response_time", width=100)
        self.proxy_tree.column("status", width=80)
        
        # Настраиваем теги для цветового кодирования
        self.proxy_tree.tag_configure('valid', background='#e8f5e8')
        self.proxy_tree.tag_configure('invalid', background='#ffebee')
        self.proxy_tree.tag_configure('unchecked', background='#fff3cd')
        
        # Scrollbar
        scrollbar = ttk.Scrollbar(main_frame, orient="vertical", command=self.proxy_tree.yview)
        self.proxy_tree.configure(yscrollcommand=scrollbar.set)
        
        self.proxy_tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Контекстное меню
        self.setup_context_menu()
        
        # Загружаем список стран и прокси при старте
        self.load_country_list()
        self.refresh_proxy_table()
        
    def load_country_list(self):
        """Загрузка списка стран из БД"""
        try:
            countries = self.db.fetch_all(
                "SELECT DISTINCT country FROM proxies WHERE country IS NOT NULL AND country != '' AND country != 'Unknown' ORDER BY country"
            )
            
            country_list = ["Все страны"]
            for country in countries:
                if country[0]:  # Проверяем что страна не None и не пустая
                    country_list.append(country[0])
            
            # Обновляем комбобокс
            current_value = self.country_filter.get()
            self.country_combo.configure(values=country_list)
            
            # Восстанавливаем предыдущее значение если оно есть в новом списке
            if current_value in country_list:
                self.country_filter.set(current_value)
            else:
                self.country_filter.set("Все страны")
                
            logging.info(f"Загружено {len(country_list)-1} стран для фильтрации")
            
        except Exception as e:
            logging.error(f"Ошибка загрузки списка стран: {e}")

    def on_country_filter_change(self, choice):
        """Обработчик изменения фильтра страны"""
        self.refresh_proxy_table()

    def get_current_filter_condition(self):
        """Получение условия WHERE для текущего фильтра"""
        conditions = []
        
        # Фильтр по валидности
        if self.view_mode.get() == "valid":
            conditions.append("is_valid = 1")
        
        # Фильтр по стране
        country_filter = self.country_filter.get()
        if country_filter and country_filter != "Все страны":
            conditions.append(f"country = '{country_filter}'")
        
        if conditions:
            return "WHERE " + " AND ".join(conditions)
        else:
            return ""

        
    def setup_context_menu(self):
        """Настройка контекстного меню для таблицы прокси"""
        self.context_menu = tk.Menu(self.proxy_tree, tearoff=0)
        self.context_menu.add_command(label="Проверить прокси", command=self.test_selected_proxy)
        self.context_menu.add_command(label="Удалить прокси", command=self.delete_selected_proxy)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="Копировать IP:Port", command=self.copy_selected_ip_port)
        self.context_menu.add_command(label="Копировать с авторизацией", command=self.copy_selected_with_auth)
        
        # Привязываем правый клик
        self.proxy_tree.bind("<Button-3>", self.show_context_menu)

    def show_context_menu(self, event):
        """Показать контекстное меню"""
        item = self.proxy_tree.identify_row(event.y)
        if item:
            self.proxy_tree.selection_set(item)
            self.context_menu.post(event.x_root, event.y_root)

    def test_selected_proxy(self):
        """Тестирование выбранного прокси"""
        selection = self.proxy_tree.selection()
        if not selection:
            messagebox.showwarning("Внимание", "Выберите прокси для тестирования")
            return
        
        item = selection[0]
        values = self.proxy_tree.item(item)['values']
        
        if len(values) >= 3:
            ip = values[1]
            port = values[2]
            # Здесь можно добавить логику тестирования конкретного прокси
            self.log(f"🧪 Тестируем выбранный прокси: {ip}:{port}")
            
    def delete_selected_proxy(self):
        """Удаление выбранного прокси"""
        selection = self.proxy_tree.selection()
        if not selection:
            messagebox.showwarning("Внимание", "Выберите прокси для удаления")
            return
        
        item = selection[0]
        values = self.proxy_tree.item(item)['values']
        
        if len(values) >= 1:
            proxy_id = values[0]
            result = messagebox.askyesno("Подтверждение", f"Удалить прокси ID {proxy_id}?")
            if result:
                try:
                    self.db.execute("DELETE FROM proxies WHERE id = ?", (proxy_id,))
                    self.refresh_proxy_table()
                    self.log(f"🗑️ Удален прокси ID: {proxy_id}")
                except Exception as e:
                    messagebox.showerror("Ошибка", f"Не удалось удалить прокси: {e}")

    def copy_selected_ip_port(self):
        """Копирование IP:Port выбранного прокси"""
        selection = self.proxy_tree.selection()
        if not selection:
            return
        
        item = selection[0]
        values = self.proxy_tree.item(item)['values']
        
        if len(values) >= 3:
            ip = values[1]
            port = values[2]
            self.clipboard_clear()
            self.clipboard_append(f"{ip}:{port}")
            self.log(f"📋 Скопирован: {ip}:{port}")

    def copy_selected_with_auth(self):
        """Копирование прокси с авторизацией - ИСПРАВЛЕННАЯ ВЕРСИЯ"""
        selection = self.proxy_tree.selection()
        if not selection:
            return
        
        item = selection[0]
        values = self.proxy_tree.item(item)['values']
        
        if len(values) >= 5:
            ip = values[1]
            port = values[2]
            username = values[3] if values[3] else ""  # Может быть пустым
            password = values[4] if values[4] and values[4] != "***" else ""  # Получаем реальный пароль из БД
            
            # Если в отображении пароль скрыт, получаем его из БД
            if values[4] == "***":
                db_data = self.db.fetch_one(
                    "SELECT username, password FROM proxies WHERE ip = ? AND port = ?", 
                    (ip, port)
                )
                if db_data:
                    username, password = db_data
            
            if username and password:
                proxy_str = f"{ip}:{port}:{username}:{password}"
            elif username:
                proxy_str = f"{ip}:{port}:{username}"
            else:
                proxy_str = f"{ip}:{port}"
            
            self.clipboard_clear()
            self.clipboard_append(proxy_str)
            self.log(f"📋 Скопирован: {proxy_str}")
        
    def setup_tab4(self):
        """Настройка вкладки Settings"""
        main_frame = ctk.CTkFrame(self.tab4)
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        ctk.CTkLabel(main_frame, text="Настройки и лицензия", font=ctk.CTkFont(size=20, weight="bold")).pack(pady=10)
        
        # Информация о лицензии
        license_frame = ctk.CTkFrame(main_frame)
        license_frame.pack(fill="x", pady=10, padx=10)
        
        ctk.CTkLabel(license_frame, text="Информация о лицензии", 
                    font=ctk.CTkFont(weight="bold")).pack(anchor="w", pady=5)
        
        # Безопасная проверка наличия менеджера лицензий
        status_text = "❌ Менеджер лицензий не загружен"
        if hasattr(self, 'license_manager') and self.license_manager is not None:
            license_info = self.license_manager.get_license_info()
            
            if license_info['valid']:
                if license_info['type'] == 'Лицензия':
                    status_text = (f"✅ Лицензия активна\n"
                                f"Тип: {license_info['type']}\n"
                                f"Действует до: {license_info['expiry_date']}\n"
                                f"Осталось дней: {license_info['days_left']}")
                else:
                    status_text = (f"🆓 Пробный период\n"
                                f"Осталось дней: {license_info['days_left']}\n"
                                f"Истекает: {license_info['expiry_date']}")
            else:
                status_text = "❌ Лицензия не активна"
        
        license_label = ctk.CTkLabel(license_frame, text=status_text, justify="left")
        license_label.pack(anchor="w", pady=5)
        
        # Кнопка управления лицензией
        license_btn = ctk.CTkButton(
            license_frame, 
            text="🔐 Управление лицензией", 
            command=self.show_license_info
        )
        license_btn.pack(pady=10)
        
        # Если менеджер лицензий не загружен, блокируем кнопку
        if not hasattr(self, 'license_manager') or self.license_manager is None:
            license_btn.configure(state="disabled")
        
        # Настройки валидации
        validation_frame = ctk.CTkFrame(main_frame)
        validation_frame.pack(fill="x", pady=10, padx=10)
        
        ctk.CTkLabel(validation_frame, text="Автоматическая валидация прокси", 
                    font=ctk.CTkFont(weight="bold")).pack(anchor="w", pady=5)
        
        ctk.CTkLabel(validation_frame, text="Периодическая проверка валидных прокси:").pack(anchor="w", pady=2)
        
        self.auto_validate = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(validation_frame, text="Включить авто-проверку", 
                    variable=self.auto_validate).pack(anchor="w", pady=2)
        
        # Удаление невалидных прокси
        self.auto_delete = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(validation_frame, text="Автоматически удалять невалидные прокси", 
                    variable=self.auto_delete).pack(anchor="w", pady=2)
        
        # Кнопка запуска проверки валидных прокси
        ctk.CTkButton(validation_frame, text="🔄 Проверить валидные прокси", 
                    command=self.validate_existing_proxies).pack(pady=10)
        
        # Настройки определения страны
        country_frame = ctk.CTkFrame(main_frame)
        country_frame.pack(fill="x", pady=10, padx=10)
        
        ctk.CTkLabel(country_frame, text="Определение страны", 
                    font=ctk.CTkFont(weight="bold")).pack(anchor="w", pady=5)
        
        self.auto_country = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(country_frame, text="Автоматически определять страну для новых прокси", 
                    variable=self.auto_country).pack(anchor="w", pady=2)
        
        # Кнопка определения стран для всех прокси
        ctk.CTkButton(country_frame, text="🌍 Определить страны для всех прокси", 
                    command=self.detect_all_countries).pack(pady=10)
        
    # Методы для работы с прокси
    
    def copy_filtered_proxies(self):
        """Копирование отфильтрованных прокси в буфер обмена - ИСПРАВЛЕННАЯ ВЕРСИЯ"""
        try:
            where_condition = self.get_current_filter_condition()
            
            if self.view_mode.get() == "valid":
                pass
            else:
                if where_condition:
                    where_condition += " AND is_valid = 1"
                else:
                    where_condition = "WHERE is_valid = 1"
            
            query = f"SELECT ip, port, username, password FROM proxies {where_condition}"
            proxies = self.db.fetch_all(query)
            
            proxy_texts = []
            for proxy in proxies:
                ip, port, username, password = proxy
                if username and password:
                    # ТЕПЕРЬ КОПИРУЕМ С ПАРОЛЕМ
                    proxy_texts.append(f"{ip}:{port}:{username}:{password}")
                elif username:
                    proxy_texts.append(f"{ip}:{port}:{username}")
                else:
                    proxy_texts.append(f"{ip}:{port}")
            
            if proxy_texts:
                self.clipboard_clear()
                self.clipboard_append('\n'.join(proxy_texts))
                
                country_info = f" ({self.country_filter.get()})" if self.country_filter.get() != "Все страны" else ""
                messagebox.showinfo("Успех", f"Скопировано {len(proxy_texts)} прокси{country_info}")
            else:
                messagebox.showwarning("Внимание", "Нет прокси для копирования с выбранными фильтрами")
                
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось скопировать прокси: {str(e)}")
    
    def parse_proxy(self, proxy_str):
        """Парсит строку прокси в формате ip:port или ip:port:user:pass"""
        try:
            parts = proxy_str.strip().split(':')
            if len(parts) >= 2:
                ip = parts[0]
                port = int(parts[1])
                username = parts[2] if len(parts) > 2 else None
                password = parts[3] if len(parts) > 3 else None
                
                # Валидация IP
                if not re.match(r'^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$', ip):
                    return None
                    
                # Валидация порта
                if not (1 <= port <= 65535):
                    return None
                    
                return ip, port, username, password
        except:
            pass
        return None
    
    def test_single_proxy(self):
        """Тестирование одного прокси"""
        proxy_text = self.proxy_text.get("1.0", tk.END).strip()
        if not proxy_text:
            messagebox.showwarning("Внимание", "Введите прокси для тестирования")
            return
            
        lines = proxy_text.split('\n')
        if lines:
            proxy_str = lines[0].strip()
            parsed = self.parse_proxy(proxy_str)
            
            if parsed:
                self.log(f"🧪 Тестируем прокси: {proxy_str}")
                
                # Запускаем в отдельном потоке
                threading.Thread(target=self.test_single_proxy_thread, args=(parsed,), daemon=True).start()
            else:
                messagebox.showerror("Ошибка", "Неверный формат прокси")

    def test_single_proxy_thread(self, proxy_data):
        """Поток для тестирования одного прокси"""
        try:
            # Устанавливаем таймаут для проверки
            self.checker.timeout = int(self.timeout_var.get())
            result = self.checker.check_proxy(proxy_data)
            
            # Теперь result содержит 5 элементов
            if len(result) == 5:
                proxy_data, is_valid, real_ip, response_time, proxy_type = result
            else:
                # Для обратной совместимости
                proxy_data, is_valid, real_ip, response_time = result
                proxy_type = 'http'
            
            if is_valid:
                proxy_type_str = f" ({proxy_type})" if proxy_type else ""
                self.log(f"✅ Прокси РАБОТАЕТ{proxy_type_str}! IP: {real_ip}, Время: {response_time}мс")
            else:
                self.log(f"❌ Прокси НЕ РАБОТАЕТ!")
                
        except Exception as e:
            self.log(f"❌ Ошибка тестирования: {str(e)}")
    
    def start_checking(self):
        """Запуск проверки прокси"""
        
        if int(self.threads_var.get()) > 10:
            if not self.check_license_for_action("many_threads"):
                return
        
        if self.checking:
            return
            
        self.checking = True
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.test_single_btn.configure(state="disabled")
        
        # Сброс статистики
        self.total_proxies = 0
        self.checked_count = 0
        self.valid_count = 0
        self.invalid_count = 0
        self.progress.set(0)
        
        # Очистка лога
        self.log_text.delete("1.0", tk.END)
        
        # Запуск в отдельном потоке
        threading.Thread(target=self.check_proxies_thread, daemon=True).start()
    
    def stop_checking(self):
        """Остановка проверки"""
        self.checking = False
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.test_single_btn.configure(state="normal")
    
    def check_proxies_thread(self):
        """Поток для проверки прокси"""
        try:
            proxies_to_check = []
            
            # Сбор прокси для проверки в зависимости от выбора
            if self.check_source.get() in ["text", "both"]:
                text_proxies = self.proxy_text.get("1.0", tk.END).strip().split('\n')
                for proxy_str in text_proxies:
                    if proxy_str.strip():
                        parsed = self.parse_proxy(proxy_str)
                        if parsed:
                            proxies_to_check.append(parsed)
            
            if self.check_source.get() in ["db", "both"]:
                # Загружаем прокси из БД
                db_proxies = self.db.fetch_all("SELECT ip, port, username, password FROM proxies WHERE is_valid = 0")
                proxies_to_check.extend(db_proxies)
            
            self.total_proxies = len(proxies_to_check)
            self.update_stats()
            
            if not proxies_to_check:
                self.log("❌ Нет прокси для проверки!")
                return
            
            valid_proxies = []
            threads = int(self.threads_var.get())
            
            self.log(f"🚀 Начинаем проверку {self.total_proxies} прокси с {threads} потоками...")
            self.log(f"⏱️ Таймаут: {self.timeout_var.get()} секунд")
            
            # Устанавливаем таймаут для проверки
            self.checker.timeout = int(self.timeout_var.get())
            
            def update_callback(proxy_data, is_valid, real_ip, response_time, proxy_type=None):  # Добавлен proxy_type
                if not self.checking:
                    return
                    
                self.checked_count += 1
                
                if is_valid:
                    self.valid_count += 1
                    valid_proxies.append((proxy_data, real_ip, response_time, proxy_type))  # Добавлен proxy_type
                    
                    # Формируем сообщение с типом прокси
                    proxy_type_str = f" ({proxy_type})" if proxy_type else ""
                    self.log(f"✅ Валид{proxy_type_str}: {proxy_data[0]}:{proxy_data[1]} | IP: {real_ip} | {response_time}мс")
                else:
                    self.invalid_count += 1
                    self.log(f"❌ Невалид: {proxy_data[0]}:{proxy_data[1]}")
                
                self.update_stats()
            
            # Проверяем прокси
            self.checker.check_batch(proxies_to_check, max_workers=threads, callback=update_callback)
            
            # Обновляем БД
            if self.checking:
                self._update_proxy_database(valid_proxies)
                self.after(0, self.load_country_list)
                self.log(f"✅ Проверка завершена! Валидных: {self.valid_count}, Невалидных: {self.invalid_count}")
            
        except Exception as e:
            self.log(f"❌ Ошибка при проверке: {str(e)}")
        
        finally:
            self.checking = False
            self.start_btn.configure(state="normal")
            self.stop_btn.configure(state="disabled")
            self.test_single_btn.configure(state="normal")
    
    def _update_proxy_database(self, valid_proxies):
        """Обновление БД с валидными прокси"""
        try:
            # Удаляем невалидные прокси
            self.db.execute("DELETE FROM proxies WHERE is_valid = 0")
            
            # Добавляем/обновляем валидные прокси
            for proxy_info in valid_proxies:
                # Обрабатываем оба формата: старый (4 элемента) и новый (5 элементов)
                if len(proxy_info) == 4:
                    proxy_data, real_ip, response_time, proxy_type = proxy_info
                elif len(proxy_info) == 3:
                    # Старый формат без типа прокси
                    proxy_data, real_ip, response_time = proxy_info
                    proxy_type = 'http'  # Тип по умолчанию
                else:
                    continue  # Пропускаем некорректные данные
                
                ip, port, username, password = proxy_data
                
                # Определяем страну если включено
                country = None
                if self.auto_country.get():
                    country = self._detect_country(real_ip or ip)
                
                # Проверяем, есть ли уже такой прокси
                existing = self.db.fetch_one("SELECT id FROM proxies WHERE ip = ? AND port = ?", (ip, port))
                
                if existing:
                    # Обновляем существующий
                    self.db.execute(
                        """UPDATE proxies SET is_valid = 1, last_checked = CURRENT_TIMESTAMP, 
                        response_time = ?, real_ip = ?, country = ?, protocol = ? WHERE ip = ? AND port = ?""",
                        (response_time, real_ip, country, proxy_type, ip, port)
                    )
                else:
                    # Добавляем новый
                    self.db.execute(
                        """INSERT INTO proxies (ip, port, username, password, is_valid, 
                        response_time, real_ip, country, protocol) VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?)""",
                        (ip, port, username, password, response_time, real_ip, country, proxy_type)
                    )
            
            self.log("💾 База данных обновлена!")
            
        except Exception as e:
            self.log(f"❌ Ошибка при обновлении БД: {str(e)}")
    
    def update_stats(self):
        """Обновление статистики"""
        self.after(0, self._update_stats_ui)
    
    def _update_stats_ui(self):
        """Обновление UI статистики (вызывается в основном потоке)"""
        self.total_label.configure(text=f"Всего: {self.total_proxies}")
        self.checked_label.configure(text=f"Проверено: {self.checked_count}")
        self.valid_label.configure(text=f"Валидных: {self.valid_count}")
        self.invalid_label.configure(text=f"Невалидных: {self.invalid_count}")
        
        if self.total_proxies > 0:
            progress = self.checked_count / self.total_proxies
            self.progress.set(progress)
            self.progress_label.configure(text=f"{progress*100:.1f}%")
    
    def log(self, message):
        """Добавление сообщения в лог"""
        self.after(0, self._log_ui, message)
    
    def _log_ui(self, message):
        """Добавление сообщения в лог UI"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)
    
    def load_from_file(self):
        """Загрузка прокси из файла"""
        try:
            from tkinter import filedialog
            file_path = filedialog.askopenfilename(
                title="Выберите файл с прокси",
                filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
            )
            
            if file_path:
                with open(file_path, 'r', encoding='utf-8') as f:
                    proxies = f.read()
                    self.proxy_text.delete("1.0", tk.END)
                    self.proxy_text.insert("1.0", proxies)
                
                self.log(f"📁 Загружено прокси из файла: {file_path}")
                
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось загрузить файл: {str(e)}")
    
    # Методы для работы с источниками
    
    def add_source(self):
        """Добавление нового источника"""
        url = self.source_url.get().strip()
        name = self.source_name.get().strip()
        parser_type = self.parser_type.get()
        
        if not url:
            messagebox.showwarning("Внимание", "Введите URL источника")
            return
        
        if not name:
            name = url
            
        try:
            self.db.execute(
                "INSERT INTO sources (url, name, is_active, parser_type) VALUES (?, ?, 1, ?)",
                (url, name, parser_type)
            )
            
            self.source_url.delete(0, tk.END)
            self.source_name.delete(0, tk.END)
            self.load_sources()
            self.log_grab(f"✅ Добавлен источник: {name} (парсер: {parser_type})")
            
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось добавить источник: {str(e)}")
            
    def export_filtered_proxies(self):
        """Экспорт отфильтрованных прокси в файл"""
        try:
            from tkinter import filedialog
            file_path = filedialog.asksaveasfilename(
                title="Экспорт прокси",
                defaultextension=".txt",
                filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
            )
            
            if file_path:
                # Получаем условие фильтра
                where_condition = self.get_current_filter_condition()
                
                # Добавляем условие валидности если не выбрано "Все прокси"
                if self.view_mode.get() == "valid":
                    # Уже есть в условии
                    pass
                else:
                    # Если выбраны "Все прокси", но есть фильтр по стране, добавляем условие валидности
                    if where_condition:
                        where_condition += " AND is_valid = 1"
                    else:
                        where_condition = "WHERE is_valid = 1"
                
                query = f"SELECT ip, port, username, password FROM proxies {where_condition}"
                proxies = self.db.fetch_all(query)
                
                if proxies:
                    with open(file_path, 'w', encoding='utf-8') as f:
                        for proxy in proxies:
                            ip, port, username, password = proxy
                            if username and password:
                                f.write(f"{ip}:{port}:{username}:{password}\n")
                            else:
                                f.write(f"{ip}:{port}\n")
                    
                    # Показываем информацию об экспорте
                    country_info = f" ({self.country_filter.get()})" if self.country_filter.get() != "Все страны" else ""
                    messagebox.showinfo("Успех", f"Экспортировано {len(proxies)} прокси{country_info} в файл")
                else:
                    messagebox.showwarning("Внимание", "Нет прокси для экспорта с выбранными фильтрами")
                    
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось экспортировать прокси: {str(e)}")
    
    def load_sources(self):
        """Загрузка списка источников"""
        try:
            # Очищаем treeview
            for item in self.sources_tree.get_children():
                self.sources_tree.delete(item)
            
            # Загружаем источники из БД
            sources = self.db.fetch_all("SELECT id, name, url, parser_type, is_active FROM sources")
            
            for source in sources:
                status = "Активен" if source[4] else "Неактивен"
                self.sources_tree.insert("", "end", values=(source[0], source[1], source[2], source[3], status))
                
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось загрузить источники: {str(e)}")
    
    def delete_source(self):
        """Удаление выбранного источника"""
        selection = self.sources_tree.selection()
        if not selection:
            messagebox.showwarning("Внимание", "Выберите источник для удаления")
            return
            
        item = selection[0]
        source_id = self.sources_tree.item(item)['values'][0]
        
        try:
            self.db.execute("DELETE FROM sources WHERE id = ?", (source_id,))
            self.load_sources()
            self.log_grab(f"🗑️ Удален источник ID: {source_id}")
            
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось удалить источник: {str(e)}")
    
    def grab_from_selected(self):
        """Граббинг прокси с выбранных источников"""
        selection = self.sources_tree.selection()
        if not selection:
            messagebox.showwarning("Внимание", "Выберите источники для граббинга")
            return
            
        source_ids = [self.sources_tree.item(item)['values'][0] for item in selection]
        
        if self.grabbing:
            messagebox.showwarning("Внимание", "Граббинг уже выполняется")
            return
            
        self.grabbing = True
        threading.Thread(target=self.grab_proxies_thread, args=(source_ids,), daemon=True).start()
    
    def grab_from_all(self):
        """Граббинг прокси со всех источников"""
        source_ids = [row[0] for row in self.db.fetch_all("SELECT id FROM sources WHERE is_active = 1")]
        
        if not source_ids:
            messagebox.showwarning("Внимание", "Нет активных источников")
            return
            
        if self.grabbing:
            messagebox.showwarning("Внимание", "Граббинг уже выполняется")
            return
            
        self.grabbing = True
        threading.Thread(target=self.grab_proxies_thread, args=(source_ids,), daemon=True).start()
    
    def stop_grabbing(self):
        """Остановка граббинга"""
        self.grabbing = False
        self.log_grab("⏹️ Граббинг остановлен пользователем")
    
    def grab_proxies_thread(self, source_ids):
        """Поток для граббинга прокси"""
        try:
            self.log_grab(f"🎯 Начинаем граббинг с {len(source_ids)} источников...")
            
            # Проверяем состояние БД до граббинга
            before_count = self.check_database_state()
            
            total_grabbed = self.grabber.grab_from_sources(source_ids, self.log_grab)
            
            if self.grabbing and total_grabbed > 0:
                # Автоматически запускаем проверку новых прокси
                self.after(0, self.load_country_list)
                self.log_grab("🔍 Автоматически запускаем проверку новых прокси...")
                
                # Ждем немного перед проверкой
                import time
                time.sleep(2)
                
                # Запускаем проверку только что добавленных прокси
                self.auto_check_new_proxies()
                
            elif self.grabbing:
                # Проверяем состояние БД после граббинга
                after_count = self.check_database_state()
                added_count = after_count - before_count
                
                self.log_grab(f"🎉 Граббинг завершен!")
                self.log_grab(f"📊 Статистика: Получено {total_grabbed} новых прокси")
                self.log_grab(f"📊 Добавлено в БД: {added_count} прокси")
                self.log_grab(f"📊 Всего в БД: {after_count} прокси")
                
                # Показываем уведомление
                self.after(0, lambda: self._show_grabbing_result(total_grabbed, added_count))
            else:
                self.log_grab("ℹ️ Граббинг прерван")
            
        except Exception as e:
            self.log_grab(f"❌ Ошибка при граббинге: {str(e)}")
        finally:
            self.grabbing = False

    def auto_check_new_proxies(self):
        """Автоматическая проверка невалидных прокси после граббинга"""
        try:
            # Получаем количество невалидных прокси
            invalid_count = self.db.fetch_one("SELECT COUNT(*) FROM proxies WHERE is_valid = 0")[0]
            
            if invalid_count > 0:
                self.log_grab(f"🔍 Найдено {invalid_count} непроверенных прокси. Запускаем проверку...")
                
                # Устанавливаем настройки для быстрой проверки
                original_timeout = self.timeout_var.get()
                original_threads = self.threads_var.get()
                
                # Временные настройки для быстрой проверки
                self.timeout_var.set("5")  # Короткий таймаут
                self.threads_var.set("10")  # Умеренное количество потоков
                
                # Устанавливаем проверку только из БД
                self.check_source.set("db")
                
                # Запускаем проверку в отдельном потоке
                threading.Thread(target=self._auto_check_thread, daemon=True).start()
                
            else:
                self.log_grab("ℹ️ Нет непроверенных прокси для автоматической проверки")
                
        except Exception as e:
            self.log_grab(f"❌ Ошибка при автоматической проверке: {str(e)}")

    def _auto_check_thread(self):
        """Поток для автоматической проверки"""
        try:
            # Даем время интерфейсу обновиться
            import time
            time.sleep(1)
            
            # Запускаем проверку
            self.start_checking()
            
        except Exception as e:
            self.log_grab(f"❌ Ошибка в потоке автоматической проверки: {str(e)}")

    def _show_grabbing_result(self, grabbed_count, added_count):
        """Показать результат граббинга"""
        if grabbed_count > 0 and added_count > 0:
            messagebox.showinfo("Успех", 
                f"Граббинг завершен!\n"
                f"Получено: {grabbed_count} прокси\n"
                f"Добавлено в БД: {added_count} прокси")
        elif grabbed_count > 0 and added_count == 0:
            messagebox.showwarning("Внимание", 
                "Граббинг завершен!\n"
                f"Получено: {grabbed_count} прокси\n"
                "Но новые прокси не добавлены в БД (возможно, они уже есть)")
        else:
            messagebox.showwarning("Внимание", 
                "Граббинг завершен, но новые прокси не найдены")
    
    def log_grab(self, message):
        """Логирование для граббера"""
        self.after(0, self._log_grab_ui, message)
    
    def _log_grab_ui(self, message):
        """Логирование в UI граббера"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.grab_log.insert(tk.END, f"[{timestamp}] {message}\n")
        self.grab_log.see(tk.END)
    
    # Методы для вкладки валидных прокси
    
    def load_all_proxies(self):
        """Загрузка всех прокси из БД с учетом фильтров"""
        try:
            # Очищаем treeview
            for item in self.proxy_tree.get_children():
                self.proxy_tree.delete(item)
            
            # Получаем условие фильтра
            where_condition = self.get_current_filter_condition()
            
            # Загружаем все прокси из БД с учетом фильтров
            query = f"""
                SELECT id, ip, port, username, password, country, protocol, response_time, is_valid 
                FROM proxies 
                {where_condition}
                ORDER BY last_checked DESC
            """
            
            proxies = self.db.fetch_all(query)
            
            logging.info(f"Загружено {len(proxies)} прокси с фильтром: {where_condition}")
            
            valid_count = 0
            unchecked_count = 0
            
            for proxy in proxies:
                # Форматируем данные для отображения
                formatted_proxy = list(proxy[:-1])  # исключаем is_valid из отображения
                
                # Добавляем колонку статуса
                status = "✅ Валидный" if proxy[8] == 1 else "❌ Невалидный" if proxy[8] == 0 else "❓ Не проверен"
                formatted_proxy.append(status)
                
                # Маскируем пароль для безопасности
                if formatted_proxy[4]:  # password
                    formatted_proxy[4] = "***"
                
                # Форматируем время ответа
                if formatted_proxy[7]:  # response_time
                    formatted_proxy[7] = f"{formatted_proxy[7]}мс"
                else:
                    formatted_proxy[7] = "N/A"
                
                # Заменяем None на пустые строки
                for i in range(len(formatted_proxy)):
                    if formatted_proxy[i] is None:
                        formatted_proxy[i] = ""
                
                # Добавляем строку с цветом в зависимости от валидности
                item_id = self.proxy_tree.insert("", "end", values=formatted_proxy)
                
                # Помечаем цветом в зависимости от статуса
                if proxy[8] == 1:  # valid
                    self.proxy_tree.item(item_id, tags=('valid',))
                    valid_count += 1
                elif proxy[8] == 0:  # invalid
                    self.proxy_tree.item(item_id, tags=('invalid',))
                else:  # unchecked
                    self.proxy_tree.item(item_id, tags=('unchecked',))
                    unchecked_count += 1
            
            # Обновляем заголовок
            country_info = ""
            if self.country_filter.get() != "Все страны":
                country_info = f" | Страна: {self.country_filter.get()}"
                
            self.tab3_title.configure(
                text=f"Прокси ({len(proxies)} всего, {valid_count} валидных, {unchecked_count} не проверено{country_info})"
            )
            
            logging.info(f"Таблица обновлена: {len(proxies)} прокси ({valid_count} валидных, {unchecked_count} не проверено)")
            
        except Exception as e:
            logging.error(f"Ошибка загрузки прокси: {str(e)}")
            messagebox.showerror("Ошибка", f"Не удалось загрузить прокси: {str(e)}")
    
    def load_valid_proxies(self):
        """Загрузка валидных прокси в таблицу с учетом фильтров"""
        try:
            # Очищаем treeview
            for item in self.proxy_tree.get_children():
                self.proxy_tree.delete(item)
            
            # Получаем условие фильтра
            where_condition = self.get_current_filter_condition()
            
            # Загружаем прокси из БД с учетом фильтров
            query = f"""
                SELECT id, ip, port, username, password, country, protocol, response_time, is_valid 
                FROM proxies 
                {where_condition}
                ORDER BY last_checked DESC
            """
            
            proxies = self.db.fetch_all(query)
            
            logging.info(f"Загружено {len(proxies)} прокси с фильтром: {where_condition}")
            
            valid_count = 0
            unchecked_count = 0
            
            for proxy in proxies:
                # Форматируем данные для отображения
                formatted_proxy = list(proxy[:-1])  # исключаем is_valid из отображения
                
                # Добавляем колонку статуса
                status = "✅ Валидный" if proxy[8] == 1 else "❌ Невалидный" if proxy[8] == 0 else "❓ Не проверен"
                formatted_proxy.append(status)
                
                # Маскируем пароль для безопасности
                if formatted_proxy[4]:  # password
                    formatted_proxy[4] = "***"
                
                # Форматируем время ответа
                if formatted_proxy[7]:  # response_time
                    formatted_proxy[7] = f"{formatted_proxy[7]}мс"
                else:
                    formatted_proxy[7] = "N/A"
                
                # Заменяем None на пустые строки
                for i in range(len(formatted_proxy)):
                    if formatted_proxy[i] is None:
                        formatted_proxy[i] = ""
                
                # Добавляем строку с цветом в зависимости от валидности
                item_id = self.proxy_tree.insert("", "end", values=formatted_proxy)
                
                # Помечаем цветом в зависимости от статуса
                if proxy[8] == 1:  # valid
                    self.proxy_tree.item(item_id, tags=('valid',))
                    valid_count += 1
                elif proxy[8] == 0:  # invalid
                    self.proxy_tree.item(item_id, tags=('invalid',))
                else:  # unchecked
                    self.proxy_tree.item(item_id, tags=('unchecked',))
                    unchecked_count += 1
            
            # Обновляем заголовок
            country_info = ""
            if self.country_filter.get() != "Все страны":
                country_info = f" | Страна: {self.country_filter.get()}"
                
            self.tab3_title.configure(
                text=f"Прокси ({len(proxies)} всего, {valid_count} валидных{country_info})"
            )
            
            logging.info(f"Таблица обновлена: {len(proxies)} прокси ({valid_count} валидных)")
            
        except Exception as e:
            logging.error(f"Ошибка загрузки прокси: {str(e)}")
            messagebox.showerror("Ошибка", f"Не удалось загрузить прокси: {str(e)}")
    
    def copy_all_proxies(self):
        """Копирование всех прокси в буфер обмена"""
        try:
            proxies = self.db.fetch_all("SELECT ip, port, username, password FROM proxies WHERE is_valid = 1")
            
            proxy_texts = []
            for proxy in proxies:
                ip, port, username, password = proxy
                if username and password:
                    proxy_texts.append(f"{ip}:{port}:{username}:{password}")
                else:
                    proxy_texts.append(f"{ip}:{port}")
            
            if proxy_texts:
                self.clipboard_clear()
                self.clipboard_append('\n'.join(proxy_texts))
                messagebox.showinfo("Успех", f"Скопировано {len(proxy_texts)} прокси в буфер обмена")
            else:
                messagebox.showwarning("Внимание", "Нет валидных прокси для копирования")
                
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось скопировать прокси: {str(e)}")
    
    def export_proxies(self):
        """Экспорт прокси в файл"""
        try:
            from tkinter import filedialog
            file_path = filedialog.asksaveasfilename(
                title="Экспорт прокси",
                defaultextension=".txt",
                filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
            )
            
            if file_path:
                proxies = self.db.fetch_all("SELECT ip, port, username, password FROM proxies WHERE is_valid = 1")
                
                with open(file_path, 'w', encoding='utf-8') as f:
                    for proxy in proxies:
                        ip, port, username, password = proxy
                        if username and password:
                            f.write(f"{ip}:{port}:{username}:{password}\n")
                        else:
                            f.write(f"{ip}:{port}\n")
                
                messagebox.showinfo("Успех", f"Экспортировано {len(proxies)} прокси в файл")
                
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось экспортировать прокси: {str(e)}")
    
    def delete_invalid_proxies(self):
        """Удаление невалидных прокси"""
        try:
            result = messagebox.askyesno("Подтверждение", "Удалить все невалидные прокси из базы данных?")
            if result:
                count = self.db.execute("DELETE FROM proxies WHERE is_valid = 0")
                messagebox.showinfo("Успех", f"Удалено {count} невалидных прокси")
                self.load_valid_proxies()
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось удалить прокси: {str(e)}")
    
    # Методы для вкладки настроек
    
    def validate_existing_proxies(self):
        """Проверка существующих валидных прокси"""
        if self.checking:
            messagebox.showwarning("Внимание", "Проверка уже выполняется")
            return
            
        threading.Thread(target=self._validate_existing_proxies_thread, daemon=True).start()
    
    def _validate_existing_proxies_thread(self):
        """Поток для проверки существующих прокси"""
        try:
            self.checking = True
            self.log("🔄 Начинаем проверку существующих валидных прокси...")
            
            # Получаем все валидные прокси
            proxies_data = self.db.fetch_all("SELECT ip, port, username, password FROM proxies WHERE is_valid = 1")
            
            if not proxies_data:
                self.log("❌ Нет валидных прокси для проверки")
                return
            
            self.total_proxies = len(proxies_data)
            self.checked_count = 0
            self.valid_count = 0
            self.invalid_count = 0
            
            valid_proxies = []
            
            def update_callback(proxy_data, is_valid, real_ip, response_time, proxy_type=None):  # Добавлен proxy_type
                self.checked_count += 1
                
                if is_valid:
                    self.valid_count += 1
                    valid_proxies.append((proxy_data, real_ip, response_time, proxy_type))  # Добавлен proxy_type
                    
                    # Формируем сообщение с типом прокси
                    proxy_type_str = f" ({proxy_type})" if proxy_type else ""
                    self.log(f"✅ Валид{proxy_type_str}: {proxy_data[0]}:{proxy_data[1]} | {response_time}мс")
                else:
                    self.invalid_count += 1
                    self.log(f"❌ Невалид: {proxy_data[0]}:{proxy_data[1]}")
                
                self.update_stats()
            
            # Проверяем прокси
            self.checker.check_batch(proxies_data, max_workers=int(self.threads_var.get()), callback=update_callback)
            
            # Обновляем БД
            if self.checking:
                self._update_proxy_database(valid_proxies)
                
                if self.auto_delete.get():
                    # Удаляем невалидные прокси
                    self.db.execute("DELETE FROM proxies WHERE is_valid = 0")
                    self.log("🗑️ Невалидные прокси удалены")
            
            self.log(f"✅ Проверка завершена! Валидных: {self.valid_count}, Невалидных: {self.invalid_count}")
            
        except Exception as e:
            self.log(f"❌ Ошибка при проверке: {str(e)}")
        finally:
            self.checking = False
    
    def detect_all_countries(self):
        """Определение стран для всех прокси"""
        threading.Thread(target=self._detect_countries_thread, daemon=True).start()
    
    def _detect_countries_thread(self):
        """Поток для определения стран"""
        try:
            self.log("🌍 Начинаем определение стран для прокси...")
            
            proxies = self.db.fetch_all("SELECT id, ip FROM proxies WHERE country IS NULL OR country = 'Unknown'")
            total = len(proxies)
            
            for i, (proxy_id, ip) in enumerate(proxies):
                if not self.checking:  # Используем checking флаг для прерывания
                    break
                    
                country = self._detect_country(ip)
                if country:
                    self.db.execute("UPDATE proxies SET country = ? WHERE id = ?", (country, proxy_id))
                
                if i % 10 == 0:
                    self.log(f"🌍 Обработано {i}/{total} прокси...")
            
            self.log("✅ Определение стран завершено!")
            
        except Exception as e:
            self.log(f"❌ Ошибка при определении стран: {str(e)}")
    
    def _detect_country(self, ip):
        """Определение страны по IP"""
        try:
            response = requests.get(f"http://ip-api.com/json/{ip}", timeout=5)
            if response.status_code == 200:
                data = response.json()
                return data.get('country', 'Unknown')
        except:
            pass
        return 'Unknown'
    
    def create_faq_window(self):
        """Создание окна FAQ"""
        self.faq_window = None
    
    def show_faq(self):
        """Показать окно FAQ"""
        if self.faq_window is None or not self.faq_window.winfo_exists():
            self.faq_window = ctk.CTkToplevel(self)
            self.faq_window.title("FAQ - Как пользоваться программой")
            self.faq_window.geometry("800x600")
            self.faq_window.resizable(True, True)
            
            # Создание текстового поля с FAQ
            faq_text = scrolledtext.ScrolledText(self.faq_window, font=("Arial", 12), wrap=tk.WORD)
            faq_text.pack(fill="both", expand=True, padx=20, pady=20)
            
            # Заполнение FAQ
            faq_content = """
Proxy Master - Руководство пользователя

🔍 ВКЛАДКА CHECKER:
• Введите прокси в текстовое поле (каждый с новой строки)
• Форматы: ip:port или ip:port:username:password
• Настройте таймаут и количество потоков
• Выберите источник проверки (текст, БД или оба)
• Нажмите "Начать проверку" для массовой проверки
• Используйте "Тест одного" для проверки конкретного прокси

🌐 ВКЛАДКА GRABBER:
• Добавьте URL источников прокси
• Для кастомных сайтов используйте парсер в parsers/custom_parser.py
• Загружайте прокси с выбранных или всех источников
• Прокси автоматически сохраняются в базу данных

📊 ВКЛАДКА VALID PROXIES:
• Просматривайте все валидные прокси
• Копируйте списки в буфер обмена
• Экспортируйте прокси в файл
• Обновляйте список после проверок

⚙ ВКЛАДКА SETTINGS:
• Настройте автоматическую проверку валидных прокси
• Включите автоматическое определение страны
• Удаляйте невалидные прокси автоматически

📝 СОЗДАНИЕ КАСТОМНЫХ ПАРСЕРОВ:
1. Откройте файл parsers/custom_parser.py
2. Добавьте методы для парсинга конкретных сайтов:
   
   def parse_my_site(self, url):
       try:
           response = requests.get(url)
           # Ваша логика парсинга
           # Верните список прокси: ["ip:port", "ip:port:user:pass"]
           return proxies_list
       except Exception as e:
           return []

3. В граббере выберите тип парсера 'custom'

💡 СОВЕТЫ:
• Используйте умеренное количество потоков (20-50)
• Устанавливайте таймаут 10-15 секунд
• Регулярно обновляйте источники прокси
• Проверяйте валидные прокси раз в сутки
            """
            
            faq_text.insert("1.0", faq_content)
            faq_text.configure(state="disabled")
            
            # Кнопка закрытия
            close_btn = ctk.CTkButton(self.faq_window, text="Закрыть", 
                                    command=self.faq_window.destroy)
            close_btn.pack(pady=10)
        
        self.faq_window.focus()