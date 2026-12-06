# Проектная работа 9 спринта: «BionicPRO»

| Папка | Содержание |
| :- | :- |
| [`schemas`](schemas) | C4-диаграммы контейнеров в drawio и PNG: задание 1 (`bionicpro-auth`, Keycloak, LDAP, Яндекс ID) и задание 2 (Airflow, ClickHouse, `reports-api`) |
| [`keycloak`](keycloak) | Задание 1: образ Keycloak с провайдером Яндекс ID, realm для импорта и экспорт realm после настройки [`keycloak-results-export.json`](keycloak/keycloak-results-export.json) |
| [`bionicpro-auth`](bionicpro-auth) | Задание 1: бэкенд авторизации. Authorization Code с PKCE (S256), токены и сессии хранятся на сервере, браузер получает только cookie сессии. Проксирует `/api/*` в `reports-api` с access-токеном |
| [`frontend`](frontend) | Вход и выход через `bionicpro-auth` вместо прямой работы с Keycloak, кнопка отчёта и таблица по дням |
| [`ldap`](ldap) | Пользователи и группы OpenLDAP из репозитория курса, Keycloak подключает их через федерацию |
| [`crm-db`](crm-db), [`telemetry-db`](telemetry-db) | Задание 2: тестовые данные CRM (клиенты и протезы) и телеметрии протезов |
| [`airflow`](airflow) | Задание 2: DAG `bionicpro_reports`, раз в сутки загружает телеметрию за прошедший день в ClickHouse и обновляет витрину |
| [`clickhouse`](clickhouse) | Задания 2 и 4: телеметрия и обработанные дни ([`init.sql`](clickhouse/init.sql)), приём CRM из Kafka через KafkaEngine ([`crm_cdc.sql`](clickhouse/crm_cdc.sql)), витрина на MaterializedView ([`report_mart.sql`](clickhouse/report_mart.sql)) |
| [`reports-api`](reports-api) | Задания 2 и 3: `GET /reports` проверяет JWT и роль `prothetic_user` и отдаёт отчёт только владельца токена. Отчёт хранится в MinIO, в ответе подписанная ссылка на CDN |
| [`nginx`](nginx) | Задание 3: CDN перед MinIO, проверка подписи ссылки (`secure_link`) и кэш на 7 дней |
| [`debezium`](debezium) | Задание 4: конфигурация коннектора Debezium для таблиц CRM |
| [`docker-compose.yaml`](docker-compose.yaml) | Весь стенд, в том числе MinIO, Nginx, Kafka и Kafka Connect |

## Запуск

```shell
cp .env.example .env
```

В `.env` задать `BIONICPRO_AUTH_CLIENT_SECRET` и `CDN_LINK_SECRET` случайными значениями, например
`openssl rand -hex 32`.

Для входа через Яндекс ID нужно приложение на <https://oauth.yandex.ru> с доступами `login:info` и `login:email` и
Redirect URI `http://localhost:8080/realms/reports-realm/broker/yandex/endpoint`. Его ClientID и Client secret задаются
в `YANDEX_CLIENT_ID` и `YANDEX_CLIENT_SECRET`. Без них остальной стенд работает, но вход через Яндекс недоступен.

```shell
docker compose up -d --build
```

Keycloak подставляет секреты из `.env` в realm только при первом импорте. Чтобы сменить их позже, нужно удалить каталог
`postgres-keycloak-data` и запустить стенд заново.

После старта Airflow обрабатывает пропущенные дни начиная с 2026-11-23, на это уходит несколько минут. Тестовая
телеметрия есть с 2026-11-23 по 2026-12-05.

| Адрес | Сервис |
| :- | :- |
| <http://localhost:3000> | Фронтенд |
| <http://localhost:8000> | `bionicpro-auth` |
| <http://localhost:8080> | Keycloak, администратор `admin` / `admin` |
| <http://localhost:8081> | Airflow, вход без пароля |
| <http://localhost:8088> | CDN (Nginx) |
| <http://localhost:9001> | Консоль MinIO, `minio_user` / `minio_password` |
| <http://localhost:8083> | REST API Kafka Connect |

| Логин | Пароль | Источник | Роль |
| :- | :- | :- | :- |
| `prothetic1` | `prothetic123` | Keycloak | `prothetic_user` |
| `user1` | `password123` | Keycloak | `user` |
| `john.doe` | `password` | LDAP | `prothetic_user` |
| `jane.smith` | `password` | LDAP | `user` |

При первом входе Keycloak требует настроить OTP в приложении-аутентификаторе и подтвердить доступ приложения к данным.

## Задание 1. Повышение безопасности системы

Фронтенд не получает токенов. Кнопка Login ведёт на `/auth/login` в `bionicpro-auth`, он начинает Authorization Code с
PKCE (S256), обменивает код на токены и хранит их у себя. Refresh-токен хранится зашифрованным. Браузер получает cookie
`session` с флагами `HttpOnly`, `Secure` и `SameSite=Lax`. Когда access-токен истекает, `bionicpro-auth` обновляет его
по refresh-токену и выдаёт сессии новый идентификатор.

OTP обязателен для всех пользователей, в том числе после входа через Яндекс ID. Пользователи LDAP не копируются в
Keycloak, группы LDAP отображаются в роли realm.

## Задание 2. Разработка сервиса отчётов

DAG `bionicpro_reports` запускается в 01:00 UTC и обрабатывает предыдущий день: загружает телеметрию в `telemetry_raw`,
обновляет витрину `report_mart` и отмечает день в `etl_progress`. Отчёт включает только обработанные дни.

В задании 4 выгрузка CRM перенесена из Airflow в CDC (Debezium), версия DAG с выгрузкой CRM в коммите `129216f`.

Отчёт открывается кнопкой Get Report на <http://localhost:3000>. Запрос идёт на `GET http://localhost:8000/api/reports`,
необязательные параметры `date_from` и `date_to`, по умолчанию последние 30 дней. Пользователь берётся из токена,
параметра для чужого логина нет. Без роли `prothetic_user`, например у `user1`, ответ 403.

## Задание 3. Снижение нагрузки на базу данных

`/api/reports` возвращает `{"url": ..., "expires_at": ...}`. `reports-api` ищет отчёт в бакете `reports` MinIO по ключу
`{логин}/{date_from}_{date_to}/{версия}.json`. Если объекта нет, отчёт строится из витрины и кладётся в MinIO. Повторный
запрос того же отчёта не строит его заново: `reports-api` только сверяет версию данных, а её читает из ClickHouse не
чаще раза в минуту.

Версия данных меняется после запуска DAG и после изменений в CRM, которые дошли до витрины. С новой версией меняются
ключ и ссылка, поэтому кэш CDN обновлять не нужно: устаревшие объекты кэш удаляет через 7 дней без обращений, MinIO
через 30 дней по правилу lifecycle.

Ссылка подписана общим с Nginx секретом и действует 10 минут. Ключ кэша Nginx не зависит от подписи, поэтому разные
ссылки на один отчёт попадают в один кэш.

```shell
curl -sI '<url из ответа /api/reports>' | grep X-Cache-Status
```

Первый запрос даёт `MISS`, повторный `HIT`. Без параметров `md5` и `expires` ответ 403, после истечения ссылки 410.

## Задание 4. Повышение оперативности и стабильности работы CRM

Debezium читает журнал WAL базы CRM (`wal_level=logical`) и пишет изменения `customers` и `prostheses` в топики
`crm.public.customers` и `crm.public.prostheses`. ClickHouse читает топики таблицами на движке Kafka, MaterializedView
переносят изменения в таблицы `crm_customers` и `crm_prostheses` на `ReplacingMergeTree`. Удаления приходят строками с
признаком удаления и скрываются при чтении с `FINAL`.

Витрину `report_mart` строит MaterializedView с обновлением раз в минуту: телеметрия по дням, объединённая с таблицами
CRM. `reports-api` читает эту витрину. Airflow больше не выгружает данные из CRM.

```shell
curl http://localhost:8083/connectors/crm/status
docker compose exec crm_db psql -U crm_user -d crm \
  -c "UPDATE customers SET full_name = 'Prothetic One Renamed' WHERE username = 'prothetic1'"
```

В течение двух минут новое имя появится в витрине и в отчёте `prothetic1`.

## Замечания

- Образ `minio/minio` из репозитория курса удалён с Docker Hub, в compose используется `pgsty/minio`, форк MinIO,
  который поддерживает сообщество. Настройки те же.
- Витрина пересчитывается целиком раз в минуту. На объёмах стенда это занимает доли секунды. На больших объёмах
  телеметрию стоит агрегировать по дням инкрементальным MaterializedView, а пересчитывать только объединение с CRM.
