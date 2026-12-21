# AUTO.RIA → Telegram дайджест

Кожні 3 дні о 10:00 (Київ) бот надсилає нові оголошення AUTO.RIA за вашими фільтрами.
Ключі зберігаються лише в GitHub Secrets, у коді їх немає.

## Налаштування (один раз)
1. **Бот:** у Telegram відкрийте @BotFather → `/newbot` → скопіюйте токен.
2. **Secrets:** Settings → Secrets and variables → Actions → *New repository secret*:
   - `TELEGRAM_BOT_TOKEN` — токен від BotFather
   - `AUTORIA_API_KEY` — ключ з developers.ria.com
3. **Сайт:** Settings → Pages → Source: *Deploy from a branch*, Branch `main`, папка `/docs`.
4. **Токен для сайту:** github.com/settings/personal-access-tokens/new → Only select repositories → цей репо →
   Permissions: *Contents: Read and write*, *Actions: Read and write*.
5. Натисніть `/start` у своєму боті (з акаунта, вказаного у `TELEGRAM_USERNAME`, за замовчуванням @Destabilise_0).
6. Відкрийте сайт, введіть ключі, створіть фільтри → «Зберегти» → «Запустити зараз».
