@echo off
REM Nap data/mau/*.csv vao Odoo 19.  Dung:  tools\import_odoo.bat <ten_db> [thu_muc_odoo19]
REM Vi du:  tools\import_odoo.bat refund_demo "D:\odoo19"
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
set DB=%~1
if "%DB%"=="" (echo Thieu ten DB. Vi du: tools\import_odoo.bat refund_demo & exit /b 1)
set ODOO_DIR=%~2
if "%ODOO_DIR%"=="" set ODOO_DIR=%~dp0..\..\odoo19
set REFUND_DATA=%~dp0..\data\mau
pushd "%ODOO_DIR%" || (echo Khong thay thu muc Odoo: %ODOO_DIR% & exit /b 1)
call venv\Scripts\activate.bat
if exist odoo.conf (
  python odoo-bin shell -c odoo.conf -d %DB% --log-level=warn < "%~dp0import_odoo.py"
) else (
  python odoo-bin shell -r odoo -w odoo --db_host localhost --db_port 5432 --addons-path=addons -d %DB% --log-level=warn < "%~dp0import_odoo.py"
)
popd
