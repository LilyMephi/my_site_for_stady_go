# Deployment

Сайт полностью статический: HTML + CSS + JS, без сборки и сервера. Любой статический хостинг подойдёт.
Ниже — три варианта, от простого к гибкому.

## Текущий деплой этого проекта

- **Репозиторий:** `https://github.com/LilyMephi/my_site_for_stady_go`
- **Сайт:** `https://lilymephi.github.io/my_site_for_stady_go/`
- **Ветка:** `main`
- **Проверка доступности:** `curl -I https://lilymephi.github.io/my_site_for_stady_go/`

Если сайт доступен, но новая страница не появилась, проверьте, что изменения закоммичены и запушены:

```bash
git status --short
git log --oneline -3
git push origin main
```

GitHub Pages обновляется после push не мгновенно: обычно 1–2 минуты, иногда дольше.

## Если `git push` просит пароль

GitHub не принимает пароль аккаунта. Есть два варианта:

- **PAT (personal access token).** Создайте fine-grained token с доступом к репозиторию и правом
  `Contents: Read and write`. В ответ на `Username` введите логин, на `Password` — токен.
- **SSH.** Добавьте `~/.ssh/id_rsa.pub` в GitHub → Settings → SSH and GPG keys и переключите remote:
  `git remote set-url origin git@github.com:LilyMephi/my_site_for_stady_go.git`.

После успешного push проверьте, что GitHub Pages обновился, по URL из раздела «Текущий деплой».

## Вариант 1. GitHub Pages из ветки (самый простой)

1. Создайте репозиторий на GitHub, например `middle-go`.
2. В папке проекта:

```bash
git init
git add .
git commit -m "Middle Go course"
git branch -M main
git remote add origin git@github.com:<username>/middle-go.git
git push -u origin main
```

3. В GitHub откройте **Settings → Pages**.
4. **Build and deployment → Source:** `Deploy from a branch`.
5. **Branch:** `main`, **Folder:** `/ (root)`. Нажмите **Save**.
6. Через 1–2 минуты сайт будет доступен:

```text
https://<username>.github.io/middle-go/
```

Файл `index.html` в корне перенаправит на `lessons/0000-course-map.html`.
Файл `.nojekyll` уже добавлен, чтобы GitHub Pages не пытался обрабатывать сайт через Jekyll.

### Если репозиторий приватный

GitHub Pages для приватных репозиториев доступен на платных планах. Для бесплатного аккаунта
репозиторий должен быть публичным. Секретов в проекте нет, публиковать безопасно.

## Вариант 2. GitHub Actions (автодеплой при push)

В репозитории уже есть `.github/workflows/pages.yml`. Чтобы включить:

1. **Settings → Pages → Build and deployment → Source:** `GitHub Actions`.
2. Сделайте push в `main`.
3. Workflow `Deploy static site to GitHub Pages` соберёт артефакт и задеплоит сайт.

Этот вариант удобнее, если вы будете часто менять теорию и пересобирать страницы:

```bash
python3 scripts/build_theory.py
git add .
git commit -m "Update theory pages"
git push
```

## Вариант 3. Cloudflare Pages / Netlify / Vercel

Подходит, если не хотите использовать GitHub Pages:

- **Cloudflare Pages:** подключите GitHub-репозиторий, framework preset — `None`, build command — пусто,
  output directory — `/`.
- **Netlify:** drag & drop папки проекта или подключите репозиторий; publish directory — `.`.
- **Vercel:** importing a static project; output directory — `.`.

Все внутренние ссылки относительные, поэтому сайт работает в любом подкаталоге.

## Ошибка `configure-pages`: `Get Pages site failed / Not Found`

Это не ошибка кода. GitHub отвечает 404, когда **Pages ещё не включён** для репозитория или его источник
не настроен на GitHub Actions.

### Быстрое исправление

1. Откройте `https://github.com/<username>/<repo>/settings/pages`.
2. **Build and deployment → Source:** выберите **GitHub Actions**.
3. Нажмите **Save**.
4. Вернитесь в **Actions** → выберите упавший workflow → **Re-run all jobs**.

После этого `actions/configure-pages` найдёт Pages site и деплой продолжится.

### Если не помогло

- **Репозиторий приватный, а план бесплатный.** GitHub Pages для приватных репозиториев доступен на платных
  планах. Сделайте репозиторий публичным (`Settings → General → Danger Zone → Change visibility`) или
  используйте Cloudflare Pages / Netlify — они умеют деплоить из приватных репозиториев.
- **Организация запрещает Pages.** Проверьте Organization settings → Pages; возможно, нужен админ.
- **Источник стоит `Deploy from a branch`.** Для workflow нужен именно `GitHub Actions`. Либо переключите
  источник, либо откажитесь от workflow и выберите ветку `main` / `/ (root)` — сайт статический, ему
  workflow не обязателен.
- **`enablement: true` не сработал.** В workflow уже добавлен этот параметр. Если GitHub всё равно отвечает
  `Resource not accessible by integration`, включите Pages вручную по шагам выше. Альтернатива — PAT
  с доступом к Pages в секрете `PAGES_TOKEN` и `token: ${{ secrets.PAGES_TOKEN }}` в `configure-pages`.

### Самый простой обход

Если не хотите разбираться с Actions:

1. **Settings → Pages → Source:** `Deploy from a branch`.
2. **Branch:** `main`, **Folder:** `/ (root)`.
3. **Save**.

GitHub сам опубликует статику из корня. Workflow можно не использовать.

## Прогресс обучения и несколько устройств

Прогресс (галочки milestone, теория, заметки) хранится в **localStorage браузера**, а не на сервере.
Это значит:

- на одном компьютере прогресс сохраняется между перезагрузками;
- на телефоне и ноутбуке прогресс независимый;
- на странице маршрута есть **Экспорт** и **Импорт** JSON — так можно перенести прогресс на другое устройство
  или сохранить резервную копию.

Если нужна автоматическая синхронизация между устройствами, понадобится backend: Supabase/Firebase,
GitHub Gist + OAuth или небольшой API. Для статического курса без аккаунтов экспорт/импорт — самый простой
компромисс.

## Локальная проверка «со всех устройств» в одной Wi-Fi сети

Запустите статический сервер:

```bash
python3 -m http.server 8000 --bind 0.0.0.0
```

Узнайте IP компьютера:

```bash
hostname -I
```

На телефоне откройте:

```text
http://<IP-компьютера>:8000/
```

Это удобно для проверки вёрстки на телефоне, но компьютер должен быть включён, а устройства — в одной сети.

## Свой домен

В **Settings → Pages → Custom domain** укажите домен и создайте у DNS-провайдера CNAME:

```text
www.example.com  →  <username>.github.io
```

Для apex-домена (`example.com`) используйте A-записи GitHub Pages или ALIAS/ANAME у провайдера.
После DNS-проверки включите **Enforce HTTPS**.

## Markdown и HTML

Сайт отдаёт `.md` как обычный текст. Для чтения на сайте используйте HTML-версии:

- `projects/*/task.html` — описание задания и критерии приёмки;
- `projects/*/steps.html` — пункты исполнения M0–M6 с чек-листом;
- `projects/*/theory.html` — §3 теория;
- `projects/*/plan.html` — весь `PROJECT.md`;
- `reference/market.html` — анализ рынка;
- `reference/mission.html` — миссия;
- `postgresql/*.html` — отдельный раздел PostgreSQL.

Markdown остаётся каноническим источником в репозитории; HTML пересобирается командой
`python3 scripts/build_theory.py`, раздел PostgreSQL — `python3 scripts/build_postgresql.py`.

## Чек-лист перед публикацией

- [ ] `index.html` открывается и перенаправляет на маршрут курса.
- [ ] Все ссылки относительные (проверено: абсолютных `file://` нет).
- [ ] Нет секретов и `.env`.
- [ ] `.nojekyll` лежит в корне.
- [ ] Теории 01–08, задания `task.html`, пункты исполнения `steps.html` и планы `plan.html` открываются,
  подсветка и кнопка «Копировать» работают, чек-лист сохраняет прогресс.
- [ ] `reference/market.html` и `reference/mission.html` открываются.
- [ ] `postgresql/index.html` открывается, блоки и тест работают, прогресс сохраняется.
- [ ] Навигация содержит «Тесты», «Q&A», «PostgreSQL», «Гид» на всех страницах.
- [ ] Тест `lessons/0009-knowledge-check.html` отвечает, считает результат и сбрасывается.
- [ ] Q&A `lessons/0010-qa.html` фильтруется поиском и раскрывает ответы.
- [ ] Гид `reference/site-guide.html` открывается с любой страницы.
- [ ] Прогресс сохраняется, «Продолжить» ведёт к следующему шагу, экспорт/импорт работает.
- [ ] Проверена мобильная ширина 390–430 px, нет горизонтального скролла.
- [ ] После push проверены главная, тест, Q&A, одна теория, один `task.html` и один `steps.html` на живом сайте.

## Проверка после деплоя

```bash
curl -I https://lilymephi.github.io/my_site_for_stady_go/
curl -I https://lilymephi.github.io/my_site_for_stady_go/lessons/0009-knowledge-check.html
curl -I https://lilymephi.github.io/my_site_for_stady_go/lessons/0010-qa.html
curl -I https://lilymephi.github.io/my_site_for_stady_go/reference/site-guide.html
curl -I https://lilymephi.github.io/my_site_for_stady_go/projects/01-taskflow/plan.html
curl -I https://lilymephi.github.io/my_site_for_stady_go/reference/market.html
curl -I https://lilymephi.github.io/my_site_for_stady_go/postgresql/index.html
curl -I https://lilymephi.github.io/my_site_for_stady_go/postgresql/test.html
```

Все запросы должны вернуть `200`. Затем откройте сайт в браузере и пройдите тест на телефоне или
в DevTools с шириной 390 px.
