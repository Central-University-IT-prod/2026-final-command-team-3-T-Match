# T-Match

Монорепозиторий T-Match содержит три части системы:

- `frontend/` — клиентский интерфейс;
- `backend/` — основной API, бизнес-логика и хранение состояний;
- `ml/` — ранжирование кандидатов и обновление поведенческих векторов.

Этот README — единый источник истины по backend-части системы и ее взаимодействию с ML.

## Что решает backend

Backend обслуживает основной серверный сценарий T-Match:

- хранит профиль пользователя, фото и транзакционные сигналы;
- отдает персональные рекомендации и безопасные объяснения совместимости;
- фиксирует лайки и дизлайки;
- создает матч и канал общения после взаимного лайка;
- управляет блокировками, запретом нежелательного повтора и аудитом действий;
- публикует продуктовые события для аналитики и A/B-экспериментов.

Идея backend-а: не просто отдать случайные карточки, а удерживать целостное состояние контакта между пользователями на всем пути от первого показа до завершения общения.

## Быстрые ссылки

- Swagger UI: `http://localhost:8080/docs` в локальном запуске или `/docs` за nginx
- ReDoc: `http://localhost:8080/redoc`
- OpenAPI JSON: `http://localhost:8080/openapi.json`
- Схема БД: [`dbdiagram.txt`](./dbdiagram.txt)
- Миграции Alembic: [`backend/alembic/versions`](./backend/alembic/versions)
- Health: `/health`
- Ready: `/ready`

## Архитектура

### Основные компоненты

| Компонент | Назначение |
| --- | --- |
| FastAPI API (`backend/src/api/routes`) | HTTP API и WebSocket-входы для фронта |
| Application services (`backend/src/application`) | Бизнес-логика рекомендаций, действий, блокировок, чатов, экспериментов |
| Repositories (`backend/src/infra/database/repositories`) | Доступ к Postgres через SQLModel/SQLAlchemy |
| Postgres | Основное OLTP-хранилище пользовательских данных и состояний |
| Redis | Временный blacklist/кэш для recommendation flow |
| ML client / gateway | Запрос рекомендаций, failover и синхронизация сигналов в ML-сервис |
| NATS | Транспорт между backend и ML-сервисом |
| ClickHouse | Аналитические события и метрики экспериментов |
| Local photo storage | Локальное хранение пользовательских фото в `/static/uploads/users` |
| In-memory WS connection manager | Доставка сообщений участникам чата в рамках одного процесса |

### Взаимодействие сервисов

![C4 diagram](./diagram_c4.png)

### Основной runtime flow

1. Frontend вызывает backend API.
2. Backend применяет бизнес-правила и работает с Postgres.
3. Для рекомендаций backend запрашивает кандидатов у ML через NATS.
4. Backend сам строит explanation для фронта поверх безопасных агрегированных сигналов.
5. Ключевые продуктовые события пишутся в ClickHouse.
6. Блокировки, действия и закрытие диалогов консистентно отражаются в связанных сущностях.

## Модель данных

### Ключевые сущности

- `users` — профиль пользователя, пол, возраст, фото, роль.
- `banking_transactions` — транзакционные сигналы пользователя и флаг `is_visible`.
- `recommendations` — выданные кандидаты, score, explanation и статус показа.
- `user_actions` — лайки и дизлайки между пользователями.
- `matches` — факт взаимного лайка между двумя пользователями.
- `conversations` — канал общения, живущий 1:1 с `match`.
- `conversation_messages` — сообщения в переписке.
- `blocks` — блокировки пользователей.
- `audit_log` — журнал ключевых действий пользователя.
- `recommendation_experiment_contexts` и `match_experiment_contexts` — привязка рекомендации и матча к эксперименту.

### Ключевые связи

- у пользователя много транзакций;
- у пользователя много рекомендаций и действий;
- `match` связывает двух пользователей;
- у `match` ровно одна `conversation`;
- `block` связывает блокирующего и заблокированного пользователя;
- recommendation и match могут иметь сохраненный экспериментальный контекст.

### Схема БД

- текстовая схема: [`dbdiagram.txt`](./dbdiagram.txt)
- визуальная ER-диаграмма:

![ER diagram](./ER-diagram.png)

### Важные инварианты модели

- чат существует только для созданного матча;
- матч появляется только после взаимного `like`;
- блокировка закрывает активный матч и активную переписку;
- после снятия блока match и conversation могут быть reopened, если нет встречного блока;
- backend хранит истинное состояние контакта и не доверяет фронту в вопросах статусов;
- explanation не должен раскрывать сырые чувствительные транзакционные данные.

## Переходы состояний

Фактические переходы описаны в [`backend/src/domain/state_machines.py`](./backend/src/domain/state_machines.py) и проверяются через `validate_transition(...)`.

### Recommendation

Текущие статусы в коде:

- `new`
- `shown`
- `liked`
- `disliked`
- `matched`

Фактические переходы:

```mermaid
stateDiagram-v2
    [*] --> new
    new --> shown: POST /recommendations/{id}/shown
    new --> liked: POST /actions like
    new --> disliked: POST /actions dislike
    new --> matched: POST /actions, если лайк сразу взаимный
    shown --> liked: POST /actions like
    shown --> disliked: POST /actions dislike
    shown --> matched: POST /actions, если лайк взаимный
    liked --> matched: второй пользователь лайкнул в ответ
```

Терминальные состояния:

- `disliked`
- `matched`

Важно: простой `shown` сам по себе не считается действием пользователя. Сейчас дедуп строится по action/block, а не по факту показа.

### Match

Текущие статусы в коде:

- `active`
- `closed`

Фактические переходы:

```mermaid
stateDiagram-v2
    [*] --> active: взаимный like
    active --> closed: close conversation
    active --> closed: block user
    closed --> active: unblock user, если нет reverse block
```

### Conversation

Текущие статусы в коде:

- `active`
- `closed`

Фактические переходы:

```mermaid
stateDiagram-v2
    [*] --> active: match created
    active --> closed: POST /conversations/{id}/close
    active --> closed: block user
    closed --> active: unblock user, если reopened match
```

`Conversation` живет синхронно с `Match`: сообщения разрешены только когда обе сущности в `active`.

### Block

У `Block` отдельного enum-статуса нет: запись либо существует, либо удалена.

- создание блока закрывает связанные `match` и `conversation`, если они активны;
- удаление блока может вернуть их в `active`, если обратной блокировки нет.

## Swagger / OpenAPI

- Swagger UI: `/docs`
- ReDoc: `/redoc`
- OpenAPI schema: `/openapi.json`

Локально:

```bash
docker compose --env-file .env --profile dev up --build api-dev
```

После старта Swagger будет доступен по адресу `http://localhost:8080/docs`.

## Основной сценарий работы системы

```text
Регистрация/логин -> профиль и транзакционные сигналы -> рекомендация -> показ -> like/dislike
-> взаимный like -> match -> conversation -> сообщения -> close/block/unblock
```

### Happy path

1. Пользователь регистрируется через `/api/v1/auth/register` или логинится через `/api/v1/auth/login`.
2. Backend создает пользователя, генерирует тестовые транзакции, сохраняет их и отправляет агрегированные признаки в ML.
3. Клиент запрашивает `/api/v1/recommendations/next`.
4. Recommendation service:
   - исключает actioned и blocked-цели;
   - либо берет готовую рекомендацию из локальной очереди, либо идет в ML;
   - при необходимости переключается на fallback-клиент;
   - строит безопасное explanation на стороне backend;
   - сохраняет recommendation и контекст эксперимента.
5. Клиент фиксирует показ через `/api/v1/recommendations/{id}/shown`.
6. Пользователь делает `like` или `dislike` через `/api/v1/actions`.
7. Если лайк взаимный, backend создает `match` и связанную `conversation`.
8. Действие пользователя отправляется в ML для обновления preference-вектора.
9. Дальше общение идет по HTTP и WebSocket `/api/v1/conversations/{conversation_id}/ws?token=<access_token>`.
10. Если пользователь блокирует собеседника через `/api/v1/blocks`, активный контакт закрывается и повторный action-based показ запрещается.

## Контроль деградации системы

Для отслеживания деградации recommendation flow backend ведет A/B-эксперименты и продуктовые метрики.

Как это устроено:

- пользователь sticky-образом закрепляется за вариантом эксперимента;
- ключевые события пишутся в ClickHouse;
- recommendation и match сохраняют experiment context рядом с бизнес-сущностями;
- backend умеет выгружать агрегаты и CSV по окну дат.

Основные сигналы для сравнения `ml` против `fallback`:

- `like_rate`
- `match_rate`
- `first_message_rate`
- `block_rate`
- `empty_rate`
- `fallback_rate`
- latency метрики (`avg`, `p95`)

Если `CLICKHOUSE_ENABLED=false`, метрики эксперимента недоступны.

## Аудит-лог

Все ключевые действия пользователя пишутся в PostgreSQL `audit_log`.

Основные события:

- регистрация и логин;
- обновление профиля и загрузка фото;
- создание `action`;
- создание `match`;
- показ рекомендации;
- отправка сообщения;
- закрытие переписки;
- создание и удаление блока.

Доступ:

- `GET /api/v1/audit/me` — аудит текущего пользователя;
- `GET /api/v1/audit` — полный аудит-лог для `ADMIN`.

## Тестирование

### Что покрыто

#### API / контрактные сценарии (`backend/tests/api`)

- auth: регистрация, логин, refresh, logout, ошибки авторизации и валидации;
- users: профиль текущего пользователя, update profile, список пользователей, генерация mock users;
- recommendations: выдача карточки, фиксация `shown`, запрет повторного показа после действия;
- actions: история входящих и исходящих лайков/дизлайков;
- banking transactions: автогенерация транзакций, переключение `is_visible`, ошибка для неизвестной транзакции;
- blocks: block/unblock, запрет self-block, восстановление возможности писать в чат после unblock.

#### Unit / integration tests (`backend/tests/unit`)

- фильтры рекомендаций по полу и окну возраста;
- sticky assignment и контекст A/B-экспериментов;
- failover backend -> fallback ML client;
- синхронизация транзакций и векторов с ML;
- blacklist повторного показа после action;
- генерация мок-пользователей и мок-транзакций;
- explanation payload и фильтрация кандидатов.

### Как проверяются бизнес-правила

- state machine проверяется через E2E-сценарии и unit-level проверки репозиториев;
- HTTP-контракт и ошибки проверяются на уровне Tavern/API tests;
- регрессии вроде self-block, повторного показа после действия и отправки сообщения в закрытый чат покрыты отдельными сценариями;
- синхронизация backend <-> ML проверяется отдельно от UI.

### Как команда контролирует регрессии

Основной backend regression run:

```bash
docker compose --env-file .env --profile test up --build --abort-on-container-exit --exit-code-from backend-test-runner backend-test-runner
```

Этот прогон поднимает отдельные тестовые `Postgres`, `Redis`, `NATS`, `Qdrant`, `ClickHouse`, `ML` и `api-test`, после чего запускает весь backend suite.

Дополнительно используются:

```bash
make lint
make format-check
```

## Локальный запуск backend

Из корня репозитория:

```bash
cp .env.example .env
docker compose --env-file .env --profile dev up --build api-dev
```

Compose поднимет зависимости backend-а: `postgres`, `redis`, `nats`, `qdrant`, `clickhouse`, `ml`, `migrate-dev`.

## Авторизация

- access token: JWT в `Authorization: Bearer <token>`;
- refresh token: HttpOnly cookie на `/api/v1/auth/refresh`;
- refresh token ротируется при обновлении access token;
- роли: `ADMIN`, `USER`;
- admin-only endpoints: метрики экспериментов и полный аудит-лог;
- super admin создается из `ADMIN_EMAIL`, `ADMIN_FULLNAME`, `ADMIN_PASSWORD`.

## Тестовые данные

- при регистрации backend создает mock banking transactions;
- endpoint `/api/v1/users/mock-users` массово создает тестовых пользователей с транзакциями и паролями;
- endpoint `/api/v1/users/mock-users` поддерживает `count`, `age_from`, `age_to`;
- для mock users фото подгружается best-effort из `thecatapi`.

## Внешние интеграции

| Интеграция | Зачем нужна |
| --- | --- |
| Postgres | основное хранилище |
| Redis | blacklist/кэш для recommendation flow |
| NATS | транспорт между backend и ML |
| ML service | ранжирование кандидатов и обновление поведенческих векторов |
| ClickHouse | продуктовая аналитика и метрики экспериментов |
| Local filesystem | хранение пользовательских фото |

## Известные ограничения и компромиссы

- explanation рекомендации строится на backend, а не извлекается напрямую из эмбеддинга модели;
- fallback recommender - fail-safe механизм, а не полноценная замена ML-ранжированию;
- WebSocket connection manager хранит соединения в памяти процесса и не рассчитан на multi-instance без внешнего pub/sub;
- хранение фото локальное, без object storage и CDN;
- при `unblock` система может переоткрыть старый `match` и `conversation`, если нет встречной блокировки;
- факт `shown` сейчас не участвует в жестком дедупе, дедуп строится по action/block;
- часть аналитических и audit-событий уже заведена в enum и схему, но не все потенциальные события еще используются одинаково полно во всех потоках.
