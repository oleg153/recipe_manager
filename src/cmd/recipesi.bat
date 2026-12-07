@echo off
chcp 65001 >nul

set base_dir=d:\01. Мастерская\01. Рецепты\01. Расчеты\recipes_manager
set data_dir=%base_dir%\data
set excel_dir=%base_dir%\excel
set photo_dir=%base_dir%\photo
set prog_dir=%base_dir%\recipe_manager

uv run --project "%prog_dir%" recipe-import "%data_dir%\recipes.db" --overwrite --photos "%photo_dir%" "%excel_dir%" %*
endlocal
