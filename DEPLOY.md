# Deployment

Сайт полностью статический: HTML + CSS + JS, без сборки и сервера. Любой статический хостинг подойдёт.
Ниже — три варианта, от простого к гибкому.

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

```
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

```
http://<IP-компьютера>:8000/
```

Это удобно для проверки вёрстки на телефоне, но компьютер должен быть включён, а устройства — в одной сети.

## Свой домен

В **Settings → Pages → Custom domain** укажите домен и создайте у DNS-провайдера CNAME:

```
www.example.com  →  <username>.github.io
```

Для apex-домена (`example.com`) используйте A-записи GitHub Pages или ALIAS/ANAME у провайдера.
После DNS-проверки включите **Enforce HTTPS**.

## Важное ограничение Markdown-ссылок

Сайт отдаёт `PROJECT.md` и `go_middle_market.md` как обычные файлы. На GitHub Pages браузер покажет их
как текст, а не отрендеренный Markdown. Варианты:

1. Читать планы и анализ в GitHub-интерфейсе (там Markdown рендерится).
2. Сделать HTML-версии планов (аналогично `theory.html`) — можно добавить отдельным шагом.
3. Оставить как есть: основной учебный контент (уроки и теории) уже HTML.

## Чек-лист перед публикацией

- [ ] `index.html` открывается и перенаправляет на маршрут курса.
- [ ] Все ссылки относительные (проверено: абсолютных `file://` нет).
- [ ] Нет секретов и `.env`.
- [ ] `.nojekyll` лежит в корне.
- [ ] Теории 01–08 открываются, подсветка и кнопка «Копировать» работают.
- [ ] Проверена мобильная ширина 390–430 px.
