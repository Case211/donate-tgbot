# donate-tgbot

Telegram donation bot: Tribute webhooks, forum topics, pinned progress bar и
TOP меценатов — в духе `@BedolagamNaPivoBot` со скриншотов.

## Возможности

- **Tribute-интеграция.** Приходит вебхук — бот проверяет HMAC-подпись,
  идемпотентно записывает донат, пересчитывает прогресс и топ.
- **Пиннутое сообщение-прогрессбар** в топике `progress` с кнопкой
  «💸 Тоже скинуться». Обновляется in-place при каждом донате.
- **Топ меценатов** в топике `patrons` — медали 🥇🥈🥉, разбивка по валютам.
- **Админка — инлайн-клавиатура, без команд.** Не-админы даже не видят
  кнопку «🛠 Админка» на экране `/start`; сервер-сайд проверка на каждом
  callback'е.
- **Ручной ввод донатов** из админки — на случай наличных/переводов мимо
  Tribute.

## Стек

Python 3.12 · aiogram 3 · aiohttp · SQLAlchemy 2 + Alembic · SQLite ·
Docker + Caddy (автоматический LetsEncrypt).

## Локальный запуск

```bash
cp .env.example .env
# заполнить BOT_TOKEN, ADMIN_USER_IDS, GROUP_CHAT_ID, TRIBUTE_WEBHOOK_SECRET

pip install -e ".[dev]"
python -m app.main
```

Для теста Tribute webhook'а нужен публичный HTTPS (ngrok подойдёт).
Endpoint — `POST {PUBLIC_BASE_URL}{TRIBUTE_WEBHOOK_PATH}`.

## Docker

```bash
cp .env.example .env
# задайте PUBLIC_HOST=donate.example.com (DNS должен уже указывать на хост)

docker compose up -d
```

Caddy сам получит LetsEncrypt-сертификат и будет проксировать `443` →
`bot:8080`.

## Первичная настройка через админку

1. Админ жмёт `/start` в ЛС бота → видит кнопку «🛠 Админка» (не-админы её
   просто не видят) → раздел **🔗 Топики**.
2. Кнопка «📍 Привязать: progress» → пересылает из топика группы любое
   сообщение — thread_id автоматически распознаётся.
3. То же для роли `patrons`.
4. Раздел **🎯 Цели → ➕ Новая цель** → FSM с inline-кнопками
   «⬅ Назад / ✖ Отмена» на каждом шаге (название → валюта → сумма → даты
   → описание → Tribute URL).
5. После сохранения бот постит и пинит прогрессбар автоматически.
6. При каждом донате (Tribute webhook или ручной через «➕ Донат») бот
   редактирует прогрессбар и перерисовывает топ.

## Тесты

```bash
pytest -q
```

Покрывают: проверку HMAC, идемпотентность `payment_id`, рендер
прогресс-бара / лидерборда, CRUD целей и агрегаты топа.

## Структура

```
app/
├── main.py                 # aiohttp + polling bootstrap + alembic upgrade
├── config.py
├── db/                     # модели + миграции
├── bot/
│   ├── dispatcher.py
│   ├── middlewares.py      # AdminGuard + DbSession
│   ├── callback_data.py    # AdmCb / UserCb
│   ├── keyboards.py
│   ├── render.py           # прогрессбар, топ, «спасибо»
│   ├── publisher.py        # отправка/edit/pin в топики
│   └── handlers/           # start, admin_entry, goals, topics, donation, stats, settings, top
├── services/               # tribute, donations, goals, leaderboard debouncer
└── web/tribute_webhook.py  # POST /tribute/webhook
```
