#!/bin/bash

echo "🚀 TG Clone Channel v1.01"
echo "======================"

# Проверка venv
if [ ! -d "venv" ]; then
    echo "❌ Виртуальное окружение не найдено. Запустите ./install.sh"
    exit 1
fi

# Активация
source venv/bin/activate

# Запуск
echo "🌐 Запуск веб-интерфейса..."
echo "📍 Откройте в браузере: http://localhost:8501"
echo ""
streamlit run app.py --server.headless true

