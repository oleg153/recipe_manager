@echo off
chcp 65001 >nul

set base_dir=d:\01. Мастерская\01. Рецепты\01. Расчеты\recipes_manager
set data_dir=%base_dir%\data
set excel_dir=%base_dir%\excel
set prog_dir=%base_dir%\recipe_manager

uv run --project "%prog_dir%" recipe-dough --db "%data_dir%\dough.yaml" --show_db %*
endlocal
