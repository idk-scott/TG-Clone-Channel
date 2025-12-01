@echo off
chcp 65001 > nul

echo 🚀 TG Clone Channel v1.01
echo ======================

:: Проверка venv
if not exist "venv" (
    echo ❌ Виртуальное окружение не найдено. Запустите install.bat
    pause
    exit /b 1
)

:: Активация
call venv\Scripts\activate.bat

:: Запуск
echo 🌐 Запуск веб-интерфейса...
echo 📍 Откройте в браузере: http://localhost:8501
echo.
streamlit run app.py --server.headless true

