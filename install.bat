@echo off
chcp 65001 > nul

echo 🚀 TG Clone Channel v1.01 - Установка
echo ==================================

:: Проверка Python
python --version > nul 2>&1
if errorlevel 1 (
    echo ❌ Python не найден. Установите Python 3.9+
    pause
    exit /b 1
)

echo ✅ Python найден

:: Создание виртуального окружения
if not exist "venv" (
    echo 📦 Создание виртуального окружения...
    python -m venv venv
)

:: Активация
call venv\Scripts\activate.bat

:: Установка зависимостей
echo 📥 Установка зависимостей...
pip install --upgrade pip > nul
pip install -r requirements.txt

echo.
echo ✅ Установка завершена!
echo.
echo Для запуска выполните: run.bat
pause

