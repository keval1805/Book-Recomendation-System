@echo off
REM Daily BookAI Update Script

cd C:\Users\talav\book-recommendation-system

REM Activate virtual environment
call venv\Scripts\activate.bat

REM Run incremental update
python fetch_all_books_daily.py --update-only

REM Log the update
echo %date% %time% - Update complete >> logs\daily_updates.log

REM Deactivate
deactivate