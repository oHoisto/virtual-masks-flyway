# Каталог виртуальных масок

## Версия приложения v1.0

Веб-приложение на Flask позволяет пользователю вести личный каталог виртуальных масок. Для каждой маски сохраняются название и идентификатор владельца. Данные хранятся в PostgreSQL 16. Начальную схему базы создаёт Flyway.

## Запуск на Windows

Для запуска нужны Python и Docker Desktop. Откройте PowerShell в корне проекта. Команды ниже описывают первый запуск версии `v1.0`.

### Подготовка Python

```powershell
if (!(Test-Path .\.venv\Scripts\python.exe)) {
    python -m venv .venv
}
.\.venv\Scripts\python.exe -m pip install Flask "psycopg[binary]"
```

### Настройка подключения

При первом запуске создайте в корне проекта файл `.env`. Сохраните его для последующих запусков: в нём находится пароль, с которым PostgreSQL создаёт пользователя `masks_app`.

```powershell
if (!(Test-Path .env)) {
    @(
        "POSTGRES_PASSWORD=$([guid]::NewGuid().ToString('N'))"
        "FLASK_SECRET_KEY=$([guid]::NewGuid().ToString('N'))"
    ) | Set-Content -Encoding ascii .env
}
```

### Запуск базы и приложения

Запустите Docker Desktop. В терминале выполните:

```powershell
docker compose up -d db
docker compose run --rm flyway migrate
docker compose run --rm flyway info
```

Для тега `v1.0` ожидается одна применённая миграция — `V1__initial_schema.sql` со статусом `Success`. Приложение подключается к базе `masks` через порт `5433` на компьютере. Данные PostgreSQL сохраняются в томе `masks_data`.

Загрузите настройки в текущий терминал, создайте пользователя сайта и запустите Flask:

```powershell
Get-Content .env | ForEach-Object {
    $key, $value = $_ -split '=', 2
    [Environment]::SetEnvironmentVariable($key, $value, 'Process')
}
.\.venv\Scripts\python.exe -m flask --app app create-user student
.\.venv\Scripts\python.exe -m flask --app app run
```

При создании пользователя введите пароль дважды. Откройте приложение по адресу <http://127.0.0.1:5000>. При повторном запуске используйте существующую учётную запись.

## Руководство пользователя

1. Введите логин `student` и пароль, заданный при создании пользователя.
2. В поле «Название» введите название маски, например «Очки», и нажмите «Добавить». Допустимая длина названия — от 1 до 100 символов.
3. Проверьте, что маска появилась в списке. Нажмите «Выйти» и войдите снова под тем же логином. Добавленная запись останется в каталоге.

## Схема базы данных

Один пользователь может сохранить несколько масок. Поле `masks.user_id` связывает каждую маску с её владельцем. При открытии каталога приложение выбирает записи по идентификатору вошедшего пользователя.

```mermaid
erDiagram
    app_users ||--o{ masks : "владеет"
    app_users {
        int id PK
        varchar username UK
        text password_hash
    }
    masks {
        int id PK
        int user_id FK
        varchar name
    }
```

## Как маска появляется в каталоге

После нажатия «Добавить» Flask сохраняет название вместе с идентификатором пользователя из сессии. Затем браузер запрашивает каталог повторно и получает список с новой записью.

```mermaid
sequenceDiagram
    actor U as Пользователь
    participant B as Браузер
    participant F as Flask
    participant DB as PostgreSQL

    U->>B: Вводит «Очки» и нажимает «Добавить»
    B->>F: POST / с названием маски
    F->>F: Читает user_id из сессии и проверяет название
    F->>DB: Сохраняет user_id и название в masks
    DB-->>F: Запись сохранена
    F-->>B: Перенаправляет на главную страницу
    B->>F: GET /
    F->>DB: Запрашивает маски текущего пользователя
    DB-->>F: Возвращает строки каталога
    F-->>B: Отправляет страницу со списком масок
```
