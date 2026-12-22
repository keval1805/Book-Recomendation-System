@echo off
REM Daily book fetching script

cls
echo ==========================================
echo    📚 Daily Book Fetch
echo ==========================================

echo %date% %time%

REM Run fetch
python fetch_books_multiday.py

REM If successful, load to database
if %ERRORLEVEL% equ 0 (
    echo Loading to database...
    python load_incremental_books_to_db.py
)

echo %date% %time%
echo Done!
pause