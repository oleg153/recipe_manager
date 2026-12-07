@echo off
chcp 65001 >nul

set base_dir=d:\01. Мастерская\01. Рецепты\01. Расчеты\recipes_manager
set prog_dir=%base_dir%\recipe_manager

uv run --project "%prog_dir%" recipe-dough --db "%base_dir%\recipes.db" --show_db %*
