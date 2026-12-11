# Landing (Next.js)

Публичная визитка Алексея Осипова: личный лендинг в духе продуктовых страниц Apple, избранные работы и витрина лаборатории alexsoft.

Продуктовая логика игр, RAG и AI-шлюза сюда не кладётся — только ссылки и статус. Игры живут в [`apps/games`](../games).

## Запуск

```powershell
cd apps/landing
npm install
npm run dev
```

Открыть http://localhost:3000.

Для раздела «Игры» локально параллельно поднимите games (`npm run dev` в `apps/games` → `:3010`). В dev лендинг проксирует `/games` на games-приложение.

## Сборка

```powershell
npm run build
```

Для продакшена задайте `LANDING_URL=https://alexsoft.space` перед `npm run build` (Open Graph и canonical).

## Портфолио

Блок «Портфолио» собирается из [`artifacts/portfolio`](../../artifacts/portfolio) ([ADR-0016](../../artifacts/adr/0016-portfolio-from-artifacts.md)). Файлы вручную в лендинг не копируются.

- `npm run portfolio:collect` читает `artifacts/portfolio/portfolio.yaml`, проверяет его и пишет `public/portfolio/files/` и `src/content/portfolio.generated.json` (оба в `.gitignore`).
- Запускается автоматически перед `npm run dev` и `npm run build`.
- Страницы просмотра: `/portfolio/<id>` (текст, картинка, галерея C4).
- Как добавить документ: [`artifacts/portfolio/README.md`](../../artifacts/portfolio/README.md).

## Деплой на хостинг (alexsoft.space)

Сайт лежит на shared-хостинге Fornex (cPanel): корень — `~/public_html/alexsoft.space`, доступ — SFTP (`a144062@a144062.hostde14.fornex.org`, порт `20022`). Shell на аккаунте выключен, поэтому вместо `rsync` работает `scripts/deploy_sftp.py`: докачивает изменённые файлы и удаляет с сервера то, чего нет в сборке (`.well-known` не трогает).

При push в `main` с изменениями в `apps/landing/`, `apps/games/`, `artifacts/portfolio/` workflow (**Site**, файл `landing.yml`) собирает:

1. статику лендинга;
2. статику игр (`basePath: /games`);
3. склеивает `games/out` → `landing/out/games`;
4. зеркалирует результат по SFTP.

Один раз добавьте секрет в GitHub: **Settings → Secrets and variables → Actions → New repository secret**

| Secret | Значение |
|--------|----------|
| `LANDING_SSH_KEY` | приватный ключ `alexsoft_fornex` (весь файл, включая `BEGIN`/`END`, без парольной фразы); его публичная часть должна быть добавлена в панели хостинга («Управление SSH-ключами») |

В PowerShell скопируйте ключ **без искажений**:

```powershell
Get-Content $env:USERPROFILE\.ssh\alexsoft_fornex -Raw | Set-Clipboard
```

Вставьте в секрет и сохраните. Если deploy падает с ошибкой разбора ключа — секрет перезапишите этой командой.

Ручной деплой (например, до настройки CI) — та же сборка и тот же скрипт с переменными `SFTP_HOST`, `SFTP_PORT`, `SFTP_USER`, `SFTP_REMOTE_PATH` и `SFTP_KEY_PATH` (путь к ключу).

Статика рассчитана на любой веб-сервер без rewrite-правил: страницы экспортируются каталогами (`trailingSlash: true` в `next.config.ts`), а `public/.htaccess` (Apache за nginx) задаёт страницу 404, `image/png` для `/icon` и `/opengraph-image` и заголовки безопасности.

Проверка после push: https://alexsoft.space и https://alexsoft.space/games — или в Actions откройте job **deploy**.

PR только собирают сайт, на сервер не выкладывают.
