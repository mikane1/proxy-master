# build_final.py
import os
import shutil
import subprocess
import sys
import json

def create_missing_files():
    """Создание недостающих файлов"""
    print("📁 Создаем необходимые файлы...")
    
    # countries.json
    if not os.path.exists('countries.json'):
        countries_data = [
            {"code": "US", "name": "United States"},
            {"code": "RU", "name": "Russia"}, 
            {"code": "DE", "name": "Germany"},
            {"code": "FR", "name": "France"},
            {"code": "GB", "name": "United Kingdom"},
            {"code": "CA", "name": "Canada"},
            {"code": "AU", "name": "Australia"},
            {"code": "JP", "name": "Japan"},
            {"code": "CN", "name": "China"},
            {"code": "BR", "name": "Brazil"}
        ]
        with open('countries.json', 'w', encoding='utf-8') as f:
            json.dump(countries_data, f, indent=2, ensure_ascii=False)
        print("✅ Создан countries.json")
    
    # settings.json
    if not os.path.exists('settings.json'):
        settings_data = {
            "theme": "dark",
            "language": "ru", 
            "max_threads": 100,
            "timeout": 10,
            "auto_save": True
        }
        with open('settings.json', 'w', encoding='utf-8') as f:
            json.dump(settings_data, f, indent=2, ensure_ascii=False)
        print("✅ Создан settings.json")
    
    # Проверяем main.py
    if not os.path.exists('main.py'):
        print("❌ main.py не найден!")
        return False
    
    return True

def clean_build_dirs():
    """Очистка предыдущих сборок"""
    dirs_to_clean = ['build', 'dist', '__pycache__']
    for dir_name in dirs_to_clean:
        if os.path.exists(dir_name):
            shutil.rmtree(dir_name)
            print(f"✅ Очищена папка: {dir_name}")

def build_simple():
    """Простая сборка без обфускации"""
    print("📦 Запускаем сборку...")
    
    # Основная команда сборки
    cmd = [
        'pyinstaller',
        '--onefile',
        '--windowed', 
        '--name', 'ProxyMaster',
        '--add-data', 'countries.json:.',
        '--add-data', 'settings.json:.',
        '--hidden-import', 'tkinter',
        '--hidden-import', 'customtkinter',
        '--hidden-import', 'requests',
        '--hidden-import', 'sqlite3',
        '--hidden-import', 'hashlib',
        '--hidden-import', 'json',
        '--hidden-import', 'logging', 
        '--hidden-import', 'datetime',
        '--hidden-import', 'uuid',
        '--hidden-import', 'platform',
        '--hidden-import', 'os',
        '--hidden-import', 'sys',
        '--hidden-import', 'threading',
        '--hidden-import', 'time',
        '--hidden-import', 're',
        '--hidden-import', 'urllib3',
        '--clean',
        '--noconfirm',
        'main.py'
    ]
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8')
        if result.returncode == 0:
            print("✅ Сборка завершена успешно!")
            return True
        else:
            print(f"❌ Ошибка сборки:")
            print(result.stderr)
            return False
    except Exception as e:
        print(f"❌ Ошибка при запуске сборки: {e}")
        return False

def optimize_with_upx():
    """Оптимизация с UPX"""
    exe_path = 'dist/ProxyMaster.exe'
    if os.path.exists(exe_path):
        original_size = os.path.getsize(exe_path) / (1024 * 1024)
        print(f"📁 Исходный размер: {original_size:.2f} MB")
        
        if shutil.which('upx') or os.path.exists('upx.exe'):
            print("📏 Сжимаем UPX...")
            try:
                subprocess.run(['upx', '--best', '--lzma', exe_path], check=True)
                new_size = os.path.getsize(exe_path) / (1024 * 1024)
                print(f"✅ UPX сжатие: {original_size:.2f} MB → {new_size:.2f} MB")
            except:
                print("⚠️ UPX сжатие не удалось")
        else:
            print("ℹ️ UPX не найден, пропускаем сжатие")

def create_distribution():
    """Создание дистрибутива"""
    print("🔧 Создаем дистрибутив...")
    
    dist_dir = 'ProxyMaster_Distribution'
    if os.path.exists(dist_dir):
        shutil.rmtree(dist_dir)
    os.makedirs(dist_dir)
    
    # Копируем исполняемый файл
    if os.path.exists('dist/ProxyMaster.exe'):
        shutil.copy('dist/ProxyMaster.exe', os.path.join(dist_dir, 'ProxyMaster.exe'))
        
        # Создаем README
        readme_content = '''Proxy Master - Программа для проверки прокси

Просто запустите ProxyMaster.exe

Системные требования:
- Windows 7/8/10/11
- 50 MB свободного места  
- Интернет соединение

Поддержка: kladmenandsofter@proton.me
'''
        with open(os.path.join(dist_dir, 'README.txt'), 'w', encoding='utf-8') as f:
            f.write(readme_content)
        
        print(f"✅ Дистрибутив создан: {dist_dir}")
        return True
    else:
        print("❌ Исполняемый файл не найден")
        return False

def main():
    """Основная функция сборки"""
    print("🚀 Начинаем сборку Proxy Master...")
    print("=" * 50)
    
    # Создаем недостающие файлы
    if not create_missing_files():
        return
    
    # Очистка
    clean_build_dirs()
    
    # Сборка
    if build_simple():
        # Оптимизация
        optimize_with_upx()
        
        # Создание дистрибутива
        create_distribution()
        
        # Финальная информация
        exe_path = 'dist/ProxyMaster.exe'
        if os.path.exists(exe_path):
            size_mb = os.path.getsize(exe_path) / (1024 * 1024)
            print("\n" + "=" * 50)
            print("🎉 СБОРКА ЗАВЕРШЕНА УСПЕШНО!")
            print("=" * 50)
            print(f"📁 Исполняемый файл: {exe_path}")
            print(f"📁 Размер: {size_mb:.2f} MB")
            print(f"📁 Дистрибутив: ProxyMaster_Distribution/")
            print("\n📋 Файлы в дистрибутиве:")
            print("   - ProxyMaster.exe (главная программа)")
            print("   - README.txt (инструкция)")
    else:
        print("\n❌ Сборка не удалась!")
        print("\n💡 Возможные решения:")
        print("1. Убедитесь, что все файлы в одной папке")
        print("2. Проверьте наличие main.py")
        print("3. Попробуйте запустить сборку вручную:")

if __name__ == "__main__":
    main()